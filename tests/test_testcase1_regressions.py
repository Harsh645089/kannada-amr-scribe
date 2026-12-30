"""Regression tests for the "Test Case 1" bugs (Kannada-English ASHA conversation with leftover antibiotic tablets).

Part A runs the user's ORIGINAL transcript (data/samples/user03_kn_testcase1.txt, unmodified) against the user's expected results.
Part B re-tests every bug on other wordings / languages so the fixes are rules, not answers for one file.
"""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from scribe import amr, pipeline, report, schema, transcript
from scribe.safety import assert_safe

ROOT = Path(__file__).resolve().parent.parent
CASE1 = (ROOT / "data/samples/user03_kn_testcase1.txt").read_text(encoding="utf-8")


def run(text):
    return pipeline.analyze_transcript(transcript.parse_text(text))


@pytest.fixture(scope="module")
def case1():
    return run(CASE1)


def sym(e, name):
    return next((s for s in e["symptoms"] if s["name"] == name), None)


def hist(e, name):
    return next((h for h in e["history"] if h["name"] == name), None)


# ============================================================ A. the original transcript vs the expected results
def test_a_patient_details(case1):
    p = case1["extraction"]["patient"]
    assert p["name"]["status"] == "not_mentioned" and p["name"]["value"] == "Not mentioned" and p["name"]["evidence"] == []   # bug 1
    assert p["age"]["status"] == "not_mentioned"
    assert "ಗೊತ್ತಿಲ್ಲ" not in str(p)


def test_a_transcript_title_lines_are_not_speech(case1):
    tr = transcript.parse_text(CASE1)
    assert not any("Test Case" in t.text or "Language:" in t.text for t in tr.turns)                  # bug 4
    assert tr.turns[0].speaker == "ASHA"
    for a in case1["extraction"]["advice"]:
        assert "Test Case" not in a["text"] and "Language" not in a["text"] and a["speaker"] == "ASHA"
    assert not any(a["kind"] == "investigation" for a in case1["extraction"]["advice"])


def test_a_fever_and_cough_are_not_conflicting(case1):                                                  # bug 2
    e = case1["extraction"]
    fever, cough = sym(e, "fever"), sym(e, "cough")
    assert fever["status"] == "present" and cough["status"] == "present"
    assert fever["duration"]["value"] == "4 days"
    assert set(fever["course"]["tags"]) == {"improving", "persistent"} and fever["course"]["pattern"] == "worse at night"
    assert cough["course"]["tags"] == ["persistent"]
    for s in (fever, cough):
        assert not any("conflict" in f for f in s["flags"])
        assert s["verification"] == "verified"


def test_a_other_symptoms(case1):
    e = case1["extraction"]
    for name in ("sputum / phlegm", "sore throat", "fatigue / tiredness", "headache"):
        assert sym(e, name)["status"] == "present", name
    for name in ("breathlessness", "vomiting", "diarrhoea", "stomach pain"):
        assert sym(e, name)["status"] == "denied", name


def test_a_fever_severity_is_not_taken_from_the_course_phrase(case1):
    assert sym(case1["extraction"], "fever")["severity"]["status"] == "not_mentioned"   # "ಸ್ವಲ್ಪ ಕಡಿಮೆಯಾಯಿತು" = reduced slightly, not "mild fever"


def test_a_single_antibiotic_entry_no_duplicates(case1):                                                 # bug 3
    meds = case1["extraction"]["medications"]
    assert len(meds) == 1 and meds[0]["is_antibiotic"] and not meds[0]["named"]
    assert meds[0]["name_confidence"] == "unknown" and meds[0]["dose"]["status"] == "unknown"      # the patient said "I do not know how many mg"


def test_a_antibiotic_details(case1):                                                                    # bug 5
    m = case1["extraction"]["medications"][0]
    assert m["frequency"]["value"] == "twice daily" and m["duration"]["value"] == "2 days" and m["duration_taken"]["value"] == "2 days"
    assert m["status"] == "stopped" and m["reason_stopped"]["category"] == "symptoms improved"
    s = m["source"]
    assert s["type"] == "leftover_self_administered" and s["leftover"] and s["self_administered"] and s["previously_prescribed"]
    assert s["prescribed_for"] == "earlier illness" and s["current_prescription"] in ("no", "not_reported")
    assert all(e["speaker"] != "ASHA" for e in s["evidence"] if "/" not in e["speaker"])


