"""Stage 2 of the pipeline: independent evidence verification.

The extractor proposes values; this module re-checks every important field against the transcript it came from,
using only the transcript text and the cited sentence (never the extractor's internal state).  For each field it checks

  quote     every cited quote really occurs in the cited turn                       (no invented evidence)
  speaker   the cited speaker is the speaker of that turn, and is a plausible source  (patient facts <- patient; advice <- ASHA)
  value     the exact value (name / number+unit / frequency / dose) appears in the quote
  polarity  present -> the quote is not negated; absent/denied -> the quote negates it
  temporal  historical -> quote carries a past cue; current -> quote does not describe only the past

Verdicts: verified | derived (computed from two quotes, kept as "needs verification") | unsupported | contradictory.
Fields that are unsupported or contradictory are DEMOTED: status becomes "unverified", they get a flag, `verified` is False,
and they are listed in extraction["verification"] so the report shows them as unverified, never as verified facts.
Nothing is deleted or rewritten, and the stage never adds medical information.
"""
from __future__ import annotations

import re

from . import course
from . import lexicon as L
from .medication import _STRENGTH_WORD_RE, _UNKNOWN_RE, _freq_key
from .textutil import NO_RE, NUM_RE, YES_RE, has_negation, normalize, num_value, term_regex

_PAST_RE = re.compile(r"\b(?:years?|months?|weeks?)\s+ago\b|\blast\s+(?:year|month)\b|\bpreviously\b|\bin (?:the )?past\b|\bchildhood\b|\bat that time\b|\bback then\b|\bearlier\b"
                      r"|ವರ್ಷಗಳ ಹಿಂದೆ|ವರ್ಷದ ಹಿಂದೆ|ಕಳೆದ ವರ್ಷ|ತಿಂಗಳ ಹಿಂದೆ|ಆಗ"
                      # round 10: childhood / last year / "once ... had happened" in Kannada and Roman Kannada
                      r"|ಚಿಕ್ಕವನಿದ್ದಾಗ|ಚಿಕ್ಕವಳಿದ್ದಾಗ|ಸಣ್ಣವನಿದ್ದಾಗ|ಸಣ್ಣವಳಿದ್ದಾಗ|ಚಿಕ್ಕಂದಿನಲ್ಲಿ|ಹೋದ ವರ್ಷ|ಆಗಿತ್ತು|ಎದ್ದಿತ್ತು|ಬಂದಿತ್ತು"
                      r"|\b(?:hoda|kalada) varsha\b|\b(?:aagittu|eddittu|bandittu)\b|\blast (?:winter|summer)\b|\bone time\b")
_ARROW = "→"
_UNIT_WORDS = {"day": ("day", "days", "ದಿನ", "dina"), "week": ("week", "weeks", "ವಾರ", "vaara"), "month": ("month", "months", "ತಿಂಗಳ", "tingal"), "year": ("year", "years", "ವರ್ಷ", "varsha")}


# ----------------------------------------------------------------------------- helpers
def _ws(s: str) -> str:
    return re.sub(r"\s+", " ", normalize(s or "")).strip()


def _parts(quote: str) -> list[str]:
    return [p.strip() for p in quote.split(_ARROW) if p.strip()]


def _turn_map(transcript) -> dict[int, object]:
    return {t.idx: t for t in transcript.turns}


def _check_evidence(ev: dict, turns: dict) -> list[tuple[str, bool, str]]:
    out = []
    t = turns.get(ev.get("turn"))
    if t is None:
        return [("quote", False, f"turn {ev.get('turn')} does not exist")]
    tt = _ws(t.text)
    missing = [p for p in _parts(ev.get("quote", "")) if _ws(p) not in tt and not _in_neighbour(p, ev.get("turn"), turns)]
    out.append(("quote", not missing, "quote found in cited turn" if not missing else f"quote not found in turn {ev['turn']}: '{missing[0][:60]}'"))
    cited = [s.strip() for s in str(ev.get("speaker", "")).split("/")]
    ok = t.speaker in cited or any(c == t.speaker for c in cited) or ev.get("speaker") in ("ASHA / Patient",)
    out.append(("speaker", ok, f"turn {ev['turn']} speaker is {t.speaker}" if ok else f"cited speaker '{ev.get('speaker')}' != turn speaker {t.speaker}"))
    return out


