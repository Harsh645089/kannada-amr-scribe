"""Behavioural tests for the hard requirements: no invention, preserved negation, safe AMR wording."""
import glob
import json
from pathlib import Path

import pytest

from scribe import quiz, report, safety, storage
from scribe.pipeline import analyze_text, apply_roles, make_reports, transcribe_audio
from scribe.segment import Segment, segments_to_transcript
from scribe.transcript import clean_text

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = sorted(glob.glob(str(ROOT / "data/samples/*.txt")))


def run(text):
    return analyze_text(text)


def test_missing_allergy_is_not_no_allergy():
    r = run("ASHA: What is the problem?\nPatient: I have fever for two days.")
    assert r["extraction"]["allergies"]["status"] == "not_mentioned"
    assert r["extraction"]["allergies"]["value"] == "Not mentioned"


def test_explicit_denial_and_uncertain_allergy():
    r = run("ASHA: Any allergy?\nPatient: No allergy.")
    assert r["extraction"]["allergies"]["status"] == "denied"
    r = run("ASHA: Any allergy to medicines?\nPatient: I am not sure. Maybe a rash once.")
    assert r["extraction"]["allergies"]["status"] == "needs_verification"


def test_negated_symptom_not_reported_present():
    r = run("ASHA: Any fever?\nPatient: No fever, but I have cough.")
    st = {s["name"]: s["status"] for s in r["extraction"]["symptoms"]}
    assert st["cough"] == "present" and st["fever"] != "present"


def test_spec_example_unnamed_antibiotic():
    r = run("Patient: I had a fever last week. I went to a local clinic, and the doctor gave me antibiotics. "
            "I took them for two days and then stopped.")
    abx = [m for m in r["extraction"]["medications"] if m["is_antibiotic"]]
    assert r["amr"]["antibiotics_mentioned"] and abx[0]["name"] == "Not mentioned"
    assert abx[0]["duration"]["value"] == "2 days"
    assert any(p["category"] == "missing" for p in r["amr"]["prompts"])


def test_antibiotic_allergy_is_not_a_medicine():
    r = run("ASHA: Any allergy?\nPatient: I am allergic to penicillin.")
    assert not [m for m in r["extraction"]["medications"] if m["is_antibiotic"]]


def test_age_of_condition_duration_not_taken_as_age():
    r = run("Patient: I have diabetes for 10 years.")
    assert r["extraction"]["patient"]["age"]["status"] == "not_mentioned"


def test_name_not_taken_from_question():
    r = run("ಆಶಾ: ನಿಮ್ಮ ಹೆಸರು ಏನು?\nರೋಗಿ: ನನ್ನ ಹೆಸರು ಶಾರದಾ.")
    assert r["extraction"]["patient"]["name"]["value"] == "ಶಾರದಾ"


def test_family_history_not_attributed_to_patient():
    r = run("ASHA: Any illness?\nPatient: My father has diabetes.")
    assert not any(h["name"] == "diabetes" and h["status"] == "present" for h in r["extraction"]["history"])


def test_clean_text_keeps_negations_and_numbers():
    out, _ = clean_text("um no no fever fever for 2 2 days")
    assert out.split().count("no") == 2 and "2 2" in out


@pytest.mark.parametrize("path", SAMPLES)
def test_amr_wording_always_safe(path):
    r = run(Path(path).read_text(encoding="utf-8"))
    for p in r["amr"]["prompts"]:
        assert not safety.violations(p["text_en"]), p["text_en"]
    for e in r["amr"]["education"]:
        assert not safety.violations(e["text_en"])


@pytest.mark.parametrize("bad", ["You should stop taking the antibiotic.", "I recommend amoxicillin.",
                                 "The patient probably has a resistant infection.", "Switch to a better antibiotic."])
def test_safety_guard_catches_clinical_advice(bad):
    assert safety.violations(bad)


def test_every_extracted_value_has_evidence():
    r = run(Path(ROOT / "data/samples/dev01_kn_fever_amoxicillin.txt").read_text(encoding="utf-8"))
    for s in r["extraction"]["symptoms"]:
        assert s["evidence"]
    for m in r["extraction"]["medications"]:
        assert m["evidence"]


