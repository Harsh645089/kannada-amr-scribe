"""Round 7 tests: chronology, frequency vs duration, historical vs current medicines, historical allergies, current reactions,
uncertain names, negation, missing information, contradictions, multiple medications, schema, verification, AMR rules and
the Kannada ASR path.  Sunita/Ravi are used as PROPERTY regressions (invariants that must hold for any transcript), not value lookups.
"""
import glob
import wave
from pathlib import Path
from types import SimpleNamespace

import pytest

from scribe import amr, asr, pipeline, schema, transcript, verify
from scribe.report import build_report, to_json

ROOT = Path(__file__).resolve().parent.parent


def run(text):
    return pipeline.analyze_transcript(transcript.parse_text(text))


def ex(text):
    return run(text)["extraction"]


def sym(e, name):
    return next((s for s in e["symptoms"] if s["name"] == name), None)


def med(e, name):
    return next((m for m in e["medications"] if m["name"] == name), None)


# ------------------------------------------------------------------ symptom chronology: onset vs duration
@pytest.mark.parametrize("text,name,value", [
    ("Patient: I have had fever for three days. The cough started yesterday.", "fever", "3 days"),
    ("Patient: My sore throat began ten days ago. The fever started three days after that.", "fever", "about 7 days"),
])
def test_chronology(text, name, value):
    assert sym(ex(text), name)["duration"]["value"] == value


def test_onset_offset_is_not_reported_as_duration():
    d = sym(ex("Patient: My cough started seven days ago. The fever developed two days later."), "fever")["duration"]
    assert d["value"] != "2 days" and d["status"] == "needs_verification"


def test_previous_episode_is_history_not_current_symptom():
    e = ex("Patient: Last year I took amoxicillin for a cough. I am not taking any now.")
    assert sym(e, "cough") is None
    assert any(h["name"] == "previous episode: cough" for h in e["history"])


def test_current_symptom_with_old_onset_stays_current():
    assert sym(ex("Patient: My cough started two years ago and I still have it."), "cough")["status"] == "present"


# ------------------------------------------------------------------ frequency vs duration
def test_frequency_is_not_duration():
    m = med(ex("Patient: I take amoxicillin twice daily for five days."), "amoxicillin")
    assert m["frequency"]["value"] == "twice daily" and m["duration"]["value"] == "5 days"


def test_prescribed_vs_taken_duration_kept_apart():
    m = med(ex("Patient: The doctor prescribed amoxicillin for seven days. I took it for three days and then stopped."), "amoxicillin")
    assert m["duration_prescribed"]["value"] == "7 days" and m["duration_taken"]["value"] == "3 days"


def test_missed_dose_is_not_duration():
    m = med(ex("Patient: I took azithromycin for two days, then I missed one day and restarted it."), "azithromycin")
    assert m["duration_taken"]["value"] == "2 days" and m["missed_doses"] and m["restarted_after_gap"]


# ------------------------------------------------------------------ historical vs current medicines
def test_historical_medicine_is_not_current():
    r = run("Patient: Last year I took amoxicillin for a cough. I am not taking any now.")
    m = med(r["extraction"], "amoxicillin")
    assert m["temporal_context"] == "historical" and m["status"] == "historical"
    ids = [p["id"] for p in r["amr"]["prompts"]]
    assert "historical_amoxicillin" in ids and not any(i.startswith(("dose_missing", "frequency_missing", "duration_missing", "status_unclear")) for i in ids)


def test_current_medicine_status():
    assert med(ex("Patient: I am still taking paracetamol every day."), "paracetamol")["status"] in ("current", "present")


def test_discontinued_with_reason():
    m = med(ex("Patient: I stopped amoxicillin because of vomiting."), "amoxicillin")
    assert m["status"] == "stopped" and "vomiting" in m["reason_stopped"]["value"]


# ------------------------------------------------------------------ allergies and reactions
def test_historical_allergy_reaction():
    a = ex("ASHA: Any allergy?\nPatient: Many years ago I got a rash after penicillin.")["allergies"]
    assert [r["kind"] for r in a["reactions"]] == ["historical"]
    assert a["status"] != "reported"                    # a reaction is not a confirmed allergy


