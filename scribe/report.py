"""Structured report builder + exporters (Markdown, PDF, JSON, CSV)."""
from __future__ import annotations

import csv
import io
import json
import os
import re
from datetime import datetime
from pathlib import Path

from . import amr as amr_mod
from .i18n import tr, tr_cell, tr_name
from . import lexicon as _L
from .textutil import NEEDS_VERIFICATION, NOT_MENTIONED

SECTION_KEYS = ["patient", "chief", "symptoms", "history", "medications", "antibiotics", "allergies", "advice", "followup", "amr", "verification"]


def _q(evs, n=2, width=170) -> str:
    out = []
    for e in (evs or [])[:n]:
        s = e["quote"] if isinstance(e, dict) else str(e)
        s = s if len(s) <= width else s[: width - 1] + "…"
        out.append(f"“{s}”")
    return " | ".join(out)


def dose_text(m: dict, lang: str) -> str:
    """Amount per administration and strength are different facts: '1 tablet' is not a missing dose; the mg strength may still be unknown."""
    amt = m.get("amount") or {}
    if amt.get("status") not in ("found", "needs_verification"):
        return _val(m["dose"], lang)
    word = "strength" if lang == "en" else "ಸಾಮರ್ಥ್ಯ"
    return f"{amt['value']}; {word}: {_val(m['dose'], lang)}"


def _med_label(m: dict, lang: str) -> str:
    """Display name of a medicine: a name the patient does not know is shown as Unknown, never as 'Not mentioned'."""
    if m.get("name_unknown_evidence") and not m.get("named"):
        return "Unknown (patient does not know the name)" if lang == "en" else "ಅಜ್ಞಾತ (ರೋಗಿಗೆ ಹೆಸರು ಗೊತ್ತಿಲ್ಲ)"
    return tr_name(m["name"], m["name_kn"], lang)


def _val(f: dict, lang: str) -> str:
    v = tr(f["value"], lang)
    if f["status"] in ("needs_verification", "conflicting", "unverified") and f.get("flags"):
        v += f" [{tr(NEEDS_VERIFICATION, lang)}: {'; '.join(f['flags'])}]"
    if f["status"] == "unverified":
        v = ("UNVERIFIED - " if lang == "en" else "ಪರಿಶೀಲಿಸಿಲ್ಲ - ") + v
    return v


def _dur_text(m: dict, lang: str) -> str:
    """Duration cell for an antibiotic: says whether the number is days taken or the prescribed course length."""
    v = _val(m["duration"], lang)
    if m.get("duration_basis") == "prescribed" and m["duration"]["status"] != "not_mentioned":
        v += " (prescribed course; days actually taken not stated)" if lang == "en" else " (ಸೂಚಿಸಿದ ಕೋರ್ಸ್; ನಿಜವಾಗಿ ತೆಗೆದುಕೊಂಡ ದಿನ ಉಲ್ಲೇಖಿಸಿಲ್ಲ)"
    pd = m.get("prescribed_duration")
    if pd and pd["status"] != "not_mentioned":
        v += f" [prescribed course: {pd['value']}]" if lang == "en" else f" [ಸೂಚಿಸಿದ ಕೋರ್ಸ್: {pd['value']}]"
    return v


def _title(lang: str, status: str) -> str:
    approved = str(status).lower().startswith("approved")
    if lang == "kn":
        return tr("Report title approved" if approved else "Report title", lang)
    return ("Medical Conversation Report (reviewed and approved by a human reviewer)" if approved
            else "Medical Conversation Report (DRAFT - not a medical record until reviewed)")


def course_text(s: dict, lang: str = "en") -> str:
    """' - improving, persistent; worse at night' (how a present symptom has been going), or '' when not stated."""
    c = s.get("course") or {}
    parts = [tr(x, lang) for x in c.get("tags", [])]
    if c.get("pattern"):
        parts.append(tr(c["pattern"], lang))
    return (" - " + ", ".join(parts)) if parts else ""