@pytest.mark.parametrize("lang", ["en", "kn"])
def test_exports(lang):
    r = run(Path(ROOT / "data/samples/dev01_kn_fever_amoxicillin.txt").read_text(encoding="utf-8"))
    rep = make_reports(r)[lang]
    assert report.to_pdf(rep)[:4] == b"%PDF"
    assert json.loads(report.to_json(r["extraction"], r["amr"], rep))["report"]["lang"] == lang
    assert report.to_csv(rep).startswith("section,row,column,value")
    assert len(rep["sections"]) == 11


def test_quiz_grading():
    assert quiz.grade({q["id"]: q["answer"] for q in quiz.QUESTIONS})["badge"] == "AMR Champion"
    assert quiz.grade({})["correct"] == 0


def test_storage_roundtrip(tmp_path):
    db = tmp_path / "c.db"
    cid = storage.save_case({"a": "ಕನ್ನಡ"}, "draft", path=db)
    assert storage.load_case(cid, path=db) == {"a": "ಕನ್ನಡ"}


def test_audio_pipeline_with_stub_asr(monkeypatch, tmp_path):
    """Whisper cannot run offline here, so the ASR call is stubbed; everything after it is real."""
    from scribe import asr
    segs = [Segment("ನಿಮಗೆ ಏನು ತೊಂದರೆ?", start=0, end=2, confidence=0.9),
            Segment("ಮೂರು ದಿನದಿಂದ ಜ್ವರ ಇದೆ.", start=4, end=6, confidence=0.8)]
    monkeypatch.setattr(asr, "transcribe", lambda *a, **k: asr.ASRResult(segs, "kn", 6.0, "stub", "stub"))
    tr, res, roles = transcribe_audio(str(tmp_path / "x.wav"))
    assert [t.display_label for t in tr.turns] == ["Speaker 1", "Speaker 2"] and set(roles.values()) == {"ASHA", "Patient"}
    assert all(t.speaker == "Unknown" for t in tr.turns)          # roles unconfirmed until the user maps them
    apply_roles(tr, roles)
    from scribe.pipeline import analyze_transcript
    assert analyze_transcript(tr)["extraction"]["symptoms"][0]["name"] == "fever"


def test_asr_rejects_bad_files(tmp_path):
    from scribe import asr
    bad = tmp_path / "a.xyz"; bad.write_bytes(b"x")
    with pytest.raises(asr.ASRError):
        asr.convert_to_wav(str(bad))
    empty = tmp_path / "a.wav"; empty.write_bytes(b"")
    with pytest.raises(asr.ASRError):
        asr.convert_to_wav(str(empty))


# ---- regressions found by the second held-out set (g01-g05)
def _ex(text):
    from scribe.pipeline import analyze_text
    return analyze_text(text)["extraction"]


def test_kannada_verb_final_negation_is_denied_not_taken():
    ex = _ex("ಆಶಾ: ಯಾವುದಾದರೂ ಮಾತ್ರೆ ತಗೊಂಡಿದ್ದೀರಾ?\nರೋಗಿ: ಆಂಟಿಬಯೋಟಿಕ್ ತಗೊಂಡಿಲ್ಲ.")
    abx = [m for m in ex["medications"] if m["is_antibiotic"]]
    assert all(m["status"] == "denied" for m in abx)


def test_no_prescription_is_not_a_prescription():
    ex = _ex("ASHA: Any medicines?\nPatient: I bought amoxicillin 500 mg from the medical shop. I have no prescription.")
    m = [m for m in ex["medications"] if m["name"] == "amoxicillin"][0]
    assert not m["conflicts"] and m["prescribed"].startswith("Self")


def test_doctor_prescribed_is_not_a_hospital_visit():
    ex = _ex("ASHA: Any medicine?\nPatient: Last month the doctor prescribed ciprofloxacin. I took it for two days.")
    assert not any("hospital/clinic visit" in h["name"] for h in ex["history"])


