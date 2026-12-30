"""Every AMR rule is documented in amr.RULES AND can be triggered by a small transcript (rules are testable, not just listed)."""
import pytest

from scribe import amr, pipeline, transcript

TRIGGERS = {
    "no_antibiotic_mentioned": ("Patient: I have fever.", None),
    "denied_vs_named": ("ASHA: Did you take any antibiotic?\nPatient: No, I did not take any antibiotic.\nPatient: I took amoxicillin for five days.", None),
    "denied_": ("ASHA: Did you take amoxicillin?\nPatient: No, I did not take amoxicillin.", None),
    "historical_": ("Patient: Last year I took amoxicillin for a cough. I am not taking any now.", None),
    "unsure_": ("Patient: I am not sure if I took any antibiotic.", None),
    "name_missing": ("Patient: I took some antibiotic.", None),
    "name_unconfirmed_": ("Patient: I think it was something like amoxicillin but I am not sure.", None),
    "dose_missing_": ("Patient: I took amoxicillin.", None),
    "frequency_missing_": ("Patient: I took amoxicillin.", None),
    "duration_missing_": ("Patient: I took amoxicillin.", None),
    "dose_verify_": ("Patient: I took amoxicillin.\nPatient: My knee hurts a lot.\nPatient: 500 mg for five days.", None),
    "frequency_verify_": ("Patient: I took amoxicillin.\nPatient: My knee hurts a lot.\nPatient: Twice daily for five days.", None),
    "duration_verify_": ("Patient: I took amoxicillin.\nPatient: My knee hurts a lot.\nPatient: Twice daily for five days.", None),
    "conflict_": ("Patient: I am taking amoxicillin. Then I stopped amoxicillin.", None),
    "dose_conflict_": ("Patient: I took amoxicillin 500 mg. Later I took amoxicillin 250 mg.", None),
    "frequency_conflict_": ("Patient: I take amoxicillin twice daily. The label said amoxicillin three times a day.", None),
    "dur_conflict_": ("Patient: I took amoxicillin for three days. Actually no, it was five days.", None),
    "source_missing_": ("Patient: I took amoxicillin.", None),
    "self_stopped_": ("Patient: The doctor gave amoxicillin. I stopped it myself because I felt better.", None),
    "leftover_": ("Patient: I took the leftover antibiotic tablets from the last time, twice daily for two days.", None),
    "prescription_unverified_": ("Patient: I took amoxicillin myself for two days.", None),
    "early_stop_": ("Patient: I took the antibiotic for two days and stopped because the fever reduced.", None),
    "persistent_symptoms_": ("ASHA: Has your fever gone completely?\nPatient: No, I still have fever.\nPatient: I took the antibiotic for two days and stopped.", None),
    "self_": ("Patient: I bought amoxicillin from the medical shop without a prescription.", None),
    "reason_missing_": ("Patient: I stopped amoxicillin.", None),
    "adherence_": ("Patient: I took azithromycin for two days, then I missed one day and restarted it.", None),
    "status_unclear_": ("Patient: I took amoxicillin.", None),
    "spelling_": ("Patient: I took amoxcilin for five days.", None),
    "asr_": ("Patient: I took amoxicillin for five days.", 0.2),
    "family_": ("Patient: My son took amoxicillin for five days.", None),
    "generic_plus_named": ("Patient: I took some antibiotic. Then the doctor gave amoxicillin.", None),
    "allergy_not_mentioned": ("Patient: I took amoxicillin.", None),
    "allergy_overlap_": ("ASHA: Any allergy?\nPatient: Yes, I am allergic to penicillin.\nPatient: I took amoxicillin for five days.", None),
    "reaction_overlap_": ("Patient: Years ago I got itching after taking ampicillin. Now the doctor gave me amoxicillin.", None),
    "current_reaction_": ("Patient: I started azithromycin three days ago. Now I have itching and a rash since I started azithromycin.", None),
}


def _ids(text, conf):
    tr = transcript.parse_text(text)
    if conf is not None:
        for t in tr.turns:
            t.confidence = conf
    return [p["id"] for p in pipeline.analyze_transcript(tr)["amr"]["prompts"]]


def test_every_rule_has_a_trigger_case():
    assert set(TRIGGERS) == {r[0] for r in amr.RULES}


@pytest.mark.parametrize("rule", sorted(TRIGGERS))
def test_rule_fires(rule):
    text, conf = TRIGGERS[rule]
    fired = {amr.rule_of(i) for i in _ids(text, conf)}
    assert rule in fired, f"{rule} did not fire; got {sorted(x for x in fired if x)}"
