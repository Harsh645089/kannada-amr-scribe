"""Kannada AMR-Aware Medical Voice Scribe - Streamlit app.   Run:  streamlit run app.py

Documentation assistant for ASHA worker-patient conversations. NOT a medical device: it makes no
diagnosis, prescription, resistance prediction or treatment decision.
"""
from __future__ import annotations

import glob
import os
import tempfile
import time
from pathlib import Path

import pandas as pd
import streamlit as st
from datetime import datetime

from scribe import pipeline, quiz, report, storage
from scribe.amr import DISCLAIMER_EN
from scribe.transcript import ASHA, PATIENT, UNKNOWN, Transcript, Turn, clean_text, parse_text

ROOT = Path(__file__).parent
st.set_page_config(page_title="Kannada AMR-Aware Medical Voice Scribe", page_icon="🩺", layout="wide")

PAGES = ["1 · Home", "2 · Transcript", "3 · Extraction", "4 · Report", "5 · AMR Review", "6 · Learning"]
ss = st.session_state
for k, v in {"tr": None, "result": None, "roles": None, "approved": False, "asr_info": None,
             "quiz_done": False, "edited": {}, "approval": None}.items():
    ss.setdefault(k, v)


def analyze() -> bool:
    """(Re)run extraction + AMR review from the current (possibly corrected) transcript. Returns False (and shows the error) on failure."""
    try:
        result = pipeline.analyze_transcript(ss.tr)
    except Exception as e:      # never crash the page: keep the transcript so the user can correct it and retry
        st.error(f"The analysis failed on this transcript ({type(e).__name__}: {e}). The transcript is kept - "
                 "check it on **2 · Transcript** and try again.")
        return False
    ss.result = result
    ss.approved, ss.edited, ss.approval = False, {}, None     # new extraction -> earlier edits/approval no longer apply
    return True


def status_banner():
    """Always-visible review state: a report is a DRAFT until a named reviewer approves it."""
    if ss.approved and ss.approval:
        st.success(f"✅ APPROVED by {ss.approval['reviewer']} ({ss.approval['approved_at']}). Editing the report withdraws the approval.")
    else:
        st.warning("📝 DRAFT - not approved. This is not a medical record until a reviewer approves it on **4 · Report**. Exports are marked DRAFT.")


def file_tag() -> str:
    return "APPROVED" if ss.approved else "DRAFT"


def quality_banner(info):
    q = (info or {}).get("quality") or {}
    if not q or q.get("level") in (None, "unknown"):
        return
    msg = (f"ASR confidence: mean {q['mean_confidence']:.2f}, {q['low_confidence_segments']} of {q['segments']} segments low."
           if q.get("mean_confidence") is not None else "")
    if q["level"] == "low":
        st.error("⚠️ LOW transcription confidence. Listen to the recording and correct the transcript before trusting the extraction. " + msg)
    elif q["level"] == "medium":
        st.warning("Transcription confidence is moderate - check medicine names, numbers and negations. " + msg)
    else:
        st.caption(msg)


def get_report(lang: str) -> dict:
    """Report for the current case: generated rows, overridden by the reviewer's saved cell edits, plus approval info."""
    status = "approved (human reviewed)" if ss.approved else "draft"
    rep = report.build_report(ss.result["extraction"], ss.result["amr"], lang, status, (ss.asr_info or {}).get("model", "") if ss.asr_info else "")
    rep["approval"] = ss.approval if ss.approved else None
    for s in rep["sections"]:
        stored = ss.edited.get(f"{lang}:{s['key']}")
        if stored is not None and all(len(r) == len(s["columns"]) for r in stored):
            s["rows"] = stored
    return rep