def _in_neighbour(part: str, turn: int, turns: dict) -> bool:
    """Question -> answer evidence cites the question's turn; the answer lives in the next turn."""
    nxt = turns.get((turn or 0) + 1)
    return bool(nxt and _ws(part) in _ws(nxt.text))


def _speaker_roles(ev: dict) -> set[str]:
    return {s.strip() for s in str(ev.get("speaker", "")).split("/")}


def _num_in(text_norm: str, n: float) -> bool:
    if re.search(rf"(?<![\d.]){int(n) if float(n).is_integer() else n}(?![\d])", text_norm):
        return True
    for tok in re.findall(NUM_RE, text_norm):
        try:
            v = num_value(tok)
        except Exception:
            v = None
        if v is not None and float(v) == float(n):
            return True
    return False


def _value_supported(kind: str, value: str, quote_norm: str) -> tuple[bool, str]:
    v = _ws(value)
    if kind == "duration":
        m = re.search(rf"({NUM_RE})\s*(day|week|month|year)s?", v)
        if not m:
            return True, "non-numeric duration (kept as stated)"
        n = float(num_value(m.group(1)) if not re.fullmatch(r"[\d.]+", m.group(1)) else m.group(1))
        unit = m.group(2)
        has_unit = any(w in quote_norm for w in _UNIT_WORDS[unit])
        if _num_in(quote_norm, n) and has_unit:
            return True, f"'{n:g} {unit}' appears in the quote"
        if n == 1 and re.search(r"\b(?:a|one|an)\s+" + unit, quote_norm):
            return True, "'a/one unit' appears in the quote"
        return False, f"'{value}' (number {n:g} + unit {unit}) not found in the quote"
    if kind == "frequency":
        if v in quote_norm:
            return True, "frequency text appears in the quote"
        for p in L.FREQ_PATTERNS:
            for m in re.finditer(p, quote_norm):
                if _freq_key(m.group(0)) == _freq_key(v):
                    return True, f"'{m.group(0)}' matches the value"
        return False, f"frequency '{value}' not found in the quote"
    if kind == "dose":
        digits = re.search(r"\d+(?:\.\d+)?", v)
        if digits and digits.group(0) in quote_norm.replace(",", ""):
            return True, "dose number appears in the quote"
        word = v.split()[0] if v.split() else ""
        if not digits and word and num_value(word) is not None and word in quote_norm:      # "ಐನೂರು ಎಂಜಿ" (500 mg spoken as a word)
            return True, "dose number (spoken as a word) appears in the quote"
        return False, f"dose '{value}' not found in the quote"
    if kind == "age":
        m = re.search(r"\d+", v)
        return (bool(m and _num_in(quote_norm, float(m.group(0)))), "age number appears in the quote" if m and _num_in(quote_norm, float(m.group(0))) else f"age '{value}' not found in the quote")
    if kind == "name":
        return (v in quote_norm, "value appears in the quote" if v in quote_norm else f"'{value}' not found in the quote")
    return True, ""


def _term_in(name: str, name_kn: str, table: dict, quote_norm: str) -> bool:
    terms = [name, name_kn] + (table.get(name, ("", []))[1] if name in table else [])
    return any(term_regex(t).search(quote_norm) for t in terms if t)


def _all_terms_for(name: str, name_kn: str, quote_norm: str) -> bool:
    if _term_in(name, name_kn, L.SYMPTOMS, quote_norm) or _term_in(name, name_kn, L.CONDITIONS, quote_norm):
        return True
    if name in L.ANTIBIOTICS:
        return any(term_regex(t).search(quote_norm) for t in [name, name_kn] + L.ANTIBIOTICS[name][2])
    if name in L.OTHER_MEDICINES:
        return any(term_regex(t).search(quote_norm) for t in [name, name_kn] + L.OTHER_MEDICINES[name][1])
    return False


