"""Round 10: the three weak evaluation metrics, the three unhandled phrasings, Kannada/Roman robustness,
the audio path and app hardening. Each bug is tested on the original wording AND on a second wording,
so the fixes are rules, not answers to one transcript."""
from __future__ import annotations

import math
import wave
from pathlib import Path

import pytest

from scribe import asr, diarize, report, storage
from scribe.pipeline import analyze_text
from scribe.segment import Segment

ROOT = Path(__file__).resolve().parent.parent


def run(t):
    return analyze_text(t)


def ex(t):
    return run(t)["extraction"]


def med(e, name):
    return next((m for m in e["medications"] if m["name"] == name), None)


def clean(r):
    vr = r["extraction"]["verification_report"]["summary"]
    return r["structured_errors"] == [] and vr["unsupported"] == 0 and vr["contradictory"] == 0


# ---------------------------------------------------------------- 1. patient name given by a caregiver (was 6/7)
@pytest.mark.parametrize("text,name", [
    ("Patient: My son Ravi, he is 6 years old. He has fever.", "Ravi"),
    ("Patient: It is my daughter, named Asha. She has cough since two days.", "Asha"),
    ("Patient: ನನ್ನ ಮಗಳ ಹೆಸರು ಸೀತಾ. ಅವಳಿಗೆ ಜ್ವರ ಇದೆ.", "ಸೀತಾ"),
])
def test_caregiver_gives_childs_name(text, name):
    r = run(text)
    p = r["extraction"]["patient"]["name"]
    assert p["value"] == name
    assert clean(r)


def test_caregiver_name_is_flagged_for_confirmation():
    p = ex("Patient: My son Ravi, he is 6 years old.")["patient"]["name"]
    assert any("caregiver" in f for f in p["flags"])


def test_lowercase_words_after_my_son_are_not_names():
    assert ex("Patient: My son has fever for two days.")["patient"]["name"]["status"] == "not_mentioned"


# ---------------------------------------------------------------- 2. "I don't have it" after a relative's condition (was 4/5)
@pytest.mark.parametrize("text,cond", [
    ("ASHA: Do you have TB history?\nPatient: My brother had TB. I don't have it.", "tuberculosis"),
    ("ASHA: Any sugar problem?\nPatient: My mother has diabetes. I do not have that.", "diabetes"),
])
def test_pronoun_denial_after_family_condition(text, cond):
    r = run(text)
    e = r["extraction"]
    assert (cond, "denied") in {(h["name"], h["status"]) for h in e["history"]}
    assert (cond, "present") in {(h["name"], h["status"]) for h in e["family_history"]}     # the relative's condition stays the relative's
    assert clean(r)


def test_pronoun_presence_after_family_condition():
    e = ex("Patient: My father had diabetes. I also have it.")
    assert ("diabetes", "present") in {(h["name"], h["status"]) for h in e["history"]}


def test_pronoun_without_family_condition_creates_nothing():
    assert ex("Patient: I took a tablet. I don't have it now.")["history"] == []


# ---------------------------------------------------------------- 3. leftover given by the patient / caregiver (prescribed-by was 10/11)
def test_leftover_given_by_caregiver_is_self_administered():
    r = run((ROOT / "data/samples/h03_codemixed_leftover_amoxicillin.txt").read_text(encoding="utf-8"))
    m = med(r["extraction"], "amoxicillin")
    assert m["source"]["leftover"] and m["source"]["self_administered"]
    assert m["prescribed"].startswith("Self-administered leftover")
    assert "from an earlier illness" not in " ".join(p["text_en"] for p in r["amr"]["prompts"])   # not stated -> not claimed
    assert clean(r)


def test_leftover_with_earlier_prescription_keeps_that_fact():
    m = med(ex("Patient: I took leftover amoxicillin tablets that the doctor gave me for an earlier illness. I took them myself."), "amoxicillin")
    assert m["source"]["previously_prescribed"] and m["source"]["leftover"] and m["source"]["type"] == "leftover_self_administered"