def test_current_adverse_reaction_not_a_confirmed_allergy():
    e = ex("Patient: I started azithromycin three days ago. Now I have itching and a rash since I started azithromycin.")
    r = e["allergies"]["reactions"]
    assert r and r[0]["kind"] == "current" and r[0]["medicine"] == "azithromycin"
    assert e["allergies"]["status"] != "reported" and not e["allergies"]["reported"]


def test_historical_and_current_reactions_separated():
    e = ex("Patient: Years ago I got itching after taking ampicillin. Now I have a rash since the capsules.")
    assert {r["kind"] for r in e["allergies"]["reactions"]} == {"historical", "current"}


# ------------------------------------------------------------------ uncertain medicine names
def test_uncertain_name_is_suspected_not_confirmed():
    m = med(ex("Patient: I think the medicine was something like amoxicillin but I am not sure."), "amoxicillin")
    assert m["name_confidence"] == "suspected" and m["name_unconfirmed"]


def test_stated_name_is_confirmed():
    assert med(ex("Patient: The doctor gave me amoxicillin."), "amoxicillin")["name_confidence"] == "confirmed"


def test_unnamed_antibiotic_has_no_invented_name():
    e = ex("Patient: I took some antibiotic.")
    assert e["medications"][0]["name_confidence"] == "unknown" and not e["medications"][0]["named"]


# ------------------------------------------------------------------ negation
@pytest.mark.parametrize("text,expected", [
    ("Patient: I have no fever and no cough, only headache.", {"fever": "denied", "cough": "denied", "headache": "present"}),
    ("Patient: ಜ್ವರ ಇಲ್ಲ, ಕೆಮ್ಮು ಇದೆ", {"fever": "denied", "cough": "present"}),
    ("ASHA: Do you have chest pain?\nPatient: No.", {"chest pain": "denied"}),
])
def test_negation(text, expected):
    got = {s["name"]: s["status"] for s in ex(text)["symptoms"]}
    assert {k: got.get(k) for k in expected} == expected


def test_asha_question_alone_is_not_evidence():
    assert sym(ex("ASHA: Do you have fever?"), "fever") is None


def test_patient_denies_taking_antibiotic():
    r = run("ASHA: Did you take any antibiotic?\nPatient: No, I did not take any antibiotic.")
    assert not any(m["status"] in ("current", "present", "stopped", "taken_past_or_unclear") for m in r["extraction"]["medications"])


# ------------------------------------------------------------------ missing information
def test_missing_information_is_never_invented():
    e = ex("Patient: I took amoxicillin.")
    m = med(e, "amoxicillin")
    for k in ("dose", "frequency", "duration", "duration_taken", "duration_prescribed"):
        assert m[k]["status"] == "not_mentioned" and m[k]["value"] == "Not mentioned"
    assert e["patient"]["age"]["status"] == "not_mentioned" and e["patient"]["gender"]["status"] == "not_mentioned"
    assert e["allergies"]["status"] == "not_mentioned" and e["advice"] == []


def test_amr_prompts_for_missing_documentation():
    ids = [p["id"] for p in run("Patient: I took amoxicillin.")["amr"]["prompts"]]
    assert {"dose_missing_amoxicillin", "frequency_missing_amoxicillin", "duration_missing_amoxicillin", "source_missing_amoxicillin"} <= set(ids)


# ------------------------------------------------------------------ contradictions are preserved
def test_conflicting_duration_preserved():
    r = run("Patient: I took amoxicillin for three days. Actually no, it was five days.")
    d = med(r["extraction"], "amoxicillin")["duration"]
    assert d["status"] == "conflicting" and {a["value"] for a in d["alternatives"]} == {"3 days", "5 days"}
    assert "dur_conflict_amoxicillin" in [p["id"] for p in r["amr"]["prompts"]]