def build_report(extraction: dict, amr_review: dict, lang: str = "en", status: str = "draft", asr_model: str = "") -> dict:
    t = lambda s: tr(s, lang)
    sec = []

    def add(key, title, columns, rows, note=""):
        sec.append({"key": key, "title": t(title), "columns": [t(c) for c in columns], "rows": rows, "note": note})

    p = extraction["patient"]
    add("patient", "1. Patient Information", ["Field", "Value", "Source quote"],
        [[t(lbl), _val(p[k], lang), _q(p[k]["evidence"], 1)] for k, lbl in (("name", "Name"), ("age", "Age"), ("gender", "Gender"), ("location", "Location"))])

    cc = extraction["chief_complaints"]
    add("chief", "2. Chief Complaints", ["Field", "Value", "Source quote"], [[t("Item"), _val(cc, lang), _q(cc["evidence"], 1)]])

    rows = []
    for s in extraction["symptoms"]:
        st_txt = t(s["status"]) + course_text(s, lang) + (" [" + "; ".join(f for f in s["flags"] if f not in s["duration"].get("flags", [])) + "]" if [f for f in s["flags"] if f not in s["duration"].get("flags", [])] else "")
        rows.append([tr_name(s["name"], s["name_kn"], lang), st_txt, _val(s["duration"], lang), _val(s["severity"], lang), _q(s["evidence"], 3)])
    add("symptoms", "3. Symptoms and Duration", ["Symptom", "Status", "Duration", "Severity (as stated)", "Source quote"],
        rows or [[t(NOT_MENTIONED), "", "", "", ""]], note="")

    nm = {"value": NOT_MENTIONED, "status": "not_mentioned", "flags": [], "evidence": []}
    rows = [[tr_name(h["name"], h["name_kn"], lang), t(h["status"]), t(h["timing"]), _val(h.get("duration") or nm, lang), _q(h["evidence"], 2) + (" " + "; ".join(h["flags"]) if h["flags"] else "")] for h in extraction["history"]]
    rows += [[tr_name(h["name"], h["name_kn"], lang) + f" ({t('family history')})", t(h["status"]), t(h["timing"]), _val(h.get("duration") or nm, lang), _q(h["evidence"], 1) + " " + "; ".join(h["flags"])] for h in extraction["family_history"]]
    add("history", "4. Relevant Medical History", ["Item", "Status", "Timing", "Duration", "Source quote"], rows or [[t(NOT_MENTIONED), "", "", "", ""]])

    non_abx = [m for m in extraction["medications"] if not m["is_antibiotic"]]
    add("medications", "5. Current Medications", ["Medicine", "Status", "Dose", "Frequency", "Duration", "Source quote"],
        [[tr_name(m["name"], m["name_kn"], lang), t(m["status"]), _val(m["dose"], lang), _val(m["frequency"], lang), _val(m["duration"], lang), _q(m["evidence"], 2)] for m in non_abx]
        + [["(no other medicines)", "denied by patient", "", "", "", _q(extraction.get("medications_denied", []), 1)]] * bool(extraction.get("medications_denied") and not non_abx)
        or [[t(NOT_MENTIONED), "", "", "", "", ""]], note="Non-antibiotic medicines as reported by the patient." if lang == "en" else "")

    abx = [m for m in extraction["medications"] if m["is_antibiotic"]]
    add("antibiotics", "6. Antibiotic Information", ["Antibiotic", "Status", "Dose", "Frequency", "Duration", "Prescribed / source", "Reason stopped", "Source quote"],
        [[_med_label(m, lang) + (" (possible name - unconfirmed)" if m.get("name_unconfirmed") and lang == "en" else " (ಹೆಸರು ಖಚಿತವಿಲ್ಲ)" if m.get("name_unconfirmed") else ""),
          t(m["status"]), dose_text(m, lang), _val(m["frequency"], lang), _dur_text(m, lang) + "".join(f" [{a['note']}]" for a in m.get("adherence", [])),
          t(m["prescribed"]), _val(m["reason_stopped"], lang), _q(m["evidence"], 3)] for m in abx]
        or [[t("No antibiotic mentioned") if lang == "en" else "ಆಂಟಿಬಯೋಟಿಕ್ ಉಲ್ಲೇಖವಿಲ್ಲ", "", "", "", "", "", "", ""]])

    a = extraction["allergies"]
    arows = [[t(a["status"]), t(a["value"]), _q([e for e in a["evidence"] if not any(e is x["evidence"] for x in a.get("reactions", []))], 2)]]
    for x in a.get("reactions", []):
        what = ", ".join(x["symptoms"])
        when = f"historical ({x['timing']})" if x["kind"] == "historical" else "current (recent)"
        arows.append([f"reaction - {when} - {t(NEEDS_VERIFICATION)}", f"{what} after {x['medicine']}; {x['note']}", _q([x["evidence"]], 1)])
    if a["status"] == "reaction_reported" and a.get("other_allergies_denied"):
        arows = arows[1:] + [["other allergies - denied", "The patient said there is no other allergy.", _q(a["other_denied_evidence"], 1)],
                             ["confirmed allergy - not established", "The reported reaction is not a confirmed allergy; it should be verified by a healthcare professional.", ""]]
    elif a["status"] == "reaction_reported":
        arows = arows[1:] + [[t(NOT_MENTIONED), "No explicit allergy statement was made. The reactions above are reported events, not confirmed allergies.", ""]]
    add("allergies", "7. Allergies", ["Status", "Details", "Source quote"], arows)

    adv = [x for x in extraction["advice"] if x["kind"] in ("advice", "investigation", "caution") and not (set(x.get("kinds", [])) & {"emergency", "bring_documents", "referral", "follow_up"})]
    add("advice", "8. Advice Given", ["Advice", "Type"], [[x["text"], t(x["kind"]) + ("  [" + "; ".join(x["flags"]) + "]" if x["flags"] else "")] for x in adv] or [[t(NOT_MENTIONED), ""]])
    fu = [x for x in extraction["advice"] if x["kind"] in ("referral", "follow_up", "emergency", "bring_documents")]

    def _adv_type(x):
        en = {"referral": "Referral (see a healthcare professional)", "follow_up": "Follow-up visit", "emergency": "Emergency care advice", "bring_documents": "Bring prescription / medicine strips"}
        # one sentence can hold several instructions ("go to the PHC today and take the strip"): show every follow-up kind, not only the first
        ks = [k for k in (x.get("kinds") or [x["kind"]]) if k in en] or [x["kind"]]
        s = " + ".join((en.get(k, k) if lang == "en" else t(k)) for k in ks) + (" - prompt" if x.get("urgency") and lang == "en" else "")
        if x.get("condition"):
            s += f" (if {x['condition']})"
        return s + ("  [" + "; ".join(x["flags"]) + "]" if x["flags"] else "")
    add("followup", "9. Follow-up Information", ["Advice", "Type"], [[x["text"], _adv_type(x)] for x in fu] or [[t(NOT_MENTIONED), ""]])

    key = "text_kn" if lang == "kn" else "text_en"
    prompts = amr_review["prompts"]
    add("amr", "10. AMR-Related Review", ["Review prompt", "Category", "Source quote"],
        [[(p["text_kn"] or p["text_en"]) if lang == "kn" else p["text_en"], p["category"], _q(p["evidence"], 1)] for p in prompts] or [[t(NOT_MENTIONED), "", ""]],
        note=amr_review["disclaimer_kn"] if lang == "kn" else amr_review["disclaimer_en"])

    ver = extraction["verification"]
    add("verification", "11. Information Requiring Verification", ["Item", "Reason", "Source quote"],
        [[v["field"], v["reason"], _q(v["evidence"], 1)] for v in ver] or [["-", "-", ""]])

    if lang == "kn":
        _kn_generated_cells(sec)
    return {"lang": lang, "title": _title(lang, status),
            "generated": datetime.now().strftime("%Y-%m-%d %H:%M"), "status": status, "asr_model": asr_model, "sections": sec,
            "footer": amr_review["disclaimer_kn"] if lang == "kn" else amr_review["disclaimer_en"]}