# ---------------------------------------------------------------- 4. unhandled phrasing: "since the tablets"
def test_since_the_tablets_links_to_the_only_named_medicine():
    r = run("ASHA: What medicines did you take?\nPatient: I took amoxicillin 500 mg twice a day for three days.\n"
            "ASHA: Any problem?\nPatient: I have a rash since the tablets.")
    rx = r["extraction"]["allergies"]["reactions"]
    assert [(x["medicine"], x["medicine_inferred"]) for x in rx] == [("amoxicillin", True)]
    assert any("inferred" in f for f in rx[0]["flags"])                       # shown for verification, never as a fact
    assert r["extraction"]["allergies"]["reported"] == []                      # a reaction is not a confirmed allergy
    assert clean(r)


def test_since_the_tablets_with_two_medicines_is_not_guessed():
    rx = ex("Patient: I took amoxicillin and paracetamol.\nPatient: I have a rash since the tablets.")["allergies"]["reactions"]
    assert rx and rx[0]["medicine"] == "not identified"


def test_one_of_the_tablets_is_never_resolved():
    rx = ex("Patient: The doctor gave me azithromycin. The rash started after one of the tablets, I do not know which one.")["allergies"]["reactions"]
    assert all(x["medicine"] == "not identified" for x in rx)


def test_historical_medicine_is_not_a_referent():
    rx = ex("Patient: Years ago I took penicillin.\nPatient: I have itching since the tablets.")["allergies"]["reactions"]
    assert rx and rx[0]["medicine"] == "not identified"


# ---------------------------------------------------------------- 5. unhandled phrasing: "the doctor did not prescribe it"
@pytest.mark.parametrize("text", [
    "Patient: The doctor did not prescribe it, I took amoxicillin.",
    "ASHA: Who gave you this?\nPatient: The doctor didn't give it, I bought amoxicillin from the medical shop.",
    "Patient: ಡಾಕ್ಟರ್ ಬರೆದುಕೊಟ್ಟಿಲ್ಲ, ನಾನೇ amoxicillin ತಗೊಂಡೆ.",
])
def test_negated_prescriber_is_not_a_denied_medicine(text):
    r = run(text)
    m = med(r["extraction"], "amoxicillin")
    assert m["status"] != "denied"                                            # the negation belongs to the doctor, not the medicine
    assert not m["prescribed"].startswith("Prescribed")
    assert m["source"]["current_prescription"] == "no" or m["prescribed"].startswith("Self")
    assert any(p["topic"] == "self_medication" for p in r["amr"]["prompts"])
    assert clean(r)


def test_real_denial_of_medicine_still_denied():
    assert med(ex("ASHA: Did you take amoxicillin?\nPatient: No, I did not take amoxicillin."), "amoxicillin")["status"] == "denied"


# ---------------------------------------------------------------- 6. unhandled phrasing: "tablets that were at home"
@pytest.mark.parametrize("text", [
    "Patient: I had fever. I took the azithromycin tablets that were at home.",
    "Patient: I gave him cefixime syrup we already had at home.",
    "Patient: ನಾನು ಮನೆಯಲ್ಲಿದ್ದ ಅಮೋಕ್ಸಿಸಿಲಿನ್ ಮಾತ್ರೆ ತಗೊಂಡೆ.",
])
def test_tablets_at_home_are_leftover(text):
    r = run(text)
    m = [m for m in r["extraction"]["medications"] if m["is_antibiotic"]][0]
    assert m["source"]["leftover"] and m["source"]["self_administered"]
    assert any(p["id"].startswith("leftover_") for p in r["amr"]["prompts"])
    assert clean(r)


# ---------------------------------------------------------------- 7. Kannada / Roman spellings and brand names
@pytest.mark.parametrize("text,canon", [
    ("Patient: ನಾನು ಅಜಿತ್ರಾಲ್ 500 ಮೂರು ದಿನ ತಗೊಂಡೆ.", "azithromycin"),
    ("Patient: I took Azithral 500 mg for three days.", "azithromycin"),
    ("Patient: I took Mox 500 mg twice daily.", "amoxicillin"),
    ("Patient: The doctor gave Zifi 200 mg.", "cefixime"),
    ("Patient: I took Ciprobid for UTI.", "ciprofloxacin"),
    ("Patient: The clinic gave me Moxclav.", "amoxicillin-clavulanate"),
    ("Patient: I took roxithromycin.", "roxithromycin"),
    ("Patient: ಸಿಪ್ರೋ ಮಾತ್ರೆ ತಗೊಂಡೆ.", "ciprofloxacin"),
])
def test_brand_and_spelling_variants(text, canon):
    assert med(ex(text), canon) is not None