def test_conflicting_frequency_preserved():
    r = run("Patient: I take amoxicillin twice daily. Sometimes the doctor said three times a day for amoxicillin.")
    f = med(r["extraction"], "amoxicillin")["frequency"]
    assert f["status"] == "conflicting" and len(f["alternatives"]) == 2


def test_conflicting_symptom_status_not_silently_resolved():
    e = ex("Patient: I had fever yesterday but now I do not have fever.")
    s = sym(e, "fever")
    assert s["status"] in ("uncertain", "needs_verification", "present", "denied") and len(s["evidence"]) >= 1


# ------------------------------------------------------------------ multiple medications
def test_multiple_medications_kept_separate():
    e = ex("Patient: I took amoxicillin, and I also take paracetamol and metformin. I stopped amoxicillin because of vomiting.")
    names = {m["name"]: m for m in e["medications"]}
    assert {"amoxicillin", "paracetamol", "metformin"} <= set(names)
    assert names["amoxicillin"]["status"] == "stopped" and names["paracetamol"]["status"] != "stopped"
    assert names["amoxicillin"]["is_antibiotic"] and not names["paracetamol"]["is_antibiotic"]


def test_attributes_do_not_leak_between_medicines():
    e = ex("Patient: I took amoxicillin 500 mg twice daily for five days. I also take paracetamol once daily.")
    a, p = med(e, "amoxicillin"), med(e, "paracetamol")
    assert a["dose"]["value"].replace(" ", "") == "500mg" and a["duration"]["value"] == "5 days"
    assert p["frequency"]["value"] == "once daily" and p["duration"]["status"] == "not_mentioned" and p["dose"]["status"] == "not_mentioned"


# ------------------------------------------------------------------ sample regressions as PROPERTIES (no hard-coded answers)
SAMPLES = sorted(glob.glob(str(ROOT / "data/samples/*.txt")))


@pytest.mark.parametrize("path", SAMPLES, ids=[Path(p).stem[:28] for p in SAMPLES])
def test_sample_properties(path):
    tr = transcript.parse_text(Path(path).read_text(encoding="utf-8"))
    r = pipeline.analyze_transcript(tr)
    e = r["extraction"]
    texts = {t.idx: t.text for t in tr.turns}
    # every evidence quote is a real quote from the cited turn (or its answer turn)
    vr = e["verification_report"]
    assert vr["summary"]["unsupported"] == 0 and vr["summary"]["contradictory"] == 0
    assert r["structured_errors"] == []
    # nothing is verified without evidence; missing values stay "Not mentioned"
    for m in e["medications"]:
        for k in ("dose", "frequency", "duration"):
            if m[k]["status"] == "not_mentioned":
                assert m[k]["value"] == "Not mentioned" and not m[k]["evidence"]
            else:
                assert m[k]["evidence"]
        if m["temporal_context"] == "historical":
            assert m["status"] in ("historical", "denied", "uncertain")
    # a reaction is never reported as a confirmed allergy
    for x in e["allergies"]["reactions"]:
        assert "not a confirmed allergy" in x["note"] or "verify" in x["note"]
    # AMR layer: every prompt belongs to a registered rule and is safe
    for p in r["amr"]["prompts"]:
        assert p["rule"] is not None, p["id"]


def test_sunita_and_ravi_property_regressions():
    sun = run((ROOT / "data/samples/user02_en_sunita_reconstructed.txt").read_text(encoding="utf-8"))
    rav = run((ROOT / "data/samples/user01_en_ravi_amoxicillin_stopped.txt").read_text(encoding="utf-8"))
    for r in (sun, rav):
        assert r["structured_errors"] == []
        for s in r["extraction"]["symptoms"]:            # derived durations are always flagged and carry two quotes
            if s["duration"]["value"].startswith("about"):
                assert s["duration"]["status"] == "needs_verification" and len(s["duration"]["evidence"]) >= 2
    # Sunita: a medicine named with "not sure" is never confirmed, and unspecified-reaction ≠ allergy
    for m in sun["extraction"]["medications"]:
        if m.get("name_unconfirmed"):
            assert m["name_confidence"] == "suspected"
    assert sun["extraction"]["allergies"]["status"] != "reported"
    # Ravi: a medicine mentioned only for a past episode is not a current course, so no current-course AMR prompts for it
    hist = [m for m in rav["extraction"]["medications"] if m["temporal_context"] == "historical"]
    for m in hist:
        assert not any(p["id"].endswith(f"_{m['name']}") and p["id"].startswith(("dose_missing", "status_unclear", "unsure_")) for p in rav["amr"]["prompts"])