def render_role_picker(prefix: str):
    """Audio transcripts start with anonymous speakers; the user confirms who is ASHA / Patient (suggestion pre-selected)."""
    tr: Transcript = ss.tr
    if not (tr.source == "audio" and any(t.speaker == UNKNOWN for t in tr.turns)):
        return
    st.subheader("Confirm who is speaking")
    st.caption("Speaker roles are guessed from pauses and questions. Confirm them - extraction is unreliable until you do.")
    labels = sorted({t.display_label for t in tr.turns})
    sugg = ss.roles or {}
    mapping = {}
    cols = st.columns(len(labels))
    for col, lab in zip(cols, labels):
        opts = [ASHA, PATIENT, UNKNOWN]
        mapping[lab] = col.selectbox(lab, opts, index=opts.index(sugg.get(lab, UNKNOWN)), key=f"{prefix}_role_{lab}",
                                     help="Suggested from who asks more questions - please confirm.")
    if st.button("Apply speaker roles", key=f"{prefix}_apply_roles"):
        tr.snapshot_original()
        pipeline.apply_roles(tr, mapping)
        analyze()
        st.rerun()


@st.cache_resource(show_spinner="Loading Whisper model (first run downloads it - internet needed once)...")
def _load_model(size: str):
    from scribe import asr
    return asr.load_faster_whisper(size)


def show_table(rows: list[dict], empty: str = "⚪ Not mentioned"):
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    else:
        st.markdown(empty)


def badge(status: str) -> str:
    return {"found": "🟢", "present": "🟢", "absent": "🔴", "needs_verification": "🟠",
            "not_mentioned": "⚪"}.get(status, "⚪")


def render_extraction():
    ex = ss.result["extraction"]
    st.header("Medical information extraction")
    st.caption("🟢 found · 🟠 needs verification · ⚪ not mentioned. Every value shows its source quote.")

    def quote(evs):
        return " | ".join(f"“{e['quote']}”" for e in (evs or [])[:2])

    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        st.subheader("Patient details")
        for k, f in ex["patient"].items():
            st.markdown(f"{badge(f['status'])} **{k.title()}:** {f['value']}")
            if f["evidence"]:
                st.caption(quote(f["evidence"]))
    with c2, st.container(border=True):
        st.subheader("Chief complaints")
        f = ex["chief_complaints"]
        st.markdown(f"{badge(f['status'])} {f['value']}")
        st.caption(quote(f["evidence"]))
    with st.container(border=True):
        st.subheader("Symptoms")
        show_table([{"Symptom": s["name"], "ಕನ್ನಡ": s["name_kn"], "Status": s["status"], "Course": report.course_text(s).lstrip(" -") or "Not mentioned", "Duration": s["duration"]["value"],
                     "Severity": s["severity"]["value"], "Notes": "; ".join(s["flags"]), "Evidence": quote(s["evidence"])} for s in ex["symptoms"]], "No symptoms found.")
    with st.container(border=True):
        st.subheader("Medical history")
        rows = [{"Item": h["name"], "Status": h["status"], "When": h["timing"], "Duration": h.get("duration", {}).get("value", ""), "Evidence": quote(h["evidence"])} for h in ex["history"]]
        rows += [{"Item": h["name"] + " (family)", "Status": h["status"], "When": h["timing"], "Evidence": quote(h["evidence"])} for h in ex["family_history"]]
        show_table(rows)
    with st.container(border=True):
        st.subheader("Medicines")
        show_table([{"Medicine": ("Unknown (patient does not know the name)" if m.get("name_unknown_evidence") and not m.get("named") else m["name"]) + (" (possible name, unconfirmed)" if m.get("name_unconfirmed") else ""), "Antibiotic": "Yes" if m["is_antibiotic"] else "No", "Status": m["status"],
                     "Dose": report.dose_text(m, "en"), "Frequency": m["frequency"]["value"], "Duration": m["duration"]["value"],
                     "Prescribed?": m["prescribed"], "Evidence": quote(m["evidence"])} for m in ex["medications"]])
    c3, c4 = st.columns(2)
    with c3, st.container(border=True):
        st.subheader("Allergies")
        a = ex["allergies"]
        st.markdown(f"{badge(a['status'])} **{a['value']}**")
        for x in a.get("reactions", []):
            st.markdown(f"🟠 **Reaction ({x['kind']})**: {', '.join(x['symptoms'])} after {x['medicine']} - needs verification, not a confirmed allergy")
            st.caption(quote([x["evidence"]]))
        st.caption("'Not mentioned' is NOT the same as 'no known allergies'. A reported reaction is not a confirmed allergy.")
    with c4, st.container(border=True):
        st.subheader("Advice and follow-up")
        for a in ex["advice"]:
            st.markdown(f"- **{a['kind']}** ({a['speaker']}): {a['text']}")
        if not ex["advice"]:
            st.markdown("⚪ Not mentioned")
    if ex["verification"]:
        with st.container(border=True):
            st.subheader("🟠 Needs verification")
            for v in ex["verification"]:
                st.markdown(f"- **{v['field']}** — {v['reason']}")