def test_short_brand_does_not_match_inside_words():
    e = ex("Patient: I went to the metro station and took paracetamol.")
    assert not [m for m in e["medications"] if m["is_antibiotic"]]


ROMAN = """ASHA: Namaskara, enu problem?
Patient: Nanage moru dinadinda jvara ide, kemmu kooda ide.
ASHA: Yenadru maatre tagondira?
Patient: Haudu, doctor Azithral 500 mg bardu kottru. Dinakke ondu sala tagonde.
ASHA: Eega kooda tagolta iddira?
Patient: Illa, eradu dina aadmele nilsde. Jvara kadime aaytu.
ASHA: Allergy ideya?
Patient: Illa.
ASHA: Vaanti ideya?
Patient: Illa."""


def test_roman_script_kannada_conversation():
    r = run(ROMAN)
    e = r["extraction"]
    syms = {(s["name"], s["status"]) for s in e["symptoms"]}
    assert ("fever", "present") in syms and ("cough", "present") in syms and ("vomiting", "denied") in syms
    fever = next(s for s in e["symptoms"] if s["name"] == "fever")
    assert fever["duration"]["value"] == "3 days"
    m = med(e, "azithromycin")
    assert m["dose"]["value"] == "500 mg" and m["frequency"]["value"] == "once daily"
    assert m["status"] == "stopped" and m["duration"]["value"] == "2 days"
    assert m["prescribed"].startswith("Prescribed")
    assert e["allergies"]["status"] == "denied"
    assert clean(r)


def test_roman_frequency_canonicalised():
    m = med(ex("Patient: Amoxicillin dinakke eradu sala tagonde."), "amoxicillin")
    assert m["frequency"]["value"] == "twice daily"


# ---------------------------------------------------------------- 8. audio path
def _tone_wav(path, seconds=1.0, rate=22050):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(rate)
        frames = bytearray()
        for i in range(int(seconds * rate)):
            v = int(3000 * math.sin(2 * math.pi * 440 * i / rate))
            frames += v.to_bytes(2, "little", signed=True) * 2
        w.writeframes(bytes(frames))
    return path


def test_audio_converts_without_ffmpeg_via_pyav(tmp_path, monkeypatch):
    monkeypatch.setattr(asr.shutil, "which", lambda name: None)
    out = asr.convert_to_wav(str(_tone_wav(tmp_path / "a.wav", 1.5)), str(tmp_path))
    with wave.open(out, "rb") as w:
        assert w.getframerate() == 16000 and w.getnchannels() == 1
    assert 1.3 < asr.audio_duration(out) < 1.7


def test_unreadable_audio_gives_clear_error(tmp_path, monkeypatch):
    monkeypatch.setattr(asr.shutil, "which", lambda name: None)
    bad = tmp_path / "bad.mp3"
    bad.write_bytes(b"not audio at all" * 10)
    with pytest.raises(asr.ASRError, match="decode"):
        asr.convert_to_wav(str(bad), str(tmp_path))


def test_too_long_recording_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(asr.shutil, "which", lambda name: None)
    monkeypatch.setattr(asr, "audio_duration", lambda p: asr.MAX_AUDIO_S + 60)
    with pytest.raises(asr.ASRError, match="limit"):
        asr.transcribe_faster_whisper(str(_tone_wav(tmp_path / "a.wav")), model=object())


class _Seg:
    def __init__(self, text, start, end, lp):
        self.text, self.start, self.end, self.avg_logprob, self.no_speech_prob, self.compression_ratio = text, start, end, lp, 0.0, 1.0


class _Info:
    duration, language = 4.0, "kn"


class _Model:
    def __init__(self, lps):
        self.lps = lps

    def transcribe(self, *a, **k):
        return iter([_Seg(f"ವಾಕ್ಯ {i}", i, i + 1, lp) for i, lp in enumerate(self.lps)]), _Info()


