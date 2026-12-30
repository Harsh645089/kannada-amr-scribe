"""Round 9: bugs found on the Meena demo conversation (data/samples/demo_en_mixed_features.txt) + the general rules behind them.
The Meena tests read the sample file; the general tests use other wordings so the rules are not tied to that transcript."""
from pathlib import Path

import pytest

from scribe import amr, pipeline, report, schema, transcript
from scribe.safety import assert_safe

ROOT = Path(__file__).resolve().parent.parent


def run(text):
    return pipeline.analyze_transcript(transcript.parse_text(text))


@pytest.fixture(scope="module")
def meena():
    return run((ROOT / "data/samples/demo_en_mixed_features.txt").read_text(encoding="utf-8"))


def conds(e):
    return {h["name"]: h for h in e["history"]}


# ============================================================ the Meena transcript
def test_m1_name_is_meena_with_evidence(meena):
    n = meena["extraction"]["patient"]["name"]
    assert n["value"] == "Meena" and "My name is Meena" in n["evidence"][0]["quote"]
    assert meena["extraction"]["patient"]["age"]["value"] == "45 years"


def test_m2_diabetes_denied_hypertension_present_with_duration(meena):
    c = conds(meena["extraction"])
    assert c["diabetes"]["status"] == "denied" and c["hypertension"]["status"] == "present"
    assert c["hypertension"]["duration"]["value"] == "2 years" and "BP for two years" in c["hypertension"]["evidence"][0]["quote"]


def test_m3_allergy_reaction_reported_other_denied_not_confirmed(meena):
    a = meena["extraction"]["allergies"]
    assert a["status"] == "reaction_reported" and a["status"] != "needs_verification"
    assert [(r["kind"], r["medicine"]) for r in a["reactions"]] == [("historical", "penicillin")]
    assert a["other_allergies_denied"] and "No other allergy" in a["other_denied_evidence"][0]["quote"]
    assert a["confirmed_allergy"] == "not_established" and not a["reported"]
    d = meena["structured"]["allergies"]
    assert d["allergy_confirmation"] == "not_established" and d["other_allergies"]["status"] == "absent" and d["other_allergies"]["evidence"]


def test_m4_single_antibiotic_record_with_suspected_name(meena):
    meds = meena["extraction"]["medications"]
    assert len(meds) == 1 and meds[0]["name"] == "amoxicillin" and meds[0]["name_confidence"] == "suspected" and meds[0]["name_unconfirmed"]
    rep = report.build_report(meena["extraction"], meena["amr"], "en")
    sec = next(s for s in rep["sections"] if s["key"] == "antibiotics")
    assert len(sec["rows"]) == 1 and "possible name - unconfirmed" in sec["rows"][0][0]


def test_m5_amr_prompts_are_consolidated(meena):
    ids = [p["id"] for p in meena["amr"]["prompts"]]
    assert len(ids) == len(set(ids))
    assert not any("(antibiotic - name not mentioned)" in i for i in ids) and "generic_plus_named" not in ids          # no artificial unnamed record
    assert not any(i.startswith(("frequency_missing", "duration_missing", "status_unclear")) for i in ids)              # frequency/duration/status are known
    # self-medication + prescription verification is ONE prompt
    assert sum(p["topic"] == "self_medication" for p in meena["amr"]["prompts"]) == 1
    assert "verify the prescription" in next(p for p in meena["amr"]["prompts"] if p["topic"] == "self_medication")["text_en"]


def test_m6_amount_frequency_duration_strength(meena):
    m = meena["extraction"]["medications"][0]
    assert m["amount"]["value"] == "one tablet" and "One tablet twice daily" in m["amount"]["evidence"][0]["quote"]
    assert m["frequency"]["value"] == "twice daily" and m["duration"]["value"] == "3 days"
    assert m["dose"]["status"] == "not_mentioned"                    # strength (mg) really is missing
    d = meena["structured"]["medications"][0]
    assert d["amount_per_administration"]["status"] == "present" and d["strength"]["status"] == "not_mentioned"
    rep = report.build_report(meena["extraction"], meena["amr"], "en")
    cell = next(s for s in rep["sections"] if s["key"] == "antibiotics")["rows"][0][2]
    assert "one tablet" in cell and "Not mentioned" in cell          # dose cell is not simply "Not mentioned"
    p = next(p for p in meena["amr"]["prompts"] if p["rule"] == "dose_missing_")
    assert "strength" in p["text_en"] and "one tablet" in p["text_en"]