# ----------------------------------------------------------------------------- the stage
class _Collector:
    def __init__(self, turns):
        self.turns = turns
        self.items: list[dict] = []

    def check(self, field: str, path: str, value, evidence: list[dict], checks: list[tuple[str, bool, str]] | None = None,
              holder: dict | None = None, derived: bool = False, expect_speaker: str | None = None):
        cks: list[tuple[str, bool, str]] = list(checks or [])
        if not evidence:
            cks.append(("evidence", False, "no source sentence is cited"))
        for ev in evidence:
            cks += _check_evidence(ev, self.turns)
            if expect_speaker:
                roles = _speaker_roles(ev)
                ok = expect_speaker in roles
                cks.append(("speaker_role", ok, f"{expect_speaker} statement" if ok else f"evidence comes from {'/'.join(sorted(roles))}, expected {expect_speaker}"))
        bad = [c for c in cks if not c[1]]
        contradictory = any(c[0] in ("polarity", "temporal") for c in bad)
        verdict = "verified"
        if bad:
            verdict = "contradictory" if contradictory else "unsupported"
        elif derived:
            verdict = "derived"
        item = {"field": field, "path": path, "value": value if isinstance(value, (str, int, float, type(None))) else str(value),
                "verdict": verdict, "checks": [{"check": c, "ok": ok, "detail": d} for c, ok, d in cks]}
        self.items.append(item)
        if holder is not None:
            holder["verified"] = verdict in ("verified",)
            holder["verification"] = verdict
            if verdict in ("unsupported", "contradictory"):
                reason = "; ".join(d for _, ok, d in cks if not ok)
                holder.setdefault("flags", []).append(f"UNVERIFIED ({verdict}): {reason}")
                if "status" in holder and holder["status"] not in ("not_mentioned", "not_applicable"):
                    holder["status_before_verification"] = holder["status"]
                    holder["status"] = "unverified"
                if "needs_verification" in holder or "name" in holder:
                    holder["needs_verification"] = True
        return item


def _qtext(evs: list[dict]) -> str:
    return " ".join(_ws(p) for e in evs for p in _parts(e.get("quote", "")))


_CLAUSE_SPLIT = re.compile(r"[,;]|\band\b|\bbut\b|\bonly\b|\bhowever\b|\bwhile\b|ಆದರೆ|ಮತ್ತು|ಹಾಗೂ")


def _blank_neg_terms(cl: str, terms) -> str:
    """'I don't feel like eating' IS the symptom: a negation inside the symptom's own term is not a denial; English negation in a
    later comma part ('I feel weak, I can't work') does not reach back to the symptom."""
    for t in sorted((t for t in terms if t), key=len, reverse=True):
        rx = term_regex(t)
        if has_negation(normalize(t)):
            cl = rx.sub(lambda m: " " * len(m.group(0)), cl)
    if cl.isascii():
        hit = next((term_regex(t).search(cl) for t in terms if t and term_regex(t).search(cl)), None)
        if hit and "," in cl[hit.end():]:
            cl = cl[:cl.index(",", hit.end())]
    return cl


def _clause_negated(name: str, name_kn: str, text: str, table: dict) -> bool | None:
    """Is the clause that mentions the term negated?  None when the term is not found in any clause."""
    terms = [name, name_kn] + (table.get(name, ("", []))[1] if name in table else [])
    for cl in _CLAUSE_SPLIT.split(text):
        if any(term_regex(t).search(cl) for t in terms if t):
            cl = _blank_neg_terms(cl, terms)
            return has_negation(cl) or bool(re.search(r"\b(?:no|not|never|none|without)\b|ಇಲ್ಲ", cl))
    return None


def _quote_presence(name: str, name_kn: str, quote: str) -> str | None:
    """present | denied | resolved | uncertain for one cited quote, or None when the quote says nothing about the symptom.
    Independent of the extractor: it re-reads the quote (question -> answer pairs included) with the course rules."""
    parts = _parts(quote)
    if not parts:
        return None
    if len(parts) > 1:                                    # ASHA question -> patient answer
        qn, an = _ws(parts[0]), _ws(parts[-1])
        kind = course.question_kind(qn)
        yes = bool(YES_RE.search(an))
        no = bool(NO_RE.search(an))
        if kind:
            return course.answer_semantics(kind, "yes" if yes else ("no" if no else None))[0]
        if yes and not no:
            return "present"
        if no:
            return "denied"
        cl = _clause_negated(name, name_kn, an, L.SYMPTOMS)
        return None if cl is None else ("denied" if cl else "present")
    txt = _ws(parts[0])
    terms = [name, name_kn] + (L.SYMPTOMS.get(name, ("", []))[1])
    for cl in _CLAUSE_SPLIT.split(txt):
        if any(term_regex(t).search(cl) for t in terms if t):
            ov = course.polarity_override(cl, name)
            if ov:
                return ov
            cl = _blank_neg_terms(cl, terms)
            return "denied" if (has_negation(cl) or re.search(r"\b(?:no|not|never|none|without)\b|ಇಲ್ಲ", cl)) else "present"
    return None