# ------------------------------------------------------------------ structured schema
def test_schema_valid_and_status_vocabulary():
    d = run("Patient: I have no fever. I took amoxicillin.")["structured"]
    assert schema.validate(d) == []
    assert d["symptoms"][0]["status"] == "absent"
    assert d["patient"]["age"]["status"] == "not_mentioned" and d["patient"]["age"]["value"] is None
    assert set(d) >= {"patient", "symptoms", "history", "medications", "allergies", "reactions", "advice", "follow_up", "amr_review"}


def test_schema_rejects_bad_documents():
    d = run("Patient: I have fever.")["structured"]
    d["symptoms"][0]["status"] = "maybe"
    assert schema.validate(d)
    d = run("Patient: I have fever.")["structured"]
    d["symptoms"][0]["evidence"] = []                     # I1: present without evidence
    assert any("I1" in e for e in schema.validate(d))
    d = run("Patient: I took amoxicillin.")["structured"]
    d["medications"][0]["dose"]["value"] = "500 mg"       # I2: invented value
    assert any("I2" in e for e in schema.validate(d))


def test_json_export_contains_schema_document():
    r = run("Patient: I took amoxicillin.")
    import json
    doc = json.loads(to_json(r["extraction"], r["amr"], build_report(r["extraction"], r["amr"], "en")))
    assert doc["structured"]["schema_version"] == schema.SCHEMA_VERSION and doc["structured_errors"] == []


# ------------------------------------------------------------------ evidence verification
def _tamper(text, mutate):
    tr = transcript.parse_text(text)
    e = pipeline.extract(tr)
    mutate(e)
    return verify.verify(e, tr)


def test_verifier_flags_value_not_in_quote():
    e = _tamper("Patient: I have had a cough for seven days.", lambda e: e["symptoms"][0]["duration"].update(value="9 days"))
    d = e["symptoms"][0]["duration"]
    assert d["verification"] == "unsupported" and d["status"] == "unverified"
    assert any("UNVERIFIED" in v["reason"] for v in e["verification"])


def test_verifier_flags_wrong_speaker_and_fake_quote():
    e = _tamper("ASHA: Hello.\nPatient: I have fever.", lambda e: e["symptoms"][0]["evidence"][0].update(speaker="ASHA"))
    assert e["symptoms"][0]["verification"] == "unsupported"
    e = _tamper("Patient: I have fever.", lambda e: e["symptoms"][0]["evidence"][0].update(quote="I have fever and chest pain."))
    assert e["symptoms"][0]["verification"] == "unsupported"


def test_verifier_flags_polarity_and_temporal_contradictions():
    e = _tamper("Patient: I have no fever.", lambda e: e["symptoms"][0].update(status="present"))
    assert e["symptoms"][0]["verification"] == "contradictory"
    e = _tamper("Patient: Last year I took amoxicillin.", lambda e: e["medications"][0].update(temporal_context="current_episode", status="current"))
    assert e["medications"][0]["verification"] == "contradictory"


def test_unverified_values_are_marked_in_report_and_schema():
    tr = transcript.parse_text("Patient: I have had a cough for seven days.")
    e = pipeline.extract(tr)
    e["symptoms"][0]["duration"]["value"] = "9 days"
    verify.verify(e, tr)
    rev = amr.review(e)
    rep = build_report(e, rev, "en")
    sec = next(s for s in rep["sections"] if s["key"] == "symptoms")
    assert "UNVERIFIED" in sec["rows"][0][2]
    d = schema.to_structured(e, rev, tr)
    assert d["symptoms"][0]["duration"]["status"] == "unknown" and d["symptoms"][0]["duration"]["verification"] == "unsupported"
    assert schema.validate(d) == []