def test_low_confidence_warning_and_progress(tmp_path, monkeypatch):
    monkeypatch.setattr(asr.shutil, "which", lambda name: None)
    seen = []
    res = asr.transcribe_faster_whisper(str(_tone_wav(tmp_path / "a.wav")), model=_Model([-1.5, -1.4, -0.2, -1.6]), progress=seen.append)
    assert res.info()["quality"]["level"] == "low"
    assert any("LOW" in w for w in res.warnings)
    assert seen and seen[-1] == 1.0 and seen == sorted(seen)


def test_good_confidence_has_no_low_warning(tmp_path, monkeypatch):
    monkeypatch.setattr(asr.shutil, "which", lambda name: None)
    res = asr.transcribe_faster_whisper(str(_tone_wav(tmp_path / "a.wav")), model=_Model([-0.1, -0.2, -0.15]))
    assert res.info()["quality"]["level"] == "ok" and not any("LOW" in w for w in res.warnings)


def test_role_suggestion_works_without_question_marks():
    segs = [Segment(text="ನಮಸ್ಕಾರ ಏನು ತೊಂದರೆ", start=0, end=2, speaker="Speaker 1"),
            Segment(text="ನನಗೆ ಜ್ವರ ಇದೆ", start=2.5, end=4, speaker="Speaker 2"),
            Segment(text="ಎಷ್ಟು ದಿನದಿಂದ", start=4.5, end=6, speaker="Speaker 1"),
            Segment(text="ಮೂರು ದಿನದಿಂದ", start=6.5, end=8, speaker="Speaker 2")]
    assert diarize.suggest_roles(segs) == {"Speaker 1": "ASHA", "Speaker 2": "Patient"}


def test_role_suggestion_when_patient_speaks_first():
    segs = [Segment(text="I have fever since two days.", start=0, end=2, speaker="Speaker 1"),
            Segment(text="How long have you had cough? Please visit the health centre.", start=2.5, end=5, speaker="Speaker 2")]
    assert diarize.suggest_roles(segs)["Speaker 2"] == "ASHA"


# ---------------------------------------------------------------- 9. app hardening: draft state, delete case
def test_exports_are_marked_draft_until_approved():
    r = run("Patient: I have fever.")
    draft = report.build_report(r["extraction"], r["amr"], "en", "draft")
    assert "DRAFT - NOT APPROVED" in report.to_markdown(draft)
    appr = report.build_report(r["extraction"], r["amr"], "en", "approved (human reviewed)")
    appr["approval"] = {"reviewer": "R", "approved_at": "2026-01-01 10:00"}
    assert "DRAFT - NOT APPROVED" not in report.to_markdown(appr)
    assert report.to_pdf(draft)[:4] == b"%PDF"


def test_delete_case(tmp_path):
    db = tmp_path / "c.db"
    a = storage.save_case({"x": 1}, path=db)
    b = storage.save_case({"x": 2}, path=db)
    assert storage.delete_case(a, path=db) is True
    assert [r[0] for r in storage.list_cases(path=db)] == [b]
    assert storage.load_case(a, path=db) is None
    assert storage.delete_case(a, path=db) is False


def test_app_shows_draft_banner_and_tagged_downloads():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()
    [b for b in at.button if b.label == "Load sample"][0].click().run()
    assert not at.exception
    assert any("DRAFT - not approved" in w.value for w in at.warning)
    at.sidebar.radio[0].set_value("4 · Report").run()
    assert not at.exception and any("DRAFT - not approved" in w.value for w in at.warning)


# ---------------------------------------------------------------- 10. defects found by held-out #3 (k01-k06) on its first run
@pytest.mark.parametrize("text", [
    "Patient: There was some Septran left from her brother's illness, so I gave her that.",
    "Patient: We had amoxicillin left after my husband's course, I gave it to my son.",
])
def test_left_from_someone_elses_course_is_leftover(text):
    m = [m for m in ex(text)["medications"] if m["is_antibiotic"]][0]
    assert m["source"]["leftover"] and m["source"]["self_administered"]


@pytest.mark.parametrize("text", ["Patient: The dentist gave me metronidazole.", "Patient: The PHC gave me cotrimoxazole tablets."])
def test_other_prescribers(text):
    m = [m for m in ex(text)["medications"] if m["is_antibiotic"]][0]
    assert m["prescribed"].startswith("Prescribed")