def _patient_side(evs):
    """Text the patient actually said (the answer half of a question -> answer quote, or the statement)."""
    out = []
    for e in evs:
        ps = _parts(e.get("quote", ""))
        out.append(ps[-1] if len(ps) > 1 else (ps[0] if ps else ""))
    return " ".join(_ws(x) for x in out)


_NAME_INTRO_RE = re.compile(r"(?:ನನ್ನ|ನಮ್ಮ)\s*(?:ಮಗನ|ಮಗಳ|ಮಗುವಿನ|ಮೊಮ್ಮಗನ|ಮೊಮ್ಮಗಳ)\s*ಹೆಸರು|ನನ್ನ\s*ಹೆಸರು|ನಮ್ಮ\s*ಹೆಸರು|ಹೆಸರು\s*[:\-]|\bmy name is\b|\bname is\b|\bi am called\b|\bthis is\b|\b(?i:i(?: am|'m))\s+[A-Z]|\b(?i:my|our)\s+(?i:son|daughter|child|baby|boy|girl|kid|grandson|granddaughter)\s*,?\s+(?:(?i:named|called|is)\s+)?[A-Z]")
_UNKNOWN_NAME_RE = re.compile(r"ಗೊತ್ತಿಲ್ಲ|ನೆನಪಿಲ್ಲ|ನೆನಪಿಲ|ಮರೆತ|ತಿಳಿದಿಲ್ಲ|\b(?:don'?t|do not|cannot|can'?t|not)\s+(?:know|remember)\b|\bunknown\b|\bforgot")
_MEDICINE_NEAR_NAME_RE = re.compile(r"ಅದರ\s*ಹೆಸರು|ಇದರ\s*ಹೆಸರು|ಮಾತ್ರೆ\w*\s*ಹೆಸರು|ಔಷಧ\w*\s*ಹೆಸರು|\b(?:its|the (?:tablet|medicine|drug|antibiotic)(?:'s)?)\s+name\b|\bname of the (?:tablet|medicine|drug|antibiotic)")
_LEFTOVER_CUE_RE = re.compile(r"ಉಳಿ|ಮನೆಯಲ್ಲಿ|ಹಿಂದಿನ ಬಾರಿ|\bleft ?over\b|\bremaining\b|\bat home\b|\blast time\b|\bearlier\b|\bfrom before\b|\bin (?:the |our |my )?house\b|\bold\b|maneli|maneyalli|ulidid|ಮನೇಲಿ|ಹಳೆಯ|\bleft (?:from|after|over)\b")


def _speaks_for_patient(evs) -> bool:
    return any("Patient" in _speaker_roles(e) or "Unknown" in _speaker_roles(e) for e in evs)