def test_m7_one_clinical_verification_prompt_for_penicillin_and_amoxicillin(meena):
    ps = [p for p in meena["amr"]["prompts"] if p["rule"] == "reaction_overlap_"]
    assert len(ps) == 1 and ps[0]["topic"] == "historical_reaction" and ps[0]["category"] != "conflict"
    t = ps[0]["text_en"]
    assert "penicillin" in t and "amoxicillin" in t and "qualified healthcare professional" in t and "does not diagnose an allergy" in t
    assert "contradiction" in t and "not treated as a contradiction" in t
    assert not any(p["category"] == "conflict" for p in meena["amr"]["prompts"])                  # nothing here is an actual contradiction


def test_m8_topics_distinguish_prompt_kinds(meena):
    topics = {p["topic"] for p in meena["amr"]["prompts"]}
    assert {"self_medication", "medication_change", "historical_reaction", "uncertain_information", "missing_information"} <= topics
    for p in meena["amr"]["prompts"]:
        assert_safe(p["text_en"]) and p["evidence"] is not None
    assert meena["structured_errors"] == [] and meena["extraction"]["verification_report"]["summary"]["unsupported"] == 0


def test_m9_every_extracted_value_has_a_source_quote(meena):
    e = meena["extraction"]
    for s in e["symptoms"]:
        assert s["evidence"]
    for h in e["history"]:
        assert h["evidence"]
    for k in ("amount", "frequency", "duration"):
        assert e["medications"][0][k]["evidence"]


# ============================================================ general rules (other wordings)
@pytest.mark.parametrize("text,name", [
    ("Patient: My name is Anita and I live in Hubli.", "Anita"),
    ("Patient: I am called Ravi, but everyone says Ravi Kumar.", "Ravi"),
    ("Patient: My name is Sunita Devi and I am 52 years old.", "Sunita Devi"),
    ("Patient: My name is Lakshmi, 32 years.", "Lakshmi"),
])
def test_g_name_boundary(text, name):
    assert run(text)["extraction"]["patient"]["name"]["value"] == name


@pytest.mark.parametrize("q_a,expected", [
    ("ASHA: Do you have diabetes or BP?\nPatient: No diabetes. I have BP for two years.", {"diabetes": "denied", "hypertension": "present"}),
    ("ASHA: Do you have diabetes, BP or thyroid?\nPatient: No diabetes and no thyroid, but BP yes.", {"diabetes": "denied", "hypertension": "present"}),
    ("ASHA: Do you have diabetes or BP?\nPatient: No.", {"diabetes": "denied", "hypertension": "denied"}),
    ("ASHA: Do you have diabetes or BP?\nPatient: Yes, both.", {"diabetes": "present", "hypertension": "present"}),
])
def test_g_multiple_conditions_negation(q_a, expected):
    c = {h["name"]: h["status"] for h in run(q_a)["extraction"]["history"]}
    assert {k: c.get(k) for k in expected} == expected


def test_g_unanswered_condition_is_not_silently_denied():
    c = {h["name"]: h["status"] for h in run("ASHA: Do you have diabetes or BP?\nPatient: No diabetes.")["extraction"]["history"]}
    assert c["diabetes"] == "denied" and c.get("hypertension") not in ("denied", "present")


@pytest.mark.parametrize("text,status,other", [
    ("Patient: Years ago I got a rash after penicillin. No other allergy.", "reaction_reported", True),
    ("Patient: I am allergic to sulfa. No other allergies.", "reported", True),
    ("Patient: I am allergic to sulfa. I have no allergies.", "needs_verification", False),          # a real contradiction stays flagged
    ("ASHA: Any allergy?\nPatient: No.", "denied", False),
    ("Patient: I took amoxicillin.", "not_mentioned", False),
])
def test_g_no_other_allergy(text, status, other):
    a = run(text)["extraction"]["allergies"]
    assert a["status"] == status and a["other_allergies_denied"] is other


def test_g_no_other_allergy_is_not_a_confirmed_allergy():
    a = run("Patient: Years ago I got a rash after penicillin. No other allergy.")["extraction"]["allergies"]
    assert a["reported"] == [] and a["confirmed_allergy"] == "not_established"