def test_nobody_prescribed_is_self_obtained():
    m = med(ex("Patient: Nobody prescribed it, but my neighbour gave me two azithromycin tablets."), "azithromycin")
    assert m["prescribed"].startswith("Self") and not m["conflicts"]


@pytest.mark.parametrize("text", ["Patient: I took azithromycin, one each day.", "Patient: Amoxicillin, one tablet a day."])
def test_one_each_day_is_a_frequency(text):
    m = [m for m in ex(text)["medications"] if m["is_antibiotic"]][0]
    assert m["frequency"]["status"] != "not_mentioned"


def test_age_after_name_without_old():
    assert ex("Patient: I am Suresh, 30 years, from Mandya.")["patient"]["age"]["value"] == "30 years"
    assert ex("Patient: I am Suresh. I have had BP for 30 years, ago it started.")["patient"]["age"]["status"] == "not_mentioned"


@pytest.mark.parametrize("reply", ["Not that I know of.", "Not that I am aware of."])
def test_not_that_i_know_is_uncertain_not_denied(reply):
    assert ex(f"ASHA: Any allergies to medicines?\nPatient: {reply}")["allergies"]["status"] == "needs_verification"


# ---------------------------------------------------------------- 11. real-audio findings: wrong-script output
def test_romanized_cer_scores_latin_script_kannada():
    from eval.translit import romanized_cer, kn_to_latin
    assert kn_to_latin("ನಮಸ್ಕಾರ ಡಾಕ್ಟರ್") == "namaskara daktar"
    ref = "ನಮಸ್ಕಾರ. ಬನ್ನಿ, ಕೂತುಕೊಳ್ಳಿ. ನಾನು ಡಾಕ್ಟರ್ ಮೆಹತಾ."
    assert romanized_cer(ref, "Namaskara, banni kootukolli, naanu doctor mehata") < 0.25
    assert romanized_cer(ref, "نمسکارا بنی") > 0.9


def test_wrong_script_output_is_warned(tmp_path, monkeypatch):
    monkeypatch.setattr(asr.shutil, "which", lambda name: None)

    class M(_Model):
        def transcribe(self, *a, **k):
            return iter([_Seg("Namaskara, nanu doctor mehata", 0, 2, -0.3)]), _Info()
    res = asr.transcribe_faster_whisper(str(_tone_wav(tmp_path / "a.wav")), language="kn", model=M([]))
    assert any("Latin script" in w for w in res.warnings)
    assert asr.dominant_script("ನಮಸ್ಕಾರ") == "kannada" and asr.dominant_script("نمسکارا") == "arabic"


# ---------------------------------------------------------------- 12. found in the user's downloaded report (2026-11-21)
@pytest.mark.parametrize("text", ["Patient: I took Azithral 500 tablets that were at home, once a day.",
                                  "Patient: I took Augmentin 625 tablets twice daily."])
def test_strength_number_before_tablets_is_not_an_amount(text):
    m = [m for m in ex(text)["medications"] if m["is_antibiotic"]][0]
    assert m["amount"]["status"] == "not_mentioned"           # "500 tablets" per dose would be an invented fact
    assert "unit not stated" in m["dose"]["value"] and m["dose"]["status"] == "needs_verification"   # number kept, unit never guessed


def test_plausible_amount_still_read():
    m = med(ex("Patient: I took amoxicillin, 2 tablets twice daily."), "amoxicillin")
    assert m["amount"]["value"].startswith("2 tablet")


def test_separate_sentence_no_prescription_is_linked():
    m = med(ex("Patient: The doctor did not prescribe anything. I took amoxicillin tablets that were at home."), "amoxicillin")
    assert m["source"]["current_prescription"] == "no" and m["status"] != "denied"