_KN_NAMES = {**{c: v[0] for c, v in _L.SYMPTOMS.items()}, **{c: v[0] for c, v in _L.CONDITIONS.items()},
             **{c: v[0] for c, v in _L.ANTIBIOTICS.items()}, **{c: v[0] for c, v in _L.OTHER_MEDICINES.items()}}
_ITEM_RE = re.compile(r"^(Symptom|Medicine|History): ([a-z][a-z /\-]*?)(?= - |$)")


def _kn_generated_cells(sections: list) -> None:
    """Translate fixed English phrases in generated cells of the Kannada report. Spoken words are never touched:
    the source-quote column and the 'Advice' column (the ASHA's own words) are skipped."""
    spoken = {tr("Source quote", "kn"), tr("Advice", "kn")}
    for s in sections:
        skip = {i for i, c in enumerate(s["columns"]) if c in spoken}
        for row in s["rows"]:
            for i, cell in enumerate(row):
                if i in skip or not isinstance(cell, str):
                    continue
                cell = _ITEM_RE.sub(lambda m: f"{m.group(1)}: {_KN_NAMES.get(m.group(2), m.group(2))} ({m.group(2)})" if m.group(2) in _KN_NAMES else m.group(0), cell)
                row[i] = tr_cell(cell, _KN_NAMES)