def render_amr():
    am = ss.result["amr"]
    st.header("AMR documentation review")
    st.warning(am["label"] if am.get("label") else "Review prompts, not medical recommendations.")
    st.caption(DISCLAIMER_EN)
    if not am["antibiotics_mentioned"]:
        st.success("No antibiotic was detected in this conversation. (This does not confirm none were taken.)")
    else:
        st.subheader("Antibiotics detected")
        st.dataframe(pd.DataFrame([{"Antibiotic": a["name"], "Name stated?": "Yes" if a["named"] else "No", "Class": a.get("drug_class", ""),
                                    "Dose": report.dose_text(a, "en"), "Frequency": a["frequency"]["value"], "Duration": a["duration"]["value"],
                                    "Prescribed?": a["prescribed"], "Reason stopped": a["reason_stopped"]["value"],
                                    "Conflicts": "; ".join(a.get("conflicts", []))} for a in am["antibiotics"]]),
                     hide_index=True, width="stretch")
    st.subheader("Documentation review prompts")
    icons = {"review": "🟠", "info": "🔵", "conflict": "🔴", "missing": "🟡"}
    for p in am["prompts"]:
        with st.container(border=True):
            st.markdown(f"{icons.get(p['priority'], '🟠')} **{p['category']}** — {p['text_en']}")
            if p.get("text_kn"):
                st.caption(p["text_kn"])
            for e in p.get("evidence", [])[:2]:
                st.caption(f"“{e['quote']}”")
    if not am["prompts"]:
        st.caption("No prompts.")
    st.subheader("Education")
    for e in am["education"]:
        with st.expander(e["title_en"]):
            st.write(e["text_en"])
            st.caption(f"{e['text_kn']}  \nSource: {e['source']}")


def render_downloads():
    """Compact English report + downloads (the full editable report is on page 4)."""
    lang = st.radio("Report language", ["en", "kn"], horizontal=True, key="home_lang", format_func={"en": "English", "kn": "ಕನ್ನಡ (draft translation)"}.get)
    rep = get_report(lang)
    st.caption("Open **4 · Report** to edit cells, approve the record or save it.")
    for sec in rep["sections"]:
        with st.expander(sec["title"], expanded=False):
            show_table([dict(zip(sec["columns"], r)) for r in sec["rows"]])
    c1, c2, c3 = st.columns(3)
    tag = file_tag()
    try:
        c1.download_button("⬇️ PDF", report.to_pdf(rep), file_name=f"report_{lang}_{tag}.pdf", mime="application/pdf", key="home_pdf")
    except Exception as e:
        c1.error(f"PDF failed: {e}")
    c2.download_button("⬇️ JSON", report.to_json(ss.result["extraction"], ss.result["amr"], rep, ss.tr.to_dict()), file_name=f"record_{tag}.json", mime="application/json", key="home_json")
    c3.download_button("⬇️ CSV", report.to_csv(rep), file_name=f"report_{lang}_{tag}.csv", mime="text/csv", key="home_csv")