@pytest.mark.parametrize("text,cat", [
    ("Patient: ಎರಡು ದಿನ ಅಮೋಕ್ಸಿಸಿಲಿನ್ ತಗೊಂಡು ನಿಲ್ಲಿಸಿದೆ. ಜ್ವರ ಸ್ವಲ್ಪ ಕಡಿಮೆ ಆಯ್ತು.", "symptoms improved"),
    ("Patient: I took amoxicillin for two days and stopped. I was vomiting a lot.", "side effect / reaction"),
])
def test_reason_in_the_next_sentence(text, cat):
    m = [m for m in ex(text)["medications"] if m["is_antibiotic"]][0]
    assert m["status"] == "stopped" and m["reason_stopped"]["category"] == cat
    assert any("verify" in f for f in m["reason_stopped"]["flags"])


def test_reason_not_borrowed_from_another_turn():
    m = med(ex("Patient: I took amoxicillin for two days and stopped.\nASHA: Anything else?\nPatient: My fever reduced."), "amoxicillin")
    assert m["reason_stopped"]["status"] == "not_mentioned"


def test_followup_row_shows_every_instruction_in_the_sentence():
    r = run("ASHA: ಇವತ್ತೇ ಆರೋಗ್ಯ ಕೇಂದ್ರಕ್ಕೆ ಹೋಗಿ, ಮಾತ್ರೆ ಪಟ್ಟಿ ತೆಗೆದುಕೊಂಡು ಹೋಗಿ.")
    rows = next(s for s in report.build_report(r["extraction"], r["amr"])["sections"] if s["key"] == "followup")["rows"]
    assert "Referral" in rows[0][1] and "Bring prescription" in rows[0][1]


# ---------------------------------------------------------------- 13. defects found by the rule-blind independent set (i01-i18), tested on NEW wordings
@pytest.mark.parametrize("text,key,want", [
    ("ASHA: ನಿಮ್ಮ ಹೆಸರು ಏನು?\nPatient: ಗಂಗಮ್ಮ.", "name", "ಗಂಗಮ್ಮ"),
    ("ASHA: What is your name?\nPatient: Ramu. I work in the fields.", "name", "Ramu"),
    ("ASHA: ನಿಮಗೆ ಎಷ್ಟು ವಯಸ್ಸು?\nPatient: ಐವತ್ತಾರು.", "age", "56 years"),
    ("ASHA: Vayassu eshtu?\nPatient: Nalavattaidu varsha.", "age", "45 years"),
    ("ASHA: How old is he?\nPatient: Seventy two.", "age", "72 years"),
    ("ASHA: ಯಾವ ಊರು?\nPatient: ತುಮಕೂರು ಹತ್ರ ಕೋರಾ.", "location", "ಕೋರಾ"),
    ("ASHA: Where are you from?\nPatient: Near Mysuru, behind the temple.", "location", "Mysuru"),
])
def test_patient_details_answered_to_asha_question(text, key, want):
    r = run(text)
    assert r["extraction"]["patient"][key]["value"] == want and clean(r)


def test_greeting_by_asha_is_still_never_a_name():                 # Test Case 1 rule, kept
    assert ex("ASHA: ನಮಸ್ಕಾರ ರಾಧಾ, ಹೇಗಿದ್ದೀರಾ?\nPatient: ಜ್ವರ ಇದೆ.")["patient"]["name"]["status"] == "not_mentioned"


def test_years_ago_is_not_an_age():
    assert ex("Patient: ನನ್ನ ಅಣ್ಣನಿಗೆ ಮೂರು ವರ್ಷದ ಹಿಂದೆ ಟಿಬಿ ಆಗಿತ್ತು.")["patient"]["age"]["status"] == "not_mentioned"


def test_ನಿಮಗೆ_is_not_a_family_member():
    e = ex("ASHA: ನಿಮಗೆ ಯಾವತ್ತಾದರೂ ಅಸ್ತಮಾ ಬಂದಿತ್ತಾ?\nPatient: ಇಲ್ಲ.")
    assert ("asthma", "denied") in {(h["name"], h["status"]) for h in e["history"]} and not e["family_history"]


def test_polite_address_is_not_a_relative():
    s = next(s for s in ex("Patient: ಎರಡು ದಿನದಿಂದ ಜ್ವರ ಇದೆ ಅಕ್ಕ.")["symptoms"] if s["name"] == "fever")
    assert not any("family" in f for f in s["flags"])