def test_a_history_and_allergy(case1):
    e = case1["extraction"]
    assert e["allergies"]["status"] == "denied" and not e["allergies"]["reported"] and not e["allergies"]["reactions"]
    for name in ("diabetes", "hypertension", "pregnancy"):
        assert hist(e, name)["status"] == "denied"


def test_a_advice_comes_from_the_asha_and_includes_the_leftover_warning(case1):
    adv = case1["extraction"]["advice"]
    kinds = {k for a in adv for k in a["kinds"]}
    assert {"caution", "referral", "bring_documents", "follow_up"} <= kinds
    assert any("ಸ್ವಂತವಾಗಿ ತೆಗೆದುಕೊಳ್ಳಬೇಡಿ" in a["text"] for a in adv if "caution" in a["kinds"])
    assert not any(a["text"].startswith("ಆದ್ದರಿಂದ") for a in adv)         # a dangling "therefore ..." is joined to the sentence it refers to
    rep = report.build_report(case1["extraction"], case1["amr"], "en")
    advice_section = next(s for s in rep["sections"] if s["key"] == "advice")
    assert any("ಸ್ವಂತವಾಗಿ" in r[0] for r in advice_section["rows"])        # the caution reaches the report (it used to be dropped)
    follow = next(s for s in rep["sections"] if s["key"] == "followup")
    assert any("Bring" in r[1] for r in follow["rows"])


def test_a_amr_prompts(case1):                                                                            # item 6
    rules = {p["rule"] for p in case1["amr"]["prompts"]}
    assert {"name_missing", "dose_missing_", "leftover_", "early_stop_", "persistent_symptoms_"} <= rules
    dose = next(p for p in case1["amr"]["prompts"] if p["rule"] == "dose_missing_")
    assert "strength" in dose["text_en"]
    for p in case1["amr"]["prompts"]:
        assert_safe(p["text_en"])
        assert p["evidence"], p["id"]                                                                     # every prompt cites a source sentence


def test_a_every_value_has_supporting_evidence(case1):                                                   # item 7
    e = case1["extraction"]
    assert e["verification_report"]["summary"]["unsupported"] == 0 and e["verification_report"]["summary"]["contradictory"] == 0
    assert case1["structured_errors"] == []
    for s in e["symptoms"]:
        assert s["evidence"] and any("Patient" in x["speaker"] for x in s["evidence"]), s["name"]


def test_a_report_shows_the_course(case1):
    rep = report.build_report(case1["extraction"], case1["amr"], "en")
    rows = next(s for s in rep["sections"] if s["key"] == "symptoms")["rows"]
    fever = next(r for r in rows if r[0] == "fever")
    assert "improving" in fever[1] and "persistent" in fever[1] and "night" in fever[1]
    kn = report.build_report(case1["extraction"], case1["amr"], "kn")
    assert "ಸುಧಾರಿಸುತ್ತಿದೆ" in str(kn["sections"][2]["rows"])


# ============================================================ B. the same bugs, other wordings (generalisation)
@pytest.mark.parametrize("text", [
    "Patient: ಅದರ ಹೆಸರು ಗೊತ್ತಿಲ್ಲ.", "Patient: I do not know its name.", "Patient: The name of the tablet is not known to me.",
    "Patient: ಹೆಸರು ನೆನಪಿಲ್ಲ.", "ASHA: ನಮಸ್ಕಾರ ಲಕ್ಷ್ಮಿ, ಹೇಗಿದ್ದೀರಾ?", "Patient: I forgot the medicine name.",
])
def test_b_unknown_name_or_greeting_is_never_a_patient_name(text):
    assert run(text)["extraction"]["patient"]["name"]["status"] == "not_mentioned"


@pytest.mark.parametrize("text,name", [("Patient: My name is Lakshmi.", "Lakshmi"), ("Patient: ನನ್ನ ಹೆಸರು ಲಕ್ಷ್ಮಿ.", "ಲಕ್ಷ್ಮಿ"), ("Patient: I am Ramesh, 52 years old.", "Ramesh")])
def test_b_real_introductions_still_work(text, name):
    f = run(text)["extraction"]["patient"]["name"]
    assert f["value"] == name and f["evidence"] and f["verification"] == "verified"


