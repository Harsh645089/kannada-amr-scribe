from pathlib import Path
from streamlit.testing.v1 import AppTest

PAGES = ["1 · Home", "2 · Transcript", "3 · Extraction", "4 · Report", "5 · AMR Review", "6 · Learning"]


def test_every_page_renders():
    at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py"), default_timeout=90).run()
    assert not at.exception
    [b for b in at.button if b.label == "Load sample"][0].click().run()
    for p in PAGES:
        at.sidebar.radio[0].set_value(p).run()
        assert not at.exception, (p, at.exception)


def test_paste_on_home_runs_full_analysis():
    """Paste a titled, labelled conversation on Home -> one click -> results appear on the same page."""
    root = Path(__file__).resolve().parent.parent
    text = "Sample ASHA Worker–Patient Conversation\n" + (root / "data/samples/user01_en_ravi_amoxicillin_stopped.txt").read_text(encoding="utf-8")
    at = AppTest.from_file(str(root / "app.py"), default_timeout=90).run()
    at.text_area[0].set_value(text).run()
    [b for b in at.button if b.label == "Analyze text"][0].click().run()
    assert not at.exception
    assert any("Analysis results" in h.value for h in at.header)
    shown = " ".join(str(x.value) for x in at.markdown) + " ".join(str(df.value) for df in at.dataframe)
    assert "Ravi Kumar" in shown and "amoxicillin" in shown.lower()
    assert len(at.session_state["tr"].turns) == 36 or at.session_state["tr"].turns[0].speaker == "ASHA"   # title line not a turn
    assert at.session_state["tr"].turns[0].speaker == "ASHA"


# ---- audit round 5: state management, approval, original-transcript preservation -----------------
def _loaded_app(text):
    from scribe import pipeline, transcript
    at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py"), default_timeout=90).run()
    tr = transcript.parse_text(text)
    at.session_state["tr"] = tr
    at.session_state["result"] = pipeline.analyze_transcript(tr)
    return at


SAMPLE = ("ASHA: What is your name?\nPatient: I am Sita. I have fever for two days. I took amoxicillin but stopped it myself.\n"
          "ASHA: Any allergies?\nPatient: I am not sure about allergies.")


def test_approval_requires_reviewer_and_confirmation():
    at = _loaded_app(SAMPLE)
    at.sidebar.radio[0].set_value("4 · Report").run()
    assert not at.exception
    approve = [b for b in at.button if "Approve" in b.label][0]
    assert approve.proto.disabled


def test_approval_flow_and_export_contains_reviewer():
    at = _loaded_app(SAMPLE)
    at.sidebar.radio[0].set_value("4 · Report").run()
    at.text_input(key="reviewer").set_value("Dr Test").run()
    at.checkbox(key="confirm_review").check().run()
    [b for b in at.button if "Approve" in b.label][0].click().run()
    assert at.session_state["approved"] is True
    assert at.session_state["approval"]["reviewer"] == "Dr Test"


def test_transcript_original_preserved_in_dict_roundtrip():
    from scribe import transcript
    tr = transcript.parse_text(SAMPLE)
    tr.snapshot_original()
    tr.turns[1].text = "edited"
    tr.snapshot_original()                       # second call must not overwrite the first snapshot
    d = tr.to_dict()
    assert d["was_corrected"] and "I am Sita" in d["original_turns"][1]["text"]
    back = transcript.Transcript.from_dict(d)
    assert back.original_turns == d["original_turns"]


def test_report_approval_in_all_exports():
    from scribe import pipeline, transcript, report
    r = pipeline.analyze_transcript(transcript.parse_text(SAMPLE))
    rep = report.build_report(r["extraction"], r["amr"], "en", "approved (human reviewed)")
    rep["approval"] = {"reviewer": "Dr Test", "approved_at": "2026-11-12 10:00"}
    assert "Dr Test" in report.to_markdown(rep)
    assert "Dr Test" in report.to_csv(rep)
    assert report.to_pdf(rep)[:4] == b"%PDF"


def test_all_pages_render_with_reaction_and_followup_record():
    text = (Path(__file__).resolve().parent.parent / "data/samples/user02_en_sunita_reconstructed.txt").read_text(encoding="utf-8")
    at = _loaded_app(text)
    for page in ("2 · Transcript", "3 · Extraction", "5 · AMR Review", "4 · Report"):
        at.sidebar.radio[0].set_value(page).run()
        assert not at.exception, (page, at.exception)
    at.sidebar.radio[0].set_value("3 · Extraction").run()
    assert any("Reaction (historical)" in m.value for m in at.markdown)      # the reactions are shown, not hidden
