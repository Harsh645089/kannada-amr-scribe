"""Regression tests for the Sunita Devi audit (round 6).

The transcript below is a RECONSTRUCTION from the facts reported in review (the original sample file was not
available), so every test checks general rules (onset offsets, reactions vs. courses, name uncertainty,
frequency vs. duration ...), and a second, differently worded transcript is used to prove nothing is hard-coded.
"""
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from scribe import pipeline, report, transcript

ROOT = Path(__file__).resolve().parent.parent
SUNITA = (ROOT / "data/samples/user02_en_sunita_reconstructed.txt").read_text(encoding="utf-8")

# same situation, other person / words / medicines: nothing here may rely on names from the Sunita file
OTHER = """ASHA: Namaste, what is your name?
Patient: I am Lakshmi Bai, 61 years old.
ASHA: What is troubling you?
Patient: My sore throat began ten days ago. The fever started three days after that.
ASHA: Any other illness?
Patient: I have had high blood pressure for four years.
ASHA: What medicine did you take?
Patient: The clinic gave me some capsules. I don't remember the name exactly, it was similar to cefixime.
ASHA: How did you take it?
Patient: Twice a day. I took it for three days, forgot one day, and then started again.
ASHA: Did you ever have a problem with a medicine?
Patient: Many years ago I got itching after taking ampicillin.
ASHA: Anything now?
Patient: Yes, I have a rash since the capsules, but I do not know which one caused it.
ASHA: Please show the doctor at the health centre soon. Bring the medicine strips. Call 108 if you cannot breathe.
"""


def run(text):
    return pipeline.analyze_transcript(transcript.parse_text(text))


@pytest.fixture(scope="module")
def sun():
    return run(SUNITA)


@pytest.fixture(scope="module")
def oth():
    return run(OTHER)


def sym(r, name):
    return next(s for s in r["extraction"]["symptoms"] if s["name"] == name)


def med(r, name):
    return next((m for m in r["extraction"]["medications"] if m["name"] == name), None)


def prompt_ids(r):
    return [p["id"] for p in r["amr"]["prompts"]]


# 1 ---------------------------------------------------------------- symptom duration from onset offset
def test_cough_seven_days_fever_about_five(sun):
    assert sym(sun, "cough")["duration"]["value"] == "7 days"
    fever = sym(sun, "fever")["duration"]
    assert fever["value"] == "about 5 days" and fever["value"] != "2 days"
    assert fever["status"] == "needs_verification" and "derived" in fever["flags"][0]
    quotes = " ".join(e["quote"] for e in fever["evidence"])
    assert "two days later" in quotes and "seven days ago" in quotes   # both sentences used for the derivation are shown


def test_onset_offset_generalises(oth):
    assert sym(oth, "sore throat")["duration"]["value"] == "10 days"
    assert sym(oth, "fever")["duration"]["value"] == "about 7 days"


@pytest.mark.parametrize("text,sym_name,expected", [
    ("Patient: My fever started three days ago. The cough came one day after that.", "cough", "about 2 days"),
    ("Patient: I have had a headache for two weeks. The vomiting began a week later.", "vomiting", "about 7 days"),
])
def test_onset_offset_variants(text, sym_name, expected):
    assert sym(run(text), sym_name)["duration"]["value"] == expected


def test_offset_without_reference_is_not_a_duration():
    r = run("Patient: The fever developed two days later.")
    d = sym(r, "fever")["duration"]
    assert d["value"] != "2 days" and d["status"] == "needs_verification"


# 2 ---------------------------------------------------------------- history duration
def test_diabetes_three_years(sun):
    d = next(h for h in sun["extraction"]["history"] if h["name"] == "diabetes")
    assert d["duration"]["value"] == "3 years" and "three years ago" in d["duration"]["evidence"][0]["quote"]


def test_history_durations_are_per_condition():
    r = run("Patient: I have diabetes since five years and hypertension for ten years.")
    got = {h["name"]: h["duration"]["value"] for h in r["extraction"]["history"]}
    assert got == {"diabetes": "5 years", "hypertension": "10 years"}


def test_history_duration_not_borrowed_from_medicine():
    r = run("Patient: I have diabetes. I took amoxicillin for five days.")
    assert next(h for h in r["extraction"]["history"] if h["name"] == "diabetes")["duration"]["status"] == "not_mentioned"