@pytest.mark.parametrize("q,a,expected_status,tags", [
    ("Has your fever completely gone?", "No, I still have fever.", "present", ["persistent"]),
    ("Has your fever completely gone?", "No.", "present", ["persistent"]),
    ("Has the fever reduced?", "No.", "present", ["persistent"]),
    ("Has your fever gone completely?", "Yes, it is gone.", "resolved", ["resolved"]),
    ("Has the fever reduced?", "Yes, a little.", "present", ["improving"]),
    ("ಈಗ ಜ್ವರ ಪೂರ್ತಿ ಹೋಗಿದೆಯಾ?", "ಇಲ್ಲ, ಇನ್ನೂ ಇದೆ.", "present", ["persistent"]),
    ("ಈಗ ಜ್ವರ ಸಂಪೂರ್ಣ ಕಡಿಮೆಯಾಗಿದೆಯಾ?", "ಇಲ್ಲ ಅಕ್ಕ.", "present", ["persistent"]),
    ("ಜ್ವರ ಕಡಿಮೆ ಆಗಿದೆಯಾ?", "ಹೌದು.", "present", ["improving"]),
])
def test_b_course_questions_are_read_with_the_answer(q, a, expected_status, tags):
    f = sym(run(f"ASHA: {q}\nPatient: {a}")["extraction"], "fever")
    assert f["status"] == expected_status and f["course"]["tags"] == tags and not any("conflict" in x for x in f["flags"])


@pytest.mark.parametrize("text,tags", [
    ("Patient: My fever reduced slightly.", ["improving"]),
    ("Patient: The cough has not reduced.", ["persistent"]),
    ("Patient: My fever has not gone.", ["persistent"]),
    ("Patient: ಕೆಮ್ಮು ಕಡಿಮೆಯಾಗಿಲ್ಲ.", ["persistent"]),
    ("Patient: I still have the cough.", ["persistent"]),
])
def test_b_statements_about_course_do_not_deny_the_symptom(text, tags):
    e = run(text)["extraction"]
    s = e["symptoms"][0]
    assert s["status"] == "present" and s["course"]["tags"] == tags


def test_b_resolved_denied_and_conflicting_stay_distinct():
    assert sym(run("ASHA: Do you have fever?\nPatient: No.")["extraction"], "fever")["status"] == "denied"
    assert sym(run("Patient: My fever is completely gone.")["extraction"], "fever")["status"] == "resolved"
    assert sym(run("Patient: I have fever. Actually I do not have fever.")["extraction"], "fever")["status"] in ("needs_verification", "uncertain")


def test_b_degree_word_in_a_course_phrase_is_not_a_severity():
    assert sym(run("Patient: I have fever. It reduced slightly.")["extraction"], "fever")["severity"]["status"] == "not_mentioned"
    assert sym(run("Patient: I have a mild fever.")["extraction"], "fever")["severity"]["status"] == "found"


def test_b_worse_at_night_is_a_pattern_not_a_worsening_course():
    s = sym(run("Patient: My fever is worse at night.")["extraction"], "fever")
    assert s["course"]["pattern"] == "worse at night" and "worsening" not in s["course"]["tags"]


GENERIC = ("ASHA: Did you take any medicine?\nPatient: Yes, I took leftover antibiotic tablets from home.\n"
           "ASHA: Are you taking any other medicines?\nPatient: No.\n"
           "ASHA: Did you have any side effects or allergic reactions after taking these medicines?\nPatient: No.")


def test_b_generic_references_to_tablets_do_not_create_extra_medicines():
    e = run(GENERIC)["extraction"]
    assert len(e["medications"]) == 1 and e["medications"][0]["is_antibiotic"]
    assert not [m for m in e["medications"] if not m["is_antibiotic"]]


def test_b_medicine_question_alone_creates_nothing():
    assert run("ASHA: Are you taking any medicines? Any tablets or antibiotics?")["extraction"]["medications"] == []


def test_b_leftover_is_not_a_current_prescription():
    s = run("Patient: I took leftover antibiotic tablets that the doctor gave me for an earlier illness. I took them myself without asking the doctor.")["extraction"]["medications"][0]["source"]
    assert s["leftover"] and s["self_administered"] and s["current_prescription"] != "yes"