def render_home_results():
    st.divider()
    st.header("Analysis results")
    status_banner()
    quality_banner(ss.asr_info)
    render_role_picker("home")
    if any(t.speaker == UNKNOWN for t in ss.tr.turns):
        st.error("Some turns have an UNKNOWN speaker, so the extraction below is unreliable (it cannot tell the patient's words from the ASHA's questions). "
                 "Fix the speaker column on **2 · Transcript** (or start each line with 'ASHA:' / 'Patient:') and re-run.")
    for n in ss.tr.notes:
        st.warning(n)
    st.caption("Full analysis of the transcript you just provided. Check each value against its quote; edit the transcript on page 2 if the text is wrong.")
    t1, t2, t3, t4 = st.tabs(["📋 Extraction", "💊 AMR review", "📄 Report & downloads", "📝 Transcript"])
    with t1:
        render_extraction()
    with t2:
        render_amr()
    with t3:
        render_downloads()
    with t4:
        for t in ss.tr.turns:
            st.markdown(f"**{t.speaker}**: {t.text}")


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.title("🩺 AMR-Aware Scribe")
    page = st.radio("Navigate", PAGES, label_visibility="collapsed")
    st.divider()
    st.caption("Documentation assistant for ASHA workers. Not medical advice; no diagnosis, prescription "
               "or treatment decisions. All output must be reviewed by a person.")
    st.caption("🔒 Everything runs locally. Internet is needed only once to download the Whisper model.")