# ----------------------------------------------------------------------------- exporters
def to_markdown(rep: dict) -> str:
    lines = [f"# {rep['title']}", f"_Generated: {rep['generated']} · Status: {rep['status']}_"]
    ap = rep.get("approval")
    if ap:
        lines.append(f"_Approved by {ap['reviewer']} at {ap['approved_at']}_")
    elif not str(rep.get("status", "")).lower().startswith("approved"):
        lines.append("> **DRAFT - NOT APPROVED.** This is not a medical record until a reviewer approves it.")
    lines.append("")
    for s in rep["sections"]:
        lines += [f"## {s['title']}", ""]
        lines.append("| " + " | ".join(s["columns"]) + " |")
        lines.append("|" + "---|" * len(s["columns"]))
        for r in s["rows"]:
            lines.append("| " + " | ".join(str(c).replace("|", "/").replace("\n", " ") for c in r) + " |")
        if s.get("note"):
            lines += ["", f"> {s['note']}"]
        lines.append("")
    lines += ["---", rep["footer"]]
    return "\n".join(lines)


def to_json(extraction: dict, amr_review: dict, rep: dict, transcript: dict | None = None) -> str:
    from . import schema
    structured = schema.to_structured(extraction, amr_review)
    return json.dumps({"report": rep, "structured": structured, "structured_errors": schema.validate(structured), "extraction": extraction, "amr_review": {k: v for k, v in amr_review.items() if k != "education"},
                       "transcript": transcript}, ensure_ascii=False, indent=2, default=str)


def to_csv(rep: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["section", "row", "column", "value"])
    w.writerow(["meta", 1, "status", rep["status"]])
    if rep.get("approval"):
        w.writerow(["meta", 2, "approved_by", rep["approval"]["reviewer"]])
        w.writerow(["meta", 3, "approved_at", rep["approval"]["approved_at"]])
    for s in rep["sections"]:
        for i, r in enumerate(s["rows"], 1):
            for c, v in zip(s["columns"], r):
                w.writerow([s["title"], i, c, v])
    return buf.getvalue()


# ----------------------------------------------------------------------------- PDF
_FONT_CANDIDATES = [
    os.environ.get("KANNADA_FONT", ""),
    str(Path(__file__).resolve().parent.parent / "fonts" / "NotoSansKannada-Regular.ttf"),
    "/usr/share/fonts/truetype/noto/NotoSansKannada-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSerifKannada-Regular.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansKannada-Regular.ttf",
    "C:/Windows/Fonts/Nirmala.ttf", "C:/Windows/Fonts/tunga.ttf", "C:/Windows/Fonts/Nirmala UI.ttf",
    "/System/Library/Fonts/Supplemental/Kannada Sangam MN.ttc", "/Library/Fonts/Kannada MN.ttc",
    "/usr/share/fonts/truetype/freefont/FreeSerif.ttf", "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
]


def find_kannada_font() -> str | None:
    for p in _FONT_CANDIDATES:
        if p and Path(p).exists():
            return p
    return None