def test_b_current_prescription_is_distinguished():
    t = "ASHA: Did the doctor prescribe these tablets for this illness?\nPatient: Yes, the doctor gave me antibiotic tablets for this fever. I take them twice daily."
    s = run(t)["extraction"]["medications"][0]["source"]
    assert not s["leftover"] and not s["self_administered"] and s["type"] != "leftover_self_administered"


def test_b_discontinued_vs_current():
    assert run("Patient: I took antibiotic tablets for two days and stopped.")["extraction"]["medications"][0]["status"] == "stopped"
    assert run("Patient: I am taking antibiotic tablets now, twice daily.")["extraction"]["medications"][0]["status"] in ("current", "present")


def test_b_titles_and_metadata_never_become_clinical_content():
    t = "# Conversation (Test Case 7)\n**Language:** Kannada\n**Patient:** Sita, 40 years\n\nASHA: Hello, what is the problem?\nPatient: I have fever for two days.\nASHA: Please get a blood test and see the doctor."
    r = run(t)
    e = r["extraction"]
    assert e["patient"]["name"]["status"] == "not_mentioned" and e["patient"]["age"]["status"] == "not_mentioned"
    assert [a["text"] for a in e["advice"]] == ["Please get a blood test and see the doctor."]
    assert not any("Test Case" in str(a) for a in e["advice"])


def test_b_unlabelled_transcript_with_title_keeps_speaker_alternation():
    text = "Patient Conversation (Test Case 1)\nLanguage: Kannada (with English medical terms)\n\nಏನು ತೊಂದರೆ?\n\nನಾಲ್ಕು ದಿನದಿಂದ ಜ್ವರ ಇದೆ."
    r = run(text)
    assert [t.speaker for t in transcript.parse_text(text).turns] == ["ASHA", "Patient"]
    assert sym(r["extraction"], "fever")["status"] == "present"
    assert r["extraction"]["advice"] == []


def test_b_asha_question_or_patient_remark_is_not_advice():
    e = run("ASHA: Do you have any test results?\nPatient: I should rest and drink water, I think.")["extraction"]
    assert e["advice"] == []


def test_b_evidence_must_fit_the_field():
    """A field whose cited sentence cannot support it is flagged, never shown as verified."""
    tr = transcript.parse_text("ASHA: Do you have fever?\nPatient: Not sure about the name of the tablet.")
    e = pipeline.extract(tr)
    e["patient"]["name"] = {"value": "sure", "status": "found", "evidence": [{"turn": 1, "speaker": "Patient", "quote": "Not sure about the name of the tablet."}], "flags": []}
    from scribe import verify
    verify.verify(e, tr)
    assert e["patient"]["name"]["verification"] in ("unsupported", "contradictory") and e["patient"]["name"]["status"] == "unverified"
    e = pipeline.extract(tr)
    e["advice"] = [{"kind": "advice", "kinds": ["advice"], "text": "Not sure about the name of the tablet.", "speaker": "ASHA",
                    "evidence": [{"turn": 1, "speaker": "Patient", "quote": "Not sure about the name of the tablet."}], "flags": [], "urgency": None, "condition": None, "needs_verification": False}]
    verify.verify(e, tr)
    assert e["advice"][0]["verification"] == "unsupported"                     # advice cited from a patient turn


def test_b_amr_prompts_are_documentation_only():
    import re
    bad = re.compile(r"\b(?:resistan(?:t|ce) (?:is|was|likely)|you should (?:take|stop|start)|increase the dose|switch to|prescribe)\b", re.I)
    for text in (CASE1, GENERIC, "Patient: I took the antibiotic for two days and stopped because the fever reduced."):
        for p in run(text)["amr"]["prompts"]:
            assert not bad.search(p["text_en"]) and p["rule"], p["id"]


def test_b_early_stop_not_raised_when_course_completed():
    ids = [p["rule"] for p in run("Patient: The doctor gave amoxicillin for five days. I took it for five days and finished the course.")["amr"]["prompts"]]
    assert "early_stop_" not in ids and "leftover_" not in ids


def test_b_persistent_symptom_prompt_needs_an_antibiotic():
    ids = [p["rule"] for p in run("ASHA: Has your fever gone?\nPatient: No, I still have fever.")["amr"]["prompts"]]
    assert "persistent_symptoms_" not in ids