def test_english_name_location_and_kannada_number_age():
    ex = _ex("ASHA: Name?\nPatient: I am Ramesh, 52 years old. I live in Kuppam.")
    assert ex["patient"]["name"]["value"] == "Ramesh" and ex["patient"]["location"]["value"] == "Kuppam"
    ex = _ex("Patient: ನನ್ನ ಮಗಳಿಗೆ ಐದು ವರ್ಷ.")
    assert ex["patient"]["age"]["value"] == "5 years"
    ex = _ex("Patient: I am fine today.")
    assert ex["patient"]["name"]["value"] == "Not mentioned"


def test_sulfa_allergy_is_reported():
    ex = _ex("ASHA: ಅಲರ್ಜಿ ಇದೆಯಾ?\nರೋಗಿ: ಹೌದು, ಸಲ್ಫಾ ಔಷಧಿಗೆ ಅಲರ್ಜಿ ಇದೆ.")
    assert ex["allergies"]["status"] == "reported"


# ---- realistic English conversation supplied by the user (data/samples/user01_*.txt)
def test_user01_full_conversation():
    from pathlib import Path
    from scribe.pipeline import analyze_text
    r = analyze_text(Path(__file__).resolve().parents[1].joinpath("data/samples/user01_en_ravi_amoxicillin_stopped.txt").read_text(encoding="utf-8"))
    ex = r["extraction"]
    assert ex["patient"]["name"]["value"] == "Ravi Kumar" and ex["patient"]["age"]["value"] == "35 years"
    syms = {s["name"]: s for s in ex["symptoms"]}
    assert syms["fever"]["severity"]["value"] == "mild" and syms["cough"]["severity"]["value"] == "Not mentioned"   # 'mild' belongs to fever only
    assert syms["fever"]["status"] == "present" and syms["chest pain"]["status"] == "denied"
    amox = [m for m in ex["medications"] if m["name"] == "amoxicillin"][0]
    assert amox["status"] == "stopped" and amox["duration"]["value"] == "3 days" and "morning" in amox["frequency"]["value"]
    assert amox["dose"]["status"] == "unknown" and "remember the strength" in amox["dose"]["evidence"][0]["quote"] and amox["stopped_by_patient"]   # patient said they do not remember the strength -> Unknown, with that sentence as evidence
    assert ex["allergies"]["status"] == "denied"
    assert not any("?" in a["text"] for a in ex["advice"])                                   # ASHA questions are not advice
    assert any(h["name"].startswith("previous episode: cough") for h in ex["history"])
    assert not any(p["category"] == "conflict" for p in r["amr"]["prompts"])                  # "don't remember" is not "no antibiotic"


# ---- pasted text often carries markdown/numbering decoration (copied from a chat window)
def test_markdown_decorated_labels_are_parsed():
    from scribe.transcript import parse_text
    variants = ["**ASHA Worker:** Hello. Name?\n**Patient:** I am Ravi.", "**ASHA Worker**: Hello. Name?\n**Patient**: I am Ravi.",
                "1. ASHA Worker: Hello. Name?\n2. Patient: I am Ravi.", "- *ASHA*: Hello. Name?\n- *Patient*: I am Ravi.",
                "> ASHA Worker: Hello. Name?\n> Patient: I am Ravi."]
    for v in variants:
        tr = parse_text(v)
        assert [t.speaker for t in tr.turns] == ["ASHA", "Patient"], v
        assert tr.turns[1].text == "I am Ravi."


def test_markdown_pasted_full_conversation_matches_plain():
    from pathlib import Path
    from scribe.pipeline import analyze_text
    plain = (Path(__file__).resolve().parents[1] / "data/samples/user01_en_ravi_amoxicillin_stopped.txt").read_text(encoding="utf-8")
    md = "\n\n".join(l.replace("ASHA Worker:", "**ASHA Worker:**", 1).replace("Patient:", "**Patient:**", 1) for l in plain.splitlines() if l.strip())
    a, b = analyze_text(plain)["extraction"], analyze_text(md)["extraction"]
    assert b["patient"]["name"]["value"] == "Ravi Kumar"
    assert [(m["name"], m["status"]) for m in a["medications"]] == [(m["name"], m["status"]) for m in b["medications"]]
    assert [(s["name"], s["status"]) for s in a["symptoms"]] == [(s["name"], s["status"]) for s in b["symptoms"]]