# 3 ---------------------------------------------------------------- penicillin is a past reaction
def test_penicillin_not_a_current_antibiotic(sun):
    assert med(sun, "penicillin") is None
    assert all(not m["name"] == "penicillin" for m in sun["extraction"]["medications"])
    assert not [i for i in prompt_ids(sun) if "penicillin" in i]
    assert "penicillin" not in " ".join(p["text_en"] for p in sun["amr"]["prompts"] if p["category"] != "info")


def test_historical_reaction_drug_not_a_course_other_transcript(oth):
    assert med(oth, "ampicillin") is None and med(oth, "cefixime") is not None


def test_historical_reaction_with_current_drug_keeps_only_current_course():
    r = run("ASHA: Any allergies?\nPatient: I had a rash after taking amoxicillin last year.\nASHA: Medicine now?\nPatient: I am taking azithromycin 500 mg once a day.")
    assert med(r, "amoxicillin") is None and med(r, "azithromycin")["status"] == "current"


# 4 ---------------------------------------------------------------- uncertain medicine name
def test_one_azithromycin_entry_marked_unconfirmed(sun):
    abx = [m for m in sun["extraction"]["medications"] if m["is_antibiotic"]]
    assert [m["name"] for m in abx] == ["azithromycin"]
    assert abx[0]["name_unconfirmed"] is True
    assert not [m for m in sun["extraction"]["medications"] if m["name"] == "Not mentioned"]    # no second, nameless entry
    assert "name_unconfirmed_azithromycin" in prompt_ids(sun)
    assert "generic_plus_named" not in prompt_ids(sun)
    rep = report.build_report(sun["extraction"], sun["amr"], "en")
    row = next(s for s in rep["sections"] if s["key"] == "antibiotics")["rows"][0]
    assert "possible name - unconfirmed" in row[0]


def test_uncertain_name_generalises(oth):
    cef = med(oth, "cefixime")
    assert cef["name_unconfirmed"] and cef["prescribed"].startswith("Prescribed")
    assert len([m for m in oth["extraction"]["medications"] if m["is_antibiotic"]]) == 1


def test_uncertain_intake_is_still_uncertain():
    r = run("Patient: I am not sure whether I took amoxicillin.")
    assert med(r, "amoxicillin")["status"] == "uncertain" and not med(r, "amoxicillin")["name_unconfirmed"]


# 5 ---------------------------------------------------------------- frequency vs duration
def test_once_daily_is_frequency_not_duration(sun):
    az = med(sun, "azithromycin")
    assert az["frequency"]["value"] == "once daily"
    assert az["duration"]["value"] == "2 days" and az["duration_values"] == ["2 days"]
    assert "dur_conflict_azithromycin" not in prompt_ids(sun)
    assert not [p for p in sun["amr"]["prompts"] if p["category"] == "conflict"]
    assert az["duration"]["status"] == "needs_verification"          # a missed day makes the total uncertain
    assert any("missed" in a["note"] for a in az["adherence"])


def test_missed_day_not_a_duration_other_wording(oth):
    c = med(oth, "cefixime")
    assert c["frequency"]["value"] == "twice a day" and c["duration_values"] == ["3 days"]


def test_skipped_one_day_is_not_second_duration():
    r = run("Patient: I took amoxicillin 500 mg twice a day for five days, but skipped one day.")
    assert med(r, "amoxicillin")["duration_values"] == ["5 days"]


def test_true_duration_conflict_is_still_flagged():
    r = run("Patient: I took amoxicillin for three days. Later I said I took amoxicillin for five days.")
    assert med(r, "amoxicillin")["duration_values"] == ["3 days", "5 days"] and "dur_conflict_amoxicillin" in prompt_ids(r)


# 6 ---------------------------------------------------------------- rash: current vs historical
def test_current_rash_separate_and_cause_not_assumed(sun):
    rash = sym(sun, "rash")
    quotes = " ".join(e["quote"] for e in rash["evidence"])
    assert "penicillin" not in quotes and "few years ago" not in quotes
    assert rash["medicine_association"]["medicine"] == "not identified"
    assert any("cause not established" in f for f in rash["flags"])
    assert "azithromycin" not in " ".join(rash["flags"])               # no medicine is blamed