# ---------------------------------------------------------------- 1 Home
if page == PAGES[0]:
    st.title("Kannada AMR-Aware Medical Voice Scribe")
    st.write("Turns a complete ASHA worker–patient conversation (Kannada audio or text) into a structured, "
             "evidence-linked record and highlights **incomplete antibiotic documentation** for review.")
    c1, c2, c3 = st.columns(3)
    c1.info("**Never invents.** Missing = *Not mentioned*; unclear = *Needs verification*. Absence is never turned into a 'no'.")
    c2.info("**Every value has a quote** from the transcript so it can be checked.")
    c3.warning("**AMR review = documentation prompts + education only.** No diagnosis, prescribing or dose advice.")
    st.subheader("Start a new conversation analysis")
    lang = st.selectbox("Conversation language", ["Kannada (kn)", "English (en)", "Auto-detect / code-mixed"])
    lang_code = {"Kannada (kn)": "kn", "English (en)": "en"}.get(lang, "auto")
    tab_audio, tab_text, tab_sample = st.tabs(["🎙️ Upload audio", "📝 Paste transcript", "📂 Load a sample"])

    with tab_audio:
        up = st.file_uploader("WAV / MP3 / M4A recording of the full conversation (one conversation per file, up to 90 min)",
                              type=["wav", "mp3", "m4a", "flac", "ogg"])
        size = st.selectbox("Speech model (faster-whisper)", ["ukta-app/whisper-kannada-ct2", "small", "medium", "large-v3"],
                            format_func={"ukta-app/whisper-kannada-ct2": "Kannada fine-tuned small (recommended, ~250 MB)",
                                         "small": "Whisper small (multilingual)", "medium": "Whisper medium (multilingual)",
                                         "large-v3": "Whisper large-v3 (multilingual)"}.get,
                            help="Measured on real Kannada speech (docs/ROUND10.md): the Kannada fine-tuned model (vasista22/whisper-kannada-small, "
                                 "int8) had WER 0.24 on FLEURS read speech; stock multilingual models often returned Latin/Urdu script or garbled text. "
                                 "Always review the transcript.")
        token = st.text_input("Optional Hugging Face token for pyannote diarization", type="password",
                              help="Leave blank to use the offline pause/turn heuristic.")
        if st.button("Transcribe", type="primary", disabled=up is None):
            suffix = Path(up.name).suffix
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as f:
                f.write(up.getbuffer())
            bar = st.progress(0.0, "Loading the speech model...")
            t0 = time.monotonic()

            def _progress(p: float):
                p = max(0.0, min(1.0, float(p)))
                el = time.monotonic() - t0
                eta = f", about {int(el / p - el)} s left" if 0.02 < p < 1.0 else ""
                bar.progress(p, f"Transcribing... {int(p * 100)}% ({int(el)} s elapsed{eta})")
            try:
                model = _load_model(size)
                bar.progress(0.0, "Transcribing... (on a laptop CPU this takes about 3x the recording length)")
                tr, res, roles = pipeline.transcribe_audio(f.name, lang_code, model_size=size, model=model,
                                                           progress=_progress, use_pyannote_token=token)
                ss.tr, ss.roles, ss.asr_info = tr, roles, res.info()
                bar.progress(1.0, f"Transcribed in {int(time.monotonic() - t0)} s")
                if analyze():
                    st.success("Transcribed and analyzed - results are below. Check **2 · Transcript** to confirm speakers and correct errors.")
            except Exception as e:  # ASRError, no internet for model download, unreadable file...
                st.error(f"Could not transcribe: {e}")
            finally:
                try:
                    os.unlink(f.name)
                except OSError:
                    pass

    with tab_text:
        raw = st.text_area("Conversation (use 'ASHA:' / 'Patient:' prefixes, or separate turns with blank lines)", height=220)
        mode = st.selectbox("If there are no speaker labels", ["auto", "alternate", "none"],
                            help="auto/alternate assume ASHA speaks first and turns alternate (flagged as an assumption).")
        if st.button("Analyze text", type="primary", disabled=not raw.strip()):
            ss.tr, ss.roles, ss.asr_info = parse_text(raw, mode), None, None
            ss.tr.language = lang_code
            if analyze():
                st.success("Analysis complete - results are shown below.")

    with tab_sample:
        files = sorted(glob.glob(str(ROOT / "data" / "samples" / "*.txt")))
        pick = st.selectbox("Synthetic demo conversations (not real patients)", files, format_func=lambda p: Path(p).name)
        if st.button("Load sample"):
            ss.tr, ss.roles, ss.asr_info = parse_text(Path(pick).read_text(encoding="utf-8")), None, None
            if analyze():
                st.success("Loaded and analyzed - results are shown below.")

    if ss.result is not None and ss.tr is not None:
        render_home_results()

    st.divider()
    with st.expander("Saved cases"):
        rows = storage.list_cases()
        if rows:
            st.dataframe(pd.DataFrame(rows, columns=["id", "created (UTC)", "status", "label"]), hide_index=True)
            pick_id = st.selectbox("Open a saved case", [r[0] for r in rows], format_func=lambda i: f"#{i}")
            if st.button("Open saved case"):
                payload = storage.load_case(pick_id)
                if payload is None:
                    st.error("Case not found.")
                else:
                    ss.tr, ss.roles, ss.asr_info = Transcript.from_dict(payload["transcript"]), None, None
                    analyze()
                    rep_saved, lang_saved = payload.get("report") or {}, payload.get("lang", "en")
                    for sec in rep_saved.get("sections", []):       # restore the reviewer's cell edits and approval
                        ss.edited[f"{lang_saved}:{sec['key']}"] = sec["rows"]
                    if payload.get("approval"):
                        ss.approved, ss.approval = True, payload["approval"]
                    st.success(f"Opened case #{pick_id}.")
                    st.rerun()
            st.markdown("**Delete a saved case** (permanent - it cannot be recovered)")
            del_id = st.selectbox("Case to delete", [r[0] for r in rows], format_func=lambda i: f"#{i}", key="del_case_id")
            sure = st.checkbox(f"Yes, permanently delete case #{del_id} from this computer", key="del_case_confirm")
            if st.button("🗑️ Delete case", disabled=not sure):
                if storage.delete_case(del_id):
                    st.success(f"Deleted case #{del_id}.")
                    st.rerun()
                else:
                    st.error("Case not found.")
        else:
            st.caption("No saved cases yet.")