def test_user01_referral_and_answer_evidence():
    from pathlib import Path
    from scribe.pipeline import analyze_text
    r = analyze_text(Path(__file__).resolve().parents[1].joinpath("data/samples/user01_en_ravi_amoxicillin_stopped.txt").read_text(encoding="utf-8"))
    ex = r["extraction"]
    assert any(a["kind"] == "referral" for a in ex["advice"])                      # "contact a qualified healthcare professional"
    assert "No, I have not noticed" in ex["allergies"]["evidence"][0]["quote"]      # evidence shows the patient's answer, not only the question
    assert all("Do you" not in h["evidence"][0]["quote"] or "→" in h["evidence"][0]["quote"] for h in ex["history"])


# ---- defects found by the full audit (details must never be attributed to the wrong medicine / person)
def _meds(text):
    from scribe.pipeline import analyze_text
    return {m["name"]: m for m in analyze_text(text)["extraction"]["medications"]}


def test_two_antibiotics_keep_their_own_durations():
    m = _meds("Patient: First I took amoxicillin for three days. Then the doctor gave azithromycin for five days.")
    assert m["amoxicillin"]["duration"]["value"] == "3 days" and m["azithromycin"]["duration"]["value"] == "5 days"


def test_dose_not_borrowed_from_other_medicine():
    m = _meds("Patient: I took amoxicillin 500 mg and paracetamol 650 mg.")
    assert m["amoxicillin"]["dose"]["value"] == "500 mg" and m["paracetamol"]["dose"]["value"] == "650 mg"


def test_prescribed_course_vs_days_taken():
    m = _meds("Patient: The doctor said take amoxicillin for seven days but I took only three days.")["amoxicillin"]
    assert m["duration"]["value"] == "3 days" and m["prescribed_duration"]["value"] == "7 days" and m["duration_values"] == ["3 days"]
    only = _meds("Patient: The doctor said take amoxicillin for seven days.")["amoxicillin"]
    assert only["duration"]["value"] == "7 days" and only["duration_basis"] == "prescribed"


def test_compound_number_words_and_gender():
    from scribe.pipeline import analyze_text
    p = analyze_text("Patient: I am thirty five years old.")["extraction"]["patient"]
    assert p["age"]["value"] == "35 years"
    p = analyze_text("Patient: I am a 40 year old woman.")["extraction"]["patient"]
    assert p["gender"]["value"] == "Female" and p["age"]["value"] == "40 years"
    p = analyze_text("ASHA: I am a woman and an ASHA worker.\nPatient: I have fever.")["extraction"]["patient"]
    assert p["gender"]["value"] == "Not mentioned"          # the ASHA's own gender is not the patient's


def test_later_negation_in_same_sentence_is_kept():
    from scribe.pipeline import analyze_text
    s = analyze_text("Patient: I had fever yesterday but now I do not have fever.")["extraction"]["symptoms"][0]
    assert s["status"] == "needs_verification"


def test_completed_course_status_and_questions_and_frequency():
    assert _meds("Patient: I finished the whole course of azithromycin last week.")["azithromycin"]["status"] == "completed"
    assert _meds("Patient: Doctor gave amoxicillin three times a day for five days.")["amoxicillin"]["frequency"]["value"] == "three times a day"
    from scribe.pipeline import analyze_text
    ex = analyze_text("Patient: Can this cause fever?")["extraction"]
    assert ex["symptoms"][0]["status"] == "uncertain"
    ex = analyze_text("Patient: I have no fever and no cough, only headache.")["extraction"]
    assert {s["name"]: s["status"] for s in ex["symptoms"]}["headache"] == "present"
    ex = analyze_text("ASHA: Any fever?\nPatient: Yes, since two days.")["extraction"]
    assert ex["symptoms"][0]["duration"]["value"] == "2 days"


def test_single_labelled_line_and_report_title_follow_status():
    from scribe.pipeline import analyze_text, make_reports
    r = analyze_text("Patient: I took amoxicillin for two days.")
    assert r["transcript"].turns[0].speaker == "Patient" and r["transcript"].turns[0].text.startswith("I took")
    assert "DRAFT" in make_reports(r)["en"]["title"]
    assert "DRAFT" not in make_reports(r, status="approved (human reviewed)")["en"]["title"].upper()