def test_current_reaction_named_drug_keeps_course_and_flags():
    r = run("Patient: I took amoxicillin yesterday and I developed a rash after taking amoxicillin.")
    assert med(r, "amoxicillin") is not None
    assert r["extraction"]["allergies"]["reactions"][0]["kind"] == "current"
    assert sym(r, "rash")["medicine_association"]["medicine"] == "amoxicillin"


# 7 ---------------------------------------------------------------- allergy / reactions
def test_reactions_recorded_separately_and_not_confirmed(sun):
    a = sun["extraction"]["allergies"]
    assert a["status"] == "reaction_reported" and a["reported"] == []       # not turned into a confirmed allergy
    kinds = {(x["kind"], x["medicine"]) for x in a["reactions"]}
    assert kinds == {("historical", "penicillin"), ("current", "not identified")}
    assert all(x["status"] == "needs_verification" for x in a["reactions"])
    fields = [v["field"] for v in sun["extraction"]["verification"]]
    assert sum(f.startswith("Reaction") for f in fields) == 2
    rows = next(s for s in report.build_report(sun["extraction"], sun["amr"])["sections"] if s["key"] == "allergies")["rows"]
    assert any("historical" in r[0] and "penicillin" in r[1] for r in rows) and any("current" in r[0] for r in rows)


def test_explicit_allergy_denial_with_reaction_needs_verification():
    r = run("ASHA: Any allergies?\nPatient: No allergies.\nPatient: I got a rash after taking penicillin years ago.")
    assert r["extraction"]["allergies"]["status"] == "needs_verification"


# 8 ---------------------------------------------------------------- follow-up
def test_followup_details_extracted(sun):
    kinds = {a["kind"]: a for a in sun["extraction"]["advice"]}
    assert set(kinds) == {"referral", "bring_documents", "emergency"}
    assert kinds["referral"]["urgency"] == "prompt" and "breathing difficulty" in kinds["emergency"]["condition"]
    rows = next(s for s in report.build_report(sun["extraction"], sun["amr"])["sections"] if s["key"] == "followup")["rows"]
    assert len(rows) == 3 and all(r[0] != "Not mentioned" for r in rows)


def test_followup_generalises(oth):
    kinds = {a["kind"]: a for a in oth["extraction"]["advice"]}
    assert {"emergency", "bring_documents", "referral"} <= set(kinds)
    assert kinds["referral"]["urgency"] == "prompt" and "cannot breathe" in kinds["emergency"]["condition"]


def test_current_rash_other_wording_and_no_phantom_medicine(oth):
    assert sym(oth, "rash")["medicine_association"]["medicine"] == "not identified"
    assert ("current", "not identified") in {(x["kind"], x["medicine"]) for x in oth["extraction"]["allergies"]["reactions"]}
    assert not [m for m in oth["extraction"]["medications"] if m["name"] == "Not mentioned"]


def test_patient_question_is_not_advice():
    r = run("Patient: Should I bring the prescription?")
    assert r["extraction"]["advice"] == []


# 9 ---------------------------------------------------------------- AMR focus
def test_amr_prompts_only_documentation_completeness(sun):
    cats = {p["category"] for p in sun["amr"]["prompts"]}
    assert "conflict" not in cats
    ids = prompt_ids(sun)
    assert "name_unconfirmed_azithromycin" in ids and "dose_missing_azithromycin" in ids and "current_reaction_medicine_unidentified" in ids
    assert not [i for i in ids if "penicillin" in i]


# 10 --------------------------------------------------------------- evidence
def _all_evidence(ex):
    for s in ex["symptoms"]:
        yield ("sym:" + s["name"], s["evidence"]); yield ("dur:" + s["name"], s["duration"]["evidence"])
    for h in ex["history"]:
        yield ("hist:" + h["name"], h["evidence"]); yield ("histdur:" + h["name"], h["duration"]["evidence"])
    for m in ex["medications"]:
        yield ("med:" + m["name"], m["evidence"])
        for k in ("dose", "frequency", "duration"):
            yield (f"{k}:{m['name']}", m[k]["evidence"])
    for x in ex["allergies"]["reactions"]:
        yield ("reaction", [x["evidence"]])
    for a in ex["advice"]:
        yield ("advice", a["evidence"])