def test_third_person_answer_about_relative_goes_to_family():
    e = ex("ASHA: What did your husband have?\nPatient: He had typhoid last month.")
    assert not [h for h in e["history"] if h["name"] == "typhoid"] and [h for h in e["family_history"] if h["name"] == "typhoid"]


def test_cough_not_stopping_is_present():
    s = next(s for s in ex("Patient: ಎರಡು ವಾರದಿಂದ ಕೆಮ್ಮು ನಿಲ್ಲುತ್ತಿಲ್ಲ.")["symptoms"] if s["name"] == "cough")
    assert s["status"] == "present"


def test_going_to_toilet_is_not_resolved():
    s = next(s for s in ex("Patient: ಬೆಳಗ್ಗೆಯಿಂದ ಭೇದಿ, ಆರು ಸಲ ಹೋಗಿದ್ದೀನಿ.")["symptoms"] if s["name"] == "diarrhoea")
    assert s["status"] == "present"


def test_negation_in_later_part_does_not_deny_symptom():
    s = next(s for s in ex("Patient: I feel weak, I cannot walk far.")["symptoms"] if s["name"] == "weakness")
    assert s["status"] == "present"


def test_roman_negative_verb_is_negation():
    m = [m for m in ex("Patient: Antibiotic yenu tagondilla.")["medications"] if m["is_antibiotic"]]
    assert m and m[0]["status"] == "denied"


@pytest.mark.parametrize("text", [
    "Patient: ಆಸ್ಪತ್ರೆಗೆ ಹೋಗಿದ್ದೆ. ಸೆಫಿಕ್ಸಿಮ್ 200 ಎಂಜಿ ಕೊಟ್ರು.",
    "Patient: I went to the clinic. They gave me cefixime 200 mg.",
    "ASHA: The doctor saw you?\nPatient: Yes.\nASHA: What medicine did they give?\nPatient: Cefixime 200 mg twice a day.",
])
def test_prescriber_in_preceding_sentence(text):
    m = med(ex(text), "cefixime")
    assert m["prescribed"].startswith("Prescribed")


def test_i_gave_after_clinic_is_not_prescribed():
    m = med(ex("Patient: We did not go to the clinic. I gave him leftover cefixime."), "cefixime")
    assert not m["prescribed"].startswith("Prescribed")


@pytest.mark.parametrize("text,canon", [("Patient: ನಮ್ಮ ಅಣ್ಣ ಸಿಪ್ರೋ ಮಾತ್ರೆ ಕೊಟ್ರು.", "ciprofloxacin"), ("Patient: My cousin gave me azithromycin.", "azithromycin")])
def test_relative_gave_is_self_obtained(text, canon):
    assert med(ex(text), canon)["prescribed"].startswith("Self")


def test_negated_prescription_chit_is_not_a_prescription():
    m = med(ex("Patient: ಮೆಡಿಕಲ್ ಶಾಪ್‌ನಲ್ಲಿ ಸಿಪ್ರೋ ತಗೊಂಡೆ. ಡಾಕ್ಟರ್ ಚೀಟಿ ಏನೂ ಇರಲಿಲ್ಲ."), "ciprofloxacin")
    assert m["prescribed"].startswith("Self") and not m["conflicts"]


@pytest.mark.parametrize("text,freq", [
    ("Patient: Amoxicillin, ಬೆಳಿಗ್ಗೆ ಒಂದು, ರಾತ್ರಿ ಒಂದು.", True), ("Patient: Amoxicillin beligge ondu raatri ondu.", True),
    ("Patient: Amoxicillin one tablet daily.", True)])
def test_spoken_frequencies(text, freq):
    assert (med(ex(text), "amoxicillin")["frequency"]["status"] != "not_mentioned") == freq


@pytest.mark.parametrize("text,num", [("Patient: I took Zifi 200 twice a day.", "200"), ("Patient: ಸಿಪ್ರೋಫ್ಲಾಕ್ಸಾಸಿನ್ ಐನೂರು ಕೊಟ್ರು.", "ಐನೂರು")])
def test_bare_strength_kept_with_unit_unknown(text, num):
    m = [m for m in ex(text)["medications"] if m["is_antibiotic"]][0]
    assert m["dose"]["value"].startswith(num) and "unit not stated" in m["dose"]["value"]