# ---------------------------------------------------------------- guards
elif ss.tr is None:
    st.info("Start on **1 · Home**: upload audio, paste a transcript or load a sample.")

# ---------------------------------------------------------------- 2 Transcript
elif page == PAGES[1]:
    tr: Transcript = ss.tr
    st.header("Transcript")
    for n in tr.notes:
        st.warning(n)
    if ss.asr_info:
        st.caption(f"ASR: {ss.asr_info['backend']}:{ss.asr_info['model']} · {ss.asr_info['duration_s']} s")
        quality_banner(ss.asr_info)
    render_role_picker("tp")
    left, right = st.columns(2)
    left.subheader("Original (as transcribed / pasted)")
    right.subheader("Cleaned (fillers & repeats removed)")
    for t in tr.turns:
        ts = f" [{t.start:.0f}s]" if t.start is not None else ""
        low = " ⚠️ low confidence" if t.confidence is not None and t.confidence < 0.37 else ""
        left.markdown(f"**{t.speaker}**{ts}{low}: {t.text}")
        right.markdown(f"**{t.speaker}**: {clean_text(t.text)[0]}")
    st.divider()
    st.subheader("Correct the transcript")
    st.caption("Edit text or the speaker, then re-run extraction. The extraction always reads your corrected text; "
               "the original ASR output is kept in the JSON export.")
    df = pd.DataFrame([{"speaker": t.speaker, "text": t.text} for t in tr.turns])
    edited = st.data_editor(df, num_rows="dynamic", width="stretch", hide_index=True,
                            column_config={"speaker": st.column_config.SelectboxColumn(options=[ASHA, PATIENT, UNKNOWN], required=True)})
    if st.button("Save corrections and re-run extraction", type="primary"):
        old = {i: t for i, t in enumerate(tr.turns)}
        new_turns = []
        for i, row in edited.reset_index(drop=True).iterrows():
            if not str(row["text"]).strip():
                continue
            base = old.get(i)
            new_turns.append(Turn(idx=len(new_turns), speaker=row["speaker"], text=str(row["text"]).strip(),
                                  start=base.start if base else None, end=base.end if base else None,
                                  confidence=base.confidence if base else None, speaker_source="edited",
                                  display_label=base.display_label if base else ""))
        tr.snapshot_original()          # the as-transcribed text is kept (and exported) alongside the corrected one
        tr.turns = new_turns
        analyze()
        st.success("Re-ran extraction on the corrected transcript.")

elif page == PAGES[2]:
    render_extraction()