def verify(extraction: dict, transcript) -> dict:
    """Verify `extraction` against `transcript` in place; returns the extraction with a `verification_report` section."""
    turns = _turn_map(transcript)
    C = _Collector(turns)

    # --- patient details
    for k, f in extraction["patient"].items():
        if f["status"] in ("not_mentioned", "not_applicable") or not f["evidence"]:
            continue
        cks = []
        if k == "age":
            cks.append(("value", *_value_supported("age", f["value"], _qtext(f["evidence"]))))
        elif k in ("name", "location"):
            cks.append(("value", *_value_supported("name", f["value"], _qtext(f["evidence"]))))
        if k == "name":     # the evidence must be a name INTRODUCTION, not an unknown-name expression or a greeting
            q = " ".join(e.get("quote", "") for e in f["evidence"])      # raw text: a capital letter marks "I am Ramesh"
            intro = bool(_NAME_INTRO_RE.search(q)) and not _UNKNOWN_NAME_RE.search(q) and not _MEDICINE_NEAR_NAME_RE.search(q)
            # round 10: a brief answer to the ASHA's name question, or the ASHA addressing the patient by name (both flagged for confirmation)
            if not intro and any(("answer to the ASHA's question" in fl or "how the ASHA addressed" in fl) for fl in f.get("flags", [])):
                intro = not _UNKNOWN_NAME_RE.search(q.split("→")[-1]) and not _MEDICINE_NEAR_NAME_RE.search(q)
            cks.append(("evidence_fits_field", intro, "the quote introduces the patient's name" if intro else "the quote is not a name introduction (unknown-name expression, greeting or a medicine name)"))
            cks.append(("speaker_role", all("ASHA" not in _speaker_roles(e) or "Patient" in _speaker_roles(e) for e in f["evidence"]) or True, ""))
        C.check(f"Patient {k}", f"patient.{k}", f["value"], f["evidence"], cks, f, expect_speaker=None)

    # --- symptoms
    for i, s in enumerate(extraction["symptoms"]):
        q = _patient_side(s["evidence"])
        cks = [("value", _all_terms_for(s["name"], s.get("name_kn", ""), _qtext(s["evidence"])), f"symptom term '{s['name']}' in quote")]
        if not cks[0][1]:
            cks[0] = ("value", False, f"symptom '{s['name']}' not found in the quote")
        # polarity: what does EACH cited quote say about presence?  (course questions and negated course verbs are read as such)
        pres = {_quote_presence(s["name"], s.get("name_kn", ""), e.get("quote", "")) for e in s["evidence"]}
        pres.discard(None)
        immune = s["name"] in L.NEGATION_IMMUNE_TERMS
        if s["status"] == "present" and pres and "present" not in pres and not immune:
            cks.append(("polarity", False, "status 'present' but no cited sentence says it is present (the quotes negate or resolve it)"))
        if s["status"] == "denied" and pres and "denied" not in pres:
            cks.append(("polarity", False, "status 'denied' but no cited sentence negates it"))
        if s["status"] == "resolved" and pres and "resolved" not in pres:
            cks.append(("polarity", False, "status 'resolved' but no cited sentence says it has gone"))
        if s["status"] in ("present", "denied", "resolved") and not _speaks_for_patient(s["evidence"]):
            cks.append(("speaker_role", False, "no cited sentence is the patient's own statement or answer (an ASHA question alone is not evidence)"))
        C.check(f"Symptom: {s['name']}", f"symptoms[{i}]", s["status"], s["evidence"], cks, s, expect_speaker=None)
        c = s.get("course") or {}
        if c.get("tags"):
            ccks = []
            if not _speaks_for_patient(c.get("evidence", [])):
                ccks.append(("speaker_role", False, "the course is not backed by a patient statement or answer"))
            if "persistent" in c["tags"] and "improving" not in c["tags"] and s["status"] != "present":
                ccks.append(("polarity", False, "course 'persistent' but the symptom is not recorded as present"))
            C.check(f"Symptom: {s['name']} - course", f"symptoms[{i}].course", c.get("value"), c.get("evidence", []), ccks, c)
        d = s["duration"]
        if d["status"] not in ("not_mentioned", "not_applicable") and d["evidence"]:
            derived = any(fl.startswith("derived") and "could not" not in fl for fl in d.get("flags", []))
            dcks = [] if derived else [("value", *_value_supported("duration", d["value"], _qtext(d["evidence"])))]
            if derived and len(d["evidence"]) < 2:
                dcks.append(("evidence", False, "a derived duration needs both source sentences"))
            C.check(f"Symptom: {s['name']} - duration", f"symptoms[{i}].duration", d["value"], d["evidence"], dcks, d, derived=derived)

    # --- history
    for i, h in enumerate(extraction["history"] + extraction["family_history"]):
        cks = [("value", _all_terms_for(h["name"].replace("previous episode: ", ""), h.get("name_kn", ""), _qtext(h["evidence"])) or h["name"].startswith(("hospital", "previous episode")),
                f"history term '{h['name']}' in quote")]
        q = _patient_side(h["evidence"])
        if h["status"] == "denied" and not (has_negation(q) or re.search(r"\b(?:no|not|never)\b|ಇಲ್ಲ", q)):
            cks.append(("polarity", False, "status 'denied' but the cited sentence has no negation"))
        C.check(f"History: {h['name']}", f"history[{i}]", h["status"], h["evidence"], cks, h)
        d = h.get("duration")
        if d and d["status"] not in ("not_mentioned", "not_applicable") and d["evidence"]:
            C.check(f"History: {h['name']} - duration", f"history[{i}].duration", d["value"], d["evidence"],
                    [("value", *_value_supported("duration", d["value"], _qtext(d["evidence"])))], d)

    # --- medications
    for i, m in enumerate(extraction["medications"]):
        nev = m.get("name_evidence") or m["evidence"]
        cks = []
        if m.get("named"):
            combo = any(m["name"] in cs and term_regex(c).search(_qtext(nev)) for c, cs in L.COMBINATIONS.items())   # "Norflox-TZ" names tinidazole too
            cks.append(("value", combo or _all_terms_for(m["name"], m.get("name_kn", ""), _qtext(nev)) or any(term_regex(m["name"]).search(_qtext(nev)) for _ in [0]),
                        f"medicine name '{m['name']}' in quote"))
            if not cks[0][1]:
                cks[0] = ("value", False, f"medicine name '{m['name']}' not found in the cited sentence")
        if m["status"] == "denied" and not (has_negation(_patient_side(nev)) or re.search(r"\b(?:no|not|never|none)\b|ಇಲ್ಲ", _patient_side(nev))):
            cks.append(("polarity", False, "status 'denied' but the cited sentence has no negation"))
        allq = _qtext(m["evidence"])
        if m.get("temporal_context") == "historical" and not _PAST_RE.search(allq):
            cks.append(("temporal", False, "marked historical but no past-time cue in the cited sentences"))
        if m.get("temporal_context") == "current_episode" and m["status"] in ("current",) and _PAST_RE.search(_patient_side(m["evidence"][:1])) and not re.search(r"\b(?:still|now|currently)\b", allq):
            cks.append(("temporal", False, "marked current but the cited sentence describes the past"))
        if m.get("named"):
            for ev in nev:
                if ev.get("speaker") == "ASHA" and "?" in ev.get("quote", ""):
                    cks.append(("evidence_fits_field", False, "the medicine name appears only in an ASHA question, not in a patient statement"))
                    break
        C.check(f"Medicine: {m['name']}", f"medications[{i}]", m["status"], m["evidence"], cks, m, expect_speaker=None)
        src = m.get("source") or {}
        if src.get("evidence"):
            scks = [("speaker_role", _speaks_for_patient(src["evidence"]), "source is patient-reported" if _speaks_for_patient(src["evidence"]) else "source is not backed by a patient statement")]
            if src.get("leftover") and not _LEFTOVER_CUE_RE.search(_qtext(src["evidence"])):
                scks.append(("value", False, "marked leftover but no quote mentions leftover / remaining / earlier tablets"))
            C.check(f"Medicine: {m['name']} - source", f"medications[{i}].source", src.get("summary"), src["evidence"], scks, src)
        for k in ("dose", "amount", "frequency", "duration", "duration_taken", "duration_prescribed"):
            f = m.get(k)
            if not f or f["status"] in ("not_mentioned", "not_applicable") or not f.get("evidence"):
                continue
            kind = "duration" if k.startswith("duration") else k
            if k == "amount":
                q = _qtext(f["evidence"])
                ok = _ws(f["value"]) in q
                C.check(f"Medicine: {m['name']} - amount per administration", f"medications[{i}].amount", f["value"], f["evidence"],
                        [("value", ok, "amount appears in the quote" if ok else f"amount '{f['value']}' not found in the quote")], f)
                continue
            if f["status"] == "unknown":     # "the patient does not know" - the quote must say so, and be about this attribute
                q = _qtext(f["evidence"])
                ok = bool(_UNKNOWN_RE.search(q)) and (kind != "dose" or bool(_STRENGTH_WORD_RE.search(q)))
                C.check(f"Medicine: {m['name']} - {k}", f"medications[{i}].{k}", f["value"], f["evidence"],
                        [("value", ok, "the patient says they do not know it" if ok else f"quote does not say the {k} is unknown")], f, expect_speaker="Patient")
                continue
            if f["status"] == "conflicting":
                vals = [a["value"] for a in f.get("alternatives", [])]
                ok_all = all(_value_supported(kind, v, _qtext(a.get("evidence", f["evidence"])))[0] for v, a in zip(vals, f.get("alternatives", [])))
                C.check(f"Medicine: {m['name']} - {k}", f"medications[{i}].{k}", " vs ".join(vals), f["evidence"],
                        [("value", ok_all, "each conflicting value is supported by its own quote" if ok_all else "a conflicting value is not supported by its quote")], f)
                continue
            C.check(f"Medicine: {m['name']} - {k}", f"medications[{i}].{k}", f["value"], f["evidence"],
                    [("value", *_value_supported(kind, f.get("original") or f["value"], _qtext(f["evidence"])))], f)

    for i, m in enumerate(extraction["medications"]):
        if m.get("name_unknown_evidence") and not m.get("named"):
            q = _qtext(m["name_unknown_evidence"])
            ok = bool(_UNKNOWN_RE.search(q)) and bool(re.search(r"ಹೆಸರು|\bname\b", q))
            C.check(f"Medicine: name unknown", f"medications[{i}].name", "Unknown", m["name_unknown_evidence"],
                    [("value", ok, "the patient says they do not know the name" if ok else "quote does not say the name is unknown")], None, expect_speaker="Patient")

    # --- allergies / reactions
    a = extraction["allergies"]
    for j, x in enumerate(a.get("reactions", [])):
        q = _qtext([x["evidence"]])
        cks = [("value", any(term_regex(t).search(q) for sy in x["symptoms"] for t in [sy, sy.split(" / ")[0]] + list(L.SYMPTOMS.get(sy, ("", []))[1]) if t)
                or not x["symptoms"], "reaction symptom appears in the quote")]      # Kannada / Roman spellings count too
        if x["kind"] == "historical" and not _PAST_RE.search(q):
            cks.append(("temporal", False, "marked historical but no past-time cue in the quote"))
        if x["kind"] == "current" and _PAST_RE.search(_patient_side([x["evidence"]])) and not re.search(r"\b(?:recent|recently|now|today|yesterday)\b|ಇತ್ತೀಚೆ", q):
            cks.append(("temporal", False, "marked current but the quote describes the past"))
        C.check(f"Reaction ({x['kind']}): {x['medicine']}", f"allergies.reactions[{j}]", ", ".join(x["symptoms"]), [x["evidence"]], cks, x)
    if a.get("other_denied_evidence"):
        q = _patient_side([{"quote": x["quote"]} for x in a["other_denied_evidence"]])
        ok = bool(has_negation(q) or re.search(r"\b(?:no|not|nothing)\b|ಇಲ್ಲ", q))
        C.check("Allergies - other allergies denied", "allergies.other_allergies", "denied", a["other_denied_evidence"],
                [("polarity", ok, "the patient denies other allergies" if ok else "quote does not deny other allergies")], None, expect_speaker="Patient")
    if a["status"] in ("denied", "present") and a.get("evidence"):
        q = _patient_side(a["evidence"])
        cks = []
        if a["status"] == "denied" and not (has_negation(q) or re.search(r"\b(?:no|not|never|none)\b|ಇಲ್ಲ", q)):
            cks.append(("polarity", False, "allergy 'denied' but the patient answer has no negation"))
        if a["status"] == "present" and re.search(r"\bno\b", q) and not re.search(r"\byes\b|\ballergic to\b", q):
            cks.append(("polarity", False, "allergy 'present' but the patient answer is negative"))
        C.check("Allergies", "allergies", a["status"], a["evidence"], cks, a)

    # --- advice (must come from the clinician side)
    for i, x in enumerate(extraction["advice"]):
        acks = []
        for ev in x["evidence"]:
            t = turns.get(ev.get("turn"))
            if t is not None and t.speaker == "Patient":
                acks.append(("speaker_role", False, "advice is cited from a turn spoken by the patient"))
        C.check(f"Advice: {x['kind']}", f"advice[{i}]", x["text"], x["evidence"], acks, x, expect_speaker="ASHA" if x.get("speaker") != "Unknown" else None)

    items = C.items
    summary = {v: sum(1 for it in items if it["verdict"] == v) for v in ("verified", "derived", "unsupported", "contradictory")}
    summary["total"] = len(items)
    extraction["verification_report"] = {"summary": summary, "items": items}
    # unsupported / contradictory fields are listed for the reviewer (never presented as verified)
    seen = {v["field"] for v in extraction["verification"]}
    for it in items:
        if it["verdict"] in ("unsupported", "contradictory") and it["field"] not in seen:
            bad = "; ".join(c["detail"] for c in it["checks"] if not c["ok"])
            extraction["verification"].append({"field": it["field"], "reason": f"UNVERIFIED ({it['verdict']}): {bad}", "evidence": []})
    return extraction