def test_strength_not_taken_from_days_or_times():
    m = med(ex("Patient: I took amoxicillin 5 days."), "amoxicillin")
    assert m["dose"]["status"] == "not_mentioned"


def test_same_duration_in_two_units_is_not_a_conflict():
    m = med(ex("Patient: Cefixime for 14 days. Yes, two weeks, I finished it."), "cefixime")
    assert m["duration"]["status"] != "conflicting"


def test_days_still_to_take_are_not_taken():
    m = med(ex("Patient: ಮೂರು ದಿನ ಅಮೋಕ್ಸಿಸಿಲಿನ್ ತಗೊಂಡೆ. ಇನ್ನೂ ಎರಡು ದಿನ ತಗೋಬೇಕು."), "amoxicillin")
    assert m["duration"]["value"] == "3 days"


def test_combination_brand_gives_both_antibiotics():
    names = {m["name"] for m in ex("Patient: I took Ciplox-TZ for loose motions.")["medications"] if m["is_antibiotic"]}
    assert names == {"ciprofloxacin", "tinidazole"}


def test_childhood_reaction_is_historical_not_a_course():
    e = ex("Patient: ಚಿಕ್ಕವಳಿದ್ದಾಗ ಪೆನ್ಸಿಲಿನ್ ಇಂಜೆಕ್ಷನ್ ಕೊಟ್ಟಾಗ ಗುಳ್ಳೆ ಎದ್ದಿತ್ತು.")
    assert not [m for m in e["medications"] if m["name"] == "penicillin"]
    assert [x for x in e["allergies"]["reactions"] if x["kind"] == "historical" and x["medicine"] == "penicillin"]


def test_test_question_does_not_deny_the_disease():
    e = ex("ASHA: Malaria test ಮಾಡಿಸಿದ್ರಾ?\nPatient: ಇಲ್ಲ ಇನ್ನೂ.")
    assert not [h for h in e["history"] if h["name"] == "malaria"]


def test_kannada_report_has_no_english_category_words():
    r = run((ROOT / "data/samples/user03_kn_testcase1.txt").read_text(encoding="utf-8"))
    amr = next(s for s in report.build_report(r["extraction"], r["amr"], "kn")["sections"] if s["key"] == "amr")
    assert not {row[1] for row in amr["rows"]} & {"missing", "unclear", "info", "conflict"}


# ---------------------------------------------------------------- 14. ASR: short chunks cut at pauses (measured: WER 0.73 -> 0.27 on the real conversation)
def test_speech_chunks_are_short_and_cover_the_speech(tmp_path):
    wav = asr.convert_to_wav(str(ROOT / "data/samples/audio/dpisd_kannada_convo_001.mp3"), str(tmp_path))
    audio = asr._wav_array(wav)
    ch = asr._speech_chunks(audio, 8.0)
    assert len(ch) >= 5
    assert all((b - a) / 16000 <= 8.5 for a, b in ch)                          # VAD padding may add a fraction of a second
    assert sum(b - a for a, b in ch) / len(audio) > 0.6                         # most of the recording is speech and is kept
    assert all(ch[i][1] <= ch[i + 1][0] + 16000 for i in range(len(ch) - 1))   # in order, not overlapping by more than padding


def test_chunking_not_used_for_stub_models(tmp_path, monkeypatch):
    monkeypatch.setattr(asr.shutil, "which", lambda name: None)
    res = asr.transcribe_faster_whisper(str(_tone_wav(tmp_path / "a.wav")), model=_Model([-0.1]))
    assert len(res.segments) == 1


def test_unusable_model_is_never_recommended():
    from eval.asr_benchmark import recommend
    res = [{"model": "tiny", "n": 6, "recordings": list("abcdef"), "mean": {"wer": 1.38, "medicine_recall": None, "rtf": 0.2}},
           {"model": "ukta-app/whisper-kannada-ct2", "n": 6, "recordings": list("abcdef"), "mean": {"wer": 0.27, "medicine_recall": None, "rtf": 2.9}}]
    assert recommend(res)["recommendation"] is None
    res[1]["mean"]["rtf"] = 1.5
    assert recommend(res)["recommendation"] == "ukta-app/whisper-kannada-ct2"