# ---------------------------------------------------------------- 4 Report
elif page == PAGES[3]:
    st.header("Structured medical report")
    status_banner()
    lang = st.radio("Report language", ["en", "kn"], horizontal=True, format_func={"en": "English", "kn": "ಕನ್ನಡ (draft translation)"}.get)
    rep = get_report(lang)
    if lang == "kn":
        st.info("Kannada labels are a draft translation and quoted text stays as spoken. Have a Kannada speaker review before relying on it.")
    st.caption("Edit any cell below; edits are kept while you move between pages and are used in every export. "
               "Editing an approved record withdraws the approval. The original transcript is never changed here.")
    for s in rep["sections"]:
        st.subheader(s["title"])
        df = pd.DataFrame(s["rows"], columns=s["columns"]) if s["rows"] else pd.DataFrame(columns=s["columns"])
        # the widget key depends on the content, so a fresh editor is created after every stored edit (no stale deltas)
        out = st.data_editor(df, key=f"ed_{lang}_{s['key']}_{abs(hash(str(s['rows']))) % 10**9}", num_rows="dynamic", width="stretch", hide_index=True)
        if s.get("note"):
            st.caption(s["note"])
        new_rows = out.fillna("").astype(str).values.tolist()
        if new_rows != [[str(c) for c in r] for r in s["rows"]]:
            ss.edited[f"{lang}:{s['key']}"] = new_rows
            if ss.approved:
                ss.approved, ss.approval = False, None
            st.rerun()
    if ss.edited and st.button("↩️ Discard all report edits"):
        ss.edited = {}
        st.rerun()
    st.divider()
    st.subheader("Human review and approval")
    n_ver = len(ss.result["extraction"]["verification"])
    n_amr = len([p for p in ss.result["amr"]["prompts"] if p["category"] != "info"])
    st.write(f"**{n_ver}** item(s) need verification and **{n_amr}** AMR documentation prompt(s) are open.")
    reviewer = st.text_input("Reviewer name (required to approve)", key="reviewer")
    confirm = st.checkbox("I compared the report with the transcript and checked every 'Needs verification' item and AMR prompt.", key="confirm_review")
    cA, cB, cC = st.columns([1, 1, 3])
    if cA.button("✅ Approve record", type="primary", disabled=not (reviewer.strip() and confirm and not ss.approved)):
        ss.approved = True
        ss.approval = {"reviewer": reviewer.strip(), "approved_at": datetime.now().strftime("%Y-%m-%d %H:%M")}
        st.rerun()
    if cB.button("Withdraw approval", disabled=not ss.approved):
        ss.approved, ss.approval = False, None
        st.rerun()
    cC.write("**Status:** " + (f"✅ Approved by {ss.approval['reviewer']} ({ss.approval['approved_at']})" if ss.approved else "📝 Draft - not yet reviewed"))
    d1, d2, d3, d4, d5 = st.columns(5)
    tag = file_tag()
    try:
        d1.download_button("⬇️ PDF", report.to_pdf(rep), file_name=f"report_{lang}_{tag}.pdf", mime="application/pdf")
    except Exception as e:
        d1.error(f"PDF failed: {e}")
    d2.download_button("⬇️ JSON", report.to_json(ss.result["extraction"], ss.result["amr"], rep, ss.tr.to_dict()),
                       file_name=f"record_{tag}.json", mime="application/json")
    d3.download_button("⬇️ CSV", report.to_csv(rep), file_name=f"report_{lang}_{tag}.csv", mime="text/csv")
    d4.download_button("⬇️ Markdown", report.to_markdown(rep), file_name=f"report_{lang}_{tag}.md", mime="text/markdown")
    if d5.button("💾 Save locally"):
        try:
            cid = storage.save_case({"transcript": ss.tr.to_dict(), "report": rep, "lang": lang, "approval": rep.get("approval")},
                                    "approved" if ss.approved else "draft")
            st.success(f"Saved as case #{cid} ({'approved' if ss.approved else 'draft'})")
        except Exception as e:
            st.error(f"Could not save the case locally: {e}")

elif page == PAGES[4]:
    render_amr()

# ---------------------------------------------------------------- 6 Learning
else:
    st.header("ASHA learning module")
    st.caption("General awareness on AMR, antibiotic documentation and referral. No dosing or drug-choice content.")
    with st.form("quiz"):
        answers = {}
        for i, q in enumerate(quiz.QUESTIONS, 1):
            ch = st.radio(f"**Q{i}. {q['q']}**  _({q['topic']})_", q["options"], index=None, key=f"quiz_{q['id']}")
            answers[q["id"]] = q["options"].index(ch) if ch is not None else None
        submitted = st.form_submit_button("Submit answers", type="primary")
    if submitted:
        g = quiz.grade(answers)
        st.metric("Score", f"{g['correct']} / {g['total']}  ({g['percent']}%)")
        st.success(f"🏅 Badge: **{g['badge']}**")
        for i, q in enumerate(quiz.QUESTIONS, 1):
            ok = answers[q["id"]] == q["answer"]
            st.markdown(f"{'✅' if ok else '❌'} **Q{i}.** Correct answer: *{q['options'][q['answer']]}*  \n{q['why']}")