def to_pdf(rep: dict, font_path: str | None = None) -> bytes:
    """Render the report to PDF with fpdf2. Kannada needs (a) a Kannada font and (b) uharfbuzz for shaping."""
    from fpdf import FPDF
    font_path = font_path or find_kannada_font()
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(True, 14)
    pdf.set_margins(10, 10, 10)
    fam = "helvetica"
    shaped = False
    if font_path:
        pdf.add_font("kn", "", font_path)
        pdf.add_font("kn", "B", font_path)  # same file; bold simulated by heading size/colour
        fam = "kn"
        _latin = next((c for c in (str(Path(__file__).resolve().parent.parent / "fonts" / "DejaVuSans.ttf"),
                                   "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf",
                                   "/System/Library/Fonts/Supplemental/Arial.ttf") if Path(c).exists()), None)
        if _latin:  # Kannada fonts lack Latin glyphs; English words in Kannada reports need a fallback
            pdf.add_font("latin", "", _latin)
            pdf.set_fallback_fonts(["latin"])
        try:
            import uharfbuzz  # noqa: F401
            pdf.set_text_shaping(True)
            shaped = True
        except ImportError:
            pass
    pdf.add_page()
    pdf.set_font(fam, "B" if fam == "helvetica" else "", 15)
    pdf.set_text_color(20, 60, 90)
    pdf.multi_cell(0, 8, _safe(rep["title"], fam), new_x="LMARGIN", new_y="NEXT")
    if not str(rep.get("status", "")).lower().startswith("approved"):
        pdf.set_font(fam, "B" if fam == "helvetica" else "", 11)
        pdf.set_text_color(190, 30, 30)
        pdf.multi_cell(0, 6, _safe("DRAFT - NOT APPROVED. This is not a medical record until a reviewer approves it.", fam), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(fam, "", 9)
    pdf.set_text_color(90, 90, 90)
    pdf.multi_cell(0, 5, _safe(f"Generated {rep['generated']}  |  Status: {tr(rep['status'], rep['lang'])}  |  ASR: {rep['asr_model'] or 'n/a (typed transcript)'}", fam),
                   new_x="LMARGIN", new_y="NEXT")
    if rep.get("approval"):
        pdf.set_text_color(0, 100, 40)
        pdf.multi_cell(0, 5, _safe(f"Approved by {rep['approval']['reviewer']} at {rep['approval']['approved_at']}  (human review)", fam), new_x="LMARGIN", new_y="NEXT")
    if font_path is None and rep["lang"] == "kn":
        pdf.set_text_color(180, 0, 0)
        pdf.multi_cell(0, 5, "No Kannada font found: set KANNADA_FONT to a Noto Sans Kannada .ttf. Kannada text may be missing.", new_x="LMARGIN", new_y="NEXT")
    if font_path and not shaped:
        pdf.set_text_color(180, 0, 0)
        pdf.multi_cell(0, 5, "uharfbuzz not installed: Kannada conjuncts may render incorrectly (pip install uharfbuzz).", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    for s in rep["sections"]:
        pdf.set_text_color(20, 60, 90)
        pdf.set_font(fam, "B" if fam == "helvetica" else "", 11.5)
        pdf.multi_cell(0, 7, _safe(s["title"], fam), new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0, 0, 0)
        pdf.set_font(fam, "", 8.5)
        ncol = len(s["columns"])
        widths = _col_widths(s["key"], ncol)
        with pdf.table(col_widths=widths, text_align="LEFT", line_height=4.4, borders_layout="HORIZONTAL_LINES",
                       headings_style=_heading_style(fam)) as table:
            hdr = table.row()
            for c in s["columns"]:
                hdr.cell(_safe(c, fam))
            for r in s["rows"]:
                row = table.row()
                for c in r:
                    row.cell(_safe(str(c), fam))
        if s.get("note"):
            pdf.set_font(fam, "", 8)
            pdf.set_text_color(90, 90, 90)
            pdf.multi_cell(0, 4.2, _safe(s["note"], fam), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)
    pdf.set_font(fam, "", 8)
    pdf.set_text_color(120, 0, 0)
    pdf.multi_cell(0, 4.2, _safe(rep["footer"], fam), new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def _heading_style(fam):
    from fpdf.fonts import FontFace
    return FontFace(emphasis="BOLD" if fam == "helvetica" else None, color=(255, 255, 255), fill_color=(40, 90, 130))


def _col_widths(key: str, n: int):
    presets = {
        "patient": (22, 40, 38), "chief": (15, 45, 40), "symptoms": (22, 14, 14, 16, 34), "history": (22, 14, 10, 54),
        "medications": (16, 10, 12, 12, 12, 38), "antibiotics": (14, 9, 9, 10, 10, 18, 14, 16), "allergies": (18, 32, 50),
        "advice": (80, 20), "followup": (80, 20), "amr": (62, 12, 26), "verification": (24, 38, 38),
    }
    w = presets.get(key, tuple([100 / n] * n))
    return w if len(w) == n else tuple([100 / n] * n)


def _safe(text: str, fam: str) -> str:
    """Core PDF fonts can't encode Kannada; with a TTF font everything is fine."""
    text = str(text).replace("\u200b", "")
    if fam == "helvetica":
        return text.encode("latin-1", "replace").decode("latin-1")
    return text