# ============================================================ C. the three pages agree (Extraction / Report / AMR)
def test_c_extraction_report_and_amr_pages_are_consistent():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()
    tr = transcript.parse_text(CASE1)
    at.session_state["tr"] = tr
    at.session_state["result"] = pipeline.analyze_transcript(tr)
    shown = {}
    for page in ("3 · Extraction", "4 · Report", "5 · AMR Review"):
        at.sidebar.radio[0].set_value(page).run()
        assert not at.exception, (page, at.exception)
        shown[page] = (" ".join(str(x.value) for x in at.markdown) + " ".join(str(x.value) for x in at.caption) + " "
                       + " ".join(" ".join(str(v) for r in d.value.to_dict("records") for v in r.values()) for d in at.dataframe))
    ext, rep, am = shown["3 · Extraction"], shown["4 · Report"], shown["5 · AMR Review"]
    assert "improving, persistent" in ext                                                                   # course visible on Extraction
    assert "improving" in rep and "persistent" in rep                                                       # ... and on the Report
    assert "twice daily" in ext and "twice daily" in rep and "2 days" in ext and "2 days" in rep
    assert "**Name:** Not mentioned" in ext and "**Age:** Not mentioned" in ext                              # the header's name/age are not used as spoken facts
    assert "Ignored the metadata header" in ext and "Ignored the metadata header" in rep                    # ... and the header is openly listed as ignored
    assert "leftover" in am.lower() and "leftover" in rep.lower()                                           # AMR page and report agree on leftover use
    r = at.session_state["result"]
    assert len(r["extraction"]["medications"]) == 1


def test_c_structured_json_agrees_with_the_extraction(case1):
    d = case1["structured"]
    assert schema.validate(d) == []
    assert d["medications"][0]["source_detail"]["type"] == "leftover_self_administered"
    assert d["medications"][0]["frequency"]["value"] == "twice daily" and d["medications"][0]["status"] == "discontinued"
    fever = next(s for s in d["symptoms"] if s["name"] == "fever")
    assert fever["status"] == "present" and fever["course"]["tags"] == ["improving", "persistent"]
    assert d["patient"]["name"]["status"] == "not_mentioned" and d["allergies"]["status"] == "absent"
    assert {p["rule"] for p in d["amr_review"]["prompts"]} >= {"leftover_", "early_stop_", "persistent_symptoms_"}


# ============================================================ D. "patient does not know" is Unknown, not "Not mentioned"
def test_d_unknown_name_and_strength_are_unknown_with_evidence(case1):
    m = case1["extraction"]["medications"][0]
    assert m["dose"]["status"] == "unknown" and m["dose"]["value"].startswith("Unknown") and "mg" in m["dose"]["evidence"][0]["quote"]
    assert not m["named"] and m["name_unknown_evidence"] and "ಹೆಸರು" in m["name_unknown_evidence"][0]["quote"]
    d = case1["structured"]["medications"][0]
    assert d["name"] is None and d["name_status"] == "unknown_to_patient" and d["dose"]["status"] == "unknown"
    assert case1["structured_errors"] == [] and case1["extraction"]["verification_report"]["summary"]["unsupported"] == 0


def test_d_report_and_amr_show_unknown(case1):
    rep = report.build_report(case1["extraction"], case1["amr"], "en")
    sec = next(s for s in rep["sections"] if s["key"] == "antibiotics")
    assert "Unknown (patient does not know the name)" in sec["rows"][0][0] and "Unknown (patient does not know)" in sec["rows"][0][2]
    p = next(p for p in case1["amr"]["prompts"] if p["rule"] == "dose_missing_")
    assert "do not know" in p["text_en"] and "strength" in p["text_en"]


def test_d_not_asked_stays_not_mentioned():
    m = run("Patient: I took some antibiotic tablets from home for two days.")["extraction"]["medications"][0]
    assert m["dose"]["status"] == "not_mentioned" and not m.get("name_unknown_evidence")


def test_d_unknown_cue_about_another_topic_is_not_an_unknown_strength():
    m = run("Patient: I took some antibiotic tablets from home.\nASHA: How is your health?\nPatient: I do not know, I feel weak.")["extraction"]["medications"][0]
    assert m["dose"]["status"] == "not_mentioned"