@pytest.mark.parametrize("text", [SUNITA, OTHER])
def test_every_quote_is_verbatim_from_transcript(text):
    r = run(text)
    flat = " ".join(text.split())
    for label, evs in _all_evidence(r["extraction"]):
        for e in evs:
            for part in e["quote"].split("→"):
                assert " ".join(part.split()) in flat, (label, e)


def test_evidence_supports_the_value(sun):
    ex = sun["extraction"]
    ev = lambda ev: " ".join(e["quote"].lower() for e in ev)
    assert "seven days ago" in ev(sym(sun, "cough")["duration"]["evidence"])
    assert "three years ago" in ev(next(h for h in ex["history"] if h["name"] == "diabetes")["duration"]["evidence"])
    az = med(sun, "azithromycin")
    assert "once daily" in ev(az["frequency"]["evidence"]) and "two days" in ev(az["duration"]["evidence"])
    assert "azithromycin" in ev(az["name_evidence"]) and "doctor gave" in ev(az["prescribed_evidence"])
    rash = sym(sun, "rash")
    assert all("rash" in e["quote"].lower() or "itching" in e["quote"].lower() for e in rash["evidence"])
    assert all(e["speaker"] for _l, evs in _all_evidence(ex) for e in evs)       # speaker preserved


def test_evidence_not_duplicated_inside_question_answer(sun):
    quotes = [e["quote"] for e in sym(sun, "rash")["evidence"]]
    assert len(quotes) == len(set(quotes)) == 2


# generic negation / missing-information behaviour -------------------------------------------------
def test_negated_reaction_is_not_recorded():
    r = run("Patient: I do not have fever. I did not get any rash after the tablets. I have cough since two days.")
    assert r["extraction"]["allergies"]["reactions"] == [] and sym(r, "rash")["status"] == "denied"
    assert sym(r, "fever")["status"] == "denied" and sym(r, "cough")["duration"]["value"] == "2 days"


def test_missing_antibiotic_details_stay_not_mentioned_and_prompt():
    r = run("Patient: I took amoxicillin.")
    m = med(r, "amoxicillin")
    assert all(m[k]["value"] == "Not mentioned" for k in ("dose", "frequency", "duration"))
    assert {"dose_missing_amoxicillin", "frequency_missing_amoxicillin", "duration_missing_amoxicillin"} <= set(prompt_ids(r))


def test_unknown_allergy_not_turned_into_none():
    r = run("ASHA: Do you have any allergies?\nPatient: I am not sure about allergies.")
    assert r["extraction"]["allergies"]["status"] == "needs_verification"


def test_patient_stopped_medicine_still_detected():
    r = run("Patient: I took amoxicillin for three days and then I stopped it myself because of vomiting.")
    m = med(r, "amoxicillin")
    assert m["status"] == "stopped" and m["stopped_by_patient"] and "self_stopped_amoxicillin" in prompt_ids(r)


# exports -------------------------------------------------------------------------------------
def test_exports_contain_new_fields(sun):
    rep = report.build_report(sun["extraction"], sun["amr"], "en")
    md = report.to_markdown(rep)
    for needle in ("about 5 days", "3 years", "possible name - unconfirmed", "penicillin", "Bring the prescription", "emergency care"):
        assert needle in md, needle
    assert "Dr" not in report.to_csv(rep) and "about 5 days" in report.to_csv(rep)
    assert report.to_pdf(rep)[:4] == b"%PDF"
    assert report.to_pdf(report.build_report(sun["extraction"], sun["amr"], "kn"))[:4] == b"%PDF"


@pytest.mark.skipif(not shutil.which("pdftotext"), reason="pdftotext not installed")
def test_pdf_text_contains_key_values(sun):
    rep = report.build_report(sun["extraction"], sun["amr"], "en")
    p = Path(tempfile.mkdtemp()) / "r.pdf"
    p.write_bytes(report.to_pdf(rep))
    txt = " ".join(subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, text=True).stdout.split())
    for needle in ("about 5 days", "3 years", "unconfirmed", "once daily"):
        assert needle in txt, needle