@pytest.mark.parametrize("text", [
    "Patient: I took some antibiotic tablets from the shop. I think it was amoxicillin, but I am not sure.",
    "ASHA: Which medicine?\nPatient: It was an antibiotic, maybe azithromycin, I am not sure.",
])
def test_g_generic_then_uncertain_name_is_one_course(text):
    r = run(text)
    ms = r["extraction"]["medications"]
    assert len(ms) == 1 and ms[0]["named"] and ms[0]["name_confidence"] == "suspected"
    assert not any("name not mentioned" in p["id"] for p in r["amr"]["prompts"])


def test_g_two_different_named_antibiotics_stay_two_courses():
    ms = run("Patient: Last week I took amoxicillin for three days. Today the doctor gave azithromycin for five days.")["extraction"]["medications"]
    assert {m["name"] for m in ms} == {"amoxicillin", "azithromycin"}


@pytest.mark.parametrize("text,amount,strength,freq,dur", [
    ("Patient: I took amoxicillin, one tablet twice daily for three days.", "one tablet", "Not mentioned", "twice daily", "3 days"),
    ("Patient: I took amoxicillin 500 mg, two tablets twice daily for five days.", "two tablets", "500 mg", "twice daily", "5 days"),
    ("Patient: ನಾನು ಅಮೋಕ್ಸಿಸಿಲಿನ್ ಒಂದು ಮಾತ್ರೆ ದಿನಕ್ಕೆ ಎರಡು ಬಾರಿ ಮೂರು ದಿನ ತೆಗೆದುಕೊಂಡೆ.", "ಒಂದು ಮಾತ್ರೆ", "Not mentioned", "twice daily", "3 days"),
    ("Patient: I took amoxicillin.", "Not mentioned", "Not mentioned", "Not mentioned", "Not mentioned"),
])
def test_g_amount_vs_strength_vs_frequency_vs_duration(text, amount, strength, freq, dur):
    m = run(text)["extraction"]["medications"][0]
    norm = lambda v: v.replace(" ", "").lower()
    assert (m["amount"]["value"], norm(m["dose"]["value"]), m["frequency"]["value"], m["duration"]["value"]) == (amount, norm(strength), freq, dur)


def test_g_amount_does_not_remove_the_strength_prompt():
    ids = [p["id"] for p in run("Patient: I took amoxicillin, one tablet twice daily for three days.")["amr"]["prompts"]]
    assert "dose_missing_amoxicillin" in ids and "frequency_missing_amoxicillin" not in ids and "duration_missing_amoxicillin" not in ids


@pytest.mark.parametrize("text,kind", [
    ("Patient: Many years ago I got a rash after penicillin.", "historical"),
    ("Patient: I started azithromycin three days ago and now I have a rash since I started azithromycin.", "current"),
])
def test_g_historical_vs_current_reaction(text, kind):
    a = run(text)["extraction"]["allergies"]
    assert [r["kind"] for r in a["reactions"]] == [kind] and a["reported"] == []


def test_g_historical_reaction_plus_related_drug_is_a_verification_not_a_conflict():
    r = run("Patient: Years ago I got itching after penicillin. Recently I took amoxicillin for two days.")
    ps = [p for p in r["amr"]["prompts"] if p["rule"] == "reaction_overlap_"]
    assert len(ps) == 1 and ps[0]["category"] != "conflict" and "does not diagnose an allergy" in ps[0]["text_en"]


def test_g_real_contradiction_is_still_a_conflict():
    r = run("Patient: I took amoxicillin for three days. Actually no, it was five days.")
    assert any(p["topic"] == "contradiction" for p in r["amr"]["prompts"])


def test_g_self_medication_variants_give_one_prompt_each():
    for text in ("Patient: I took the leftover antibiotic tablets from the last time, twice daily for two days.",
                 "Patient: I bought amoxicillin from the medical shop without a prescription.",
                 "Patient: I took amoxicillin myself for two days."):
        ps = [p for p in run(text)["amr"]["prompts"] if p["topic"] == "self_medication"]
        assert len(ps) == 1 and "prescription" in ps[0]["text_en"]


def test_g_schema_valid_for_all_new_fields():
    for text in ("Patient: Years ago I got a rash after penicillin. No other allergy. I took amoxicillin, one tablet twice daily for three days.",
                 "Patient: I took some antibiotic."):
        r = run(text)
        assert r["structured_errors"] == [] and schema.validate(r["structured"]) == []