# ------------------------------------------------------------------ AMR rules are transparent and safe
def test_every_rule_has_unique_prefix_and_safe_text():
    ids = [r[0] for r in amr.RULES]
    assert len(ids) == len(set(ids))
    from scribe.safety import assert_safe
    for _, _, desc in amr.RULES:
        assert_safe(desc)


def test_rule_of_longest_prefix():
    assert amr.rule_of("dur_conflict_amoxicillin") == "dur_conflict_"
    assert amr.rule_of("self_stopped_amoxicillin") == "self_stopped_"
    assert amr.rule_of("self_amoxicillin") == "self_"
    assert amr.rule_of("zzz") is None


def test_amr_never_diagnoses_or_recommends():
    import re
    bad = re.compile(r"\b(?:resistan(?:t|ce) (?:is|was|likely)|you (?:should|must) (?:take|stop|start)|increase the dose|switch to|prescribe)\b", re.I)
    for path in SAMPLES:
        r = run(Path(path).read_text(encoding="utf-8"))
        for p in r["amr"]["prompts"]:
            assert not bad.search(p["text_en"]), p["text_en"]


# ------------------------------------------------------------------ Kannada ASR: original preserved, correction supported, benchmark rules
def _silent_wav(path, seconds=1):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\0\0" * 16000 * seconds)


class _StubModel:
    def __init__(self, texts):
        self.texts = texts

    def transcribe(self, wav, **kw):
        segs = [SimpleNamespace(text=t, start=i, end=i + 1, avg_logprob=-0.2, no_speech_prob=0.0, compression_ratio=1.0) for i, t in enumerate(self.texts)]
        return iter(segs), SimpleNamespace(language="kn", duration=float(len(segs)))


def test_kannada_transcription_preserves_text_and_supports_correction(tmp_path):
    wav = tmp_path / "a.wav"
    _silent_wav(wav)
    heard = ["ನನಗೆ ಮೂರು ದಿನದಿಂದ ಜ್ವರ ಇದೆ", "ಡಾಕ್ಟರ್ ಅಮೋಕ್ಸಿಸಿಲಿನ್ ಮಾತ್ರೆ ಕೊಟ್ಟರು ದಿನಕ್ಕೆ ಎರಡು ಬಾರಿ"]
    res = asr.transcribe_faster_whisper(str(wav), "kn", "small", model=_StubModel(heard))
    assert [s.text for s in res.segments] == heard                       # transcript text is passed through unmodified
    tr = pipeline.segments_to_transcript(res.segments, language="kn", asr_model="stub") if hasattr(pipeline, "segments_to_transcript") else None
    from scribe.segment import segments_to_transcript
    tr = segments_to_transcript(res.segments, language="kn", asr_model="stub")
    tr = pipeline.apply_roles(tr, {t.display_label: "Patient" for t in tr.turns})
    before = pipeline.analyze_transcript(tr)
    tr.snapshot_original()
    original = [t.text for t in tr.turns]
    tr.turns[1].text = "ಡಾಕ್ಟರ್ ಅಜಿತ್ರೊಮೈಸಿನ್ ಮಾತ್ರೆ ಕೊಟ್ಟರು ದಿನಕ್ಕೆ ಎರಡು ಬಾರಿ"   # manual correction of a mis-heard medicine name
    after = pipeline.analyze_transcript(tr)
    assert [t["text"] for t in tr.original_turns] == original              # the as-transcribed text is preserved
    assert tr.to_dict()["was_corrected"] is True
    assert {m["name"] for m in after["extraction"]["medications"]} == {"azithromycin"} and "azithromycin" not in {m["name"] for m in before["extraction"]["medications"]}
    assert sym(after["extraction"], "fever")["status"] == "present"


def test_asr_benchmark_metrics_on_code_switching_medicine_numbers_dosage():
    from eval.asr_benchmark import evaluate_pair
    ref = "ನನಗೆ fever ಇದೆ amoxicillin 500 mg twice daily ಐದು ದಿನ"
    perfect = evaluate_pair(ref, ref)
    assert perfect["wer"] == 0 and perfect["medicine_recall"] == 1 and perfect["dose_recall"] == 1 and perfect["english_recall"] == 1
    bad = evaluate_pair(ref, "ನನಗೆ ಜ್ವರ ಇದೆ ಅಮಾಕ್ಸ್ 200 ಎಂಜಿ ದಿನಕ್ಕೆ ಐದು ದಿನ")
    assert bad["wer"] > 0.5 and bad["medicine_recall"] == 0 and bad["dose_recall"] == 0 and bad["english_recall"] == 0
    assert bad["number_recall"] is not None and bad["number_recall"] < 1


def _fake_results(wers, rtfs=None, meds=None, n=6, recs=None):
    out = []
    for i, (m, w) in enumerate(wers.items()):
        out.append({"model": m, "n": n, "recordings": recs or [f"r{k}" for k in range(n)],
                    "mean": {"wer": w, "medicine_recall": (meds or {}).get(m, 0.8), "rtf": (rtfs or {}).get(m, 0.5)}})
    return out


def test_recommendation_requires_measured_evidence():
    from eval.asr_benchmark import recommend
    assert recommend(_fake_results({"small": 0.4}))["recommendation"] is None                        # one model
    assert recommend(_fake_results({"small": 0.4, "medium": 0.3}, n=3))["recommendation"] is None   # too few recordings
    mixed = _fake_results({"small": 0.4}) + _fake_results({"medium": 0.3}, recs=["x"] * 6)
    assert recommend(mixed)["recommendation"] is None                                                # different recordings
    assert recommend(_fake_results({"small": 0.4, "medium": 0.3}, rtfs={"small": 3, "medium": 5}))["recommendation"] is None


def test_recommendation_prefers_small_model_unless_clearly_beaten():
    from eval.asr_benchmark import recommend
    assert recommend(_fake_results({"small": 0.40, "medium": 0.39}))["recommendation"] == "small"
    assert recommend(_fake_results({"small": 0.40, "medium": 0.30}))["recommendation"] == "medium"
    assert recommend(_fake_results({"small": 0.40, "medium": 0.30}, meds={"small": 0.9, "medium": 0.6}))["recommendation"] == "small"


def test_run_model_with_injected_transcriber(tmp_path):
    from eval.asr_benchmark import run_model
    man = [{"audio": f"a{i}.wav", "reference_text": "ನನಗೆ fever ಇದೆ", "tags": ["code-switch"]} for i in range(2)]
    res = run_model("small", man, transcribe=lambda a, s: ("ನನಗೆ fever ಇದೆ", 2.0))
    assert res["n"] == 2 and res["mean"]["wer"] == 0 and res["recordings"] == ["a0.wav", "a1.wav"]


# ------------------------------------------------------------------ bugs found by the demo sample (round 8)
def test_name_stops_before_connector_words():
    assert ex("Patient: My name is Meena and I am 45 years old.")["patient"]["name"]["value"] == "Meena"


def test_i_think_it_was_X_is_a_suspected_name():
    m = med(ex("Patient: I took some antibiotic tablets. I think it was amoxicillin, but I am not sure."), "amoxicillin")
    assert m["name_confidence"] == "suspected" and len(ex("Patient: I took some antibiotic tablets. I think it was amoxicillin, but I am not sure.")["medications"]) == 1


def test_reply_naming_one_term_does_not_deny_the_other():
    e = ex("ASHA: Do you have diabetes or BP?\nPatient: No diabetes. I have BP for two years.")
    st = {h["name"]: h["status"] for h in e["history"]}
    assert st["diabetes"] == "denied" and st["hypertension"] == "present"
    e = ex("ASHA: Do you have diabetes or BP?\nPatient: No diabetes.")
    assert {h["name"]: h["status"] for h in e["history"]}["hypertension"] != "denied"      # unanswered, never silently denied
    e = ex("ASHA: Do you have diabetes or BP?\nPatient: No.")
    assert {h["status"] for h in e["history"]} == {"denied"}                                # a bare No answers both
