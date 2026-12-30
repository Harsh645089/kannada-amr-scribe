"""AMR documentation-review module.

SCOPE (hard limit): documentation flags + general education only.
This module never diagnoses, predicts resistance, recommends/changes/stops any antibiotic or
dose. `safety.assert_safe` is run over every generated sentence (and in the test-suite).
"""
from __future__ import annotations

from . import lexicon as L
from .safety import assert_safe
from .textutil import NEEDS_VERIFICATION, NOT_MENTIONED

DISCLAIMER_EN = ("These are documentation review prompts and general education only. They are NOT medical advice, a diagnosis, "
                 "or a recommendation about any medicine. Any treatment decision must be made by a qualified healthcare professional.")
DISCLAIMER_KN = ("ಇವು ದಾಖಲೆ ಪರಿಶೀಲನೆಯ ಸೂಚನೆಗಳು ಮತ್ತು ಸಾಮಾನ್ಯ ಮಾಹಿತಿ ಮಾತ್ರ. ಇವು ವೈದ್ಯಕೀಯ ಸಲಹೆ, ರೋಗನಿರ್ಣಯ ಅಥವಾ ಯಾವುದೇ ಔಷಧದ ಶಿಫಾರಸು ಅಲ್ಲ. "
                 "ಯಾವುದೇ ಚಿಕಿತ್ಸೆಯ ತೀರ್ಮಾನವನ್ನು ಅರ್ಹ ಆರೋಗ್ಯ ವೃತ್ತಿಪರರೇ ತೆಗೆದುಕೊಳ್ಳಬೇಕು.")

# Short education blocks. Sources were checked while building this prototype (see docs/DATASETS.md);
# a clinician must still review wording before real-world use. Kannada text is a DRAFT translation.
EDUCATION = [
    {"id": "what_is_amr",
     "title_en": "What is antimicrobial resistance (AMR)?",
     "text_en": "AMR happens when bacteria, viruses, fungi and parasites no longer respond to the medicines that used to work against them, "
                "which can make infections hard or impossible to treat.",
     "title_kn": "ಆಂಟಿಮೈಕ್ರೋಬಿಯಲ್ ರೆಸಿಸ್ಟೆನ್ಸ್ (AMR) ಎಂದರೇನು?",
     "text_kn": "ಬ್ಯಾಕ್ಟೀರಿಯಾ, ವೈರಸ್, ಶಿಲೀಂಧ್ರ ಮತ್ತು ಪರಾವಲಂಬಿ ಜೀವಿಗಳು ಹಿಂದೆ ಪರಿಣಾಮಕಾರಿಯಾಗಿದ್ದ ಔಷಧಗಳಿಗೆ ಪ್ರತಿಕ್ರಿಯಿಸದಿರುವುದೇ AMR. "
                "ಇದರಿಂದ ಸೋಂಕುಗಳ ಚಿಕಿತ್ಸೆ ಕಷ್ಟ ಅಥವಾ ಅಸಾಧ್ಯವಾಗಬಹುದು.",
     "source": "WHO news release, 29 Apr 2025 (who.int)"},
    {"id": "misuse_drives_amr",
     "title_en": "Why does documentation of antibiotic use matter?",
     "text_en": "Overuse and misuse of antibiotics are major drivers of AMR. Clear records of which antibiotic was taken, for how long, and who "
                "prescribed it help the treating health professional understand the patient's medicine history.",
     "title_kn": "ಆಂಟಿಬಯೋಟಿಕ್ ಬಳಕೆಯ ದಾಖಲೆ ಏಕೆ ಮುಖ್ಯ?",
     "text_kn": "ಆಂಟಿಬಯೋಟಿಕ್‌ಗಳ ಅತಿಯಾದ ಮತ್ತು ತಪ್ಪಾದ ಬಳಕೆ AMR ಗೆ ಪ್ರಮುಖ ಕಾರಣ. ಯಾವ ಆಂಟಿಬಯೋಟಿಕ್, ಎಷ್ಟು ದಿನ, ಯಾರು ಕೊಟ್ಟರು ಎಂಬ ಸ್ಪಷ್ಟ ದಾಖಲೆ "
                "ಚಿಕಿತ್ಸೆ ನೀಡುವ ಆರೋಗ್ಯ ವೃತ್ತಿಪರರಿಗೆ ರೋಗಿಯ ಔಷಧ ಇತಿಹಾಸ ಅರ್ಥಮಾಡಿಕೊಳ್ಳಲು ಸಹಾಯ ಮಾಡುತ್ತದೆ.",
     "source": "WHO news release, 29 Apr 2025 (who.int)"},
    {"id": "community_messages",
     "title_en": "Community messages on antibiotics (India, NCDC)",
     "text_en": "Use antibiotics only when prescribed by a certified health professional. Follow the prescribed course as advised by the prescriber. "
                "Do not use leftover antibiotics and do not share antibiotics with others.",
     "title_kn": "ಆಂಟಿಬಯೋಟಿಕ್ ಬಗ್ಗೆ ಸಮುದಾಯಕ್ಕೆ ಸಂದೇಶಗಳು (NCDC, ಭಾರತ)",
     "text_kn": "ಅರ್ಹ ಆರೋಗ್ಯ ವೃತ್ತಿಪರರು ಬರೆದುಕೊಟ್ಟಾಗ ಮಾತ್ರ ಆಂಟಿಬಯೋಟಿಕ್ ಬಳಸಿ. ವೈದ್ಯರು ಹೇಳಿದ ಅವಧಿಯಂತೆ ತೆಗೆದುಕೊಳ್ಳಿ. "
                "ಉಳಿದ ಆಂಟಿಬಯೋಟಿಕ್ ಬಳಸಬೇಡಿ ಮತ್ತು ಇತರರೊಂದಿಗೆ ಹಂಚಿಕೊಳ್ಳಬೇಡಿ.",
     "source": "NCDC (MoHFW), 'What can the community do for AMR containment' (ncdc.mohfw.gov.in)"},
    {"id": "aware",
     "title_en": "WHO AWaRe groups (for awareness)",
     "text_en": "WHO groups antibiotics into Access, Watch and Reserve. Reserve antibiotics are last-resort medicines for multidrug-resistant "
                "infections. These groups guide health professionals; they are not a tool for patients or ASHA workers to choose medicines.",
     "title_kn": "WHO AWaRe ವರ್ಗೀಕರಣ (ಅರಿವಿಗಾಗಿ)",
     "text_kn": "WHO ಆಂಟಿಬಯೋಟಿಕ್‌ಗಳನ್ನು ಆಕ್ಸೆಸ್, ವಾಚ್ ಮತ್ತು ರಿಸರ್ವ್ ಎಂದು ವಿಂಗಡಿಸುತ್ತದೆ. ಇದು ಆರೋಗ್ಯ ವೃತ್ತಿಪರರಿಗೆ ಮಾರ್ಗದರ್ಶನ; "
                "ಔಷಧ ಆಯ್ಕೆ ಮಾಡಲು ರೋಗಿಗಳಿಗೆ ಅಥವಾ ಆಶಾ ಕಾರ್ಯಕರ್ತರಿಗೆ ಅಲ್ಲ.",
     "source": "WHO news release, 29 Apr 2025 (who.int)"},
    {"id": "role",
     "title_en": "Your role",
     "text_en": "Record what the patient reports, exactly as said, and mark what is unknown. Refer treatment questions to the doctor or health facility.",
     "title_kn": "ನಿಮ್ಮ ಪಾತ್ರ",
     "text_kn": "ರೋಗಿ ಹೇಳಿದ್ದನ್ನು ಹಾಗೆಯೇ ದಾಖಲಿಸಿ; ತಿಳಿಯದ ವಿಷಯವನ್ನು 'ಉಲ್ಲೇಖಿಸಿಲ್ಲ' ಎಂದು ಗುರುತಿಸಿ. ಚಿಕಿತ್ಸೆಯ ಪ್ರಶ್ನೆಗಳನ್ನು ವೈದ್ಯರಿಗೆ ಅಥವಾ ಆರೋಗ್ಯ ಕೇಂದ್ರಕ್ಕೆ ಕಳುಹಿಸಿ.",
     "source": "Project guidance"},
]

_CLASS_OF = {c: v[1] for c, v in L.ANTIBIOTICS.items()}

# ------------------------------------------------------------------------------------------------ rule registry
# Every prompt this module can produce, with the plain-language condition that triggers it. A prompt id starts with
# its rule id (the longest matching prefix wins). tests/test_amr_rules.py checks that (1) every emitted prompt belongs
# to a rule, (2) every rule can be triggered by a transcript, and (3) no rule text is a diagnosis/recommendation.
RULES = [
    ("no_antibiotic_mentioned", "info", "No medicine record is an antibiotic."),
    ("denied_vs_named", "conflict", "One record says no antibiotic was taken and another names an antibiotic."),
    ("denied_", "info", "The patient said this antibiotic was not taken."),
    ("historical_", "info", "An antibiotic is mentioned only as part of a past episode (e.g. 'last year'); it is recorded as history, not a current course."),
    ("unsure_", "unclear", "The patient was unsure whether an unnamed antibiotic was taken."),
    ("name_missing", "missing", "An antibiotic was mentioned without a name."),
    ("name_unconfirmed_", "unclear", "The patient was unsure of the antibiotic name; the name is only a suspected name."),
    ("dose_missing_", "missing", "No dose was mentioned for a current antibiotic."),
    ("frequency_missing_", "missing", "No frequency was mentioned for a current antibiotic."),
    ("duration_missing_", "missing", "No duration was mentioned for a current antibiotic."),
    ("dose_verify_", "unclear", "The dose came from a neighbouring sentence."),
    ("frequency_verify_", "unclear", "The frequency came from a neighbouring sentence."),
    ("duration_verify_", "unclear", "The duration came from a neighbouring sentence."),
    ("dose_conflict_", "conflict", "The patient gave different doses for the same antibiotic."),
    ("frequency_conflict_", "conflict", "The patient gave different frequencies for the same antibiotic."),
    ("dur_conflict_", "conflict", "The patient gave different durations (taken or prescribed) for the same antibiotic."),
    ("conflict_", "conflict", "Statements about one antibiotic contradict each other (e.g. taken now and stopped)."),
    ("source_missing_", "missing", "Who prescribed or supplied the antibiotic was not mentioned."),
    ("leftover_", "unclear", "Leftover antibiotic tablets from an earlier illness were used on the patient's own, without a current prescription (as stated); includes the request to verify the prescription."),
    ("prescription_unverified_", "unclear", "The patient took an antibiotic on their own (no leftover/purchase detail) and no prescription was reported; asks to verify it."),
    ("early_stop_", "unclear", "The antibiotic was stopped early (symptoms improved, or fewer days than the prescribed course) and the intended course length is unclear."),
    ("persistent_symptoms_", "unclear", "Symptoms were reported as still present after the antibiotic was used."),
    ("self_stopped_", "unclear", "The patient stopped the antibiotic without consulting the prescriber."),
    ("self_", "unclear", "The antibiotic was obtained without a prescription (as stated); includes the request to verify the prescription."),
    ("reason_missing_", "missing", "The antibiotic was stopped and no reason was mentioned."),
    ("adherence_", "unclear", "A missed dose/day or a restart was reported."),
    ("status_unclear_", "unclear", "It is unclear whether the antibiotic is still being taken, finished or stopped."),
    ("spelling_", "unclear", "The antibiotic name was matched approximately (possible mishearing)."),
    ("asr_", "unclear", "The speech recognition confidence was low for the sentence."),
    ("family_", "unclear", "The sentence mentions a family member as well as the antibiotic."),
    ("generic_plus_named", "unclear", "A named antibiotic and a general 'antibiotic' mention both exist as current courses."),
    ("allergy_not_mentioned", "missing", "An antibiotic is documented but allergy status was never discussed."),
    ("allergy_overlap_", "conflict", "A stated allergy and a documented antibiotic look related."),
    ("reaction_overlap_", "unclear", "A historical reaction after a drug (e.g. penicillin) and a documented antibiotic (e.g. possible amoxicillin) look related: one verification prompt for a professional; not a contradiction and not an allergy diagnosis."),
    ("current_reaction_", "unclear", "A new symptom after a recent medicine was reported."),
]


def _days(text: str):
    import re as _re
    m = _re.search(r"(\d+(?:\.\d+)?)\s*(day|week|month)", text or "")
    return float(m.group(1)) * {"day": 1, "week": 7, "month": 30}[m.group(2)] if m else None


# what kind of review prompt each rule is (so the reader can tell missing information from uncertainty, contradictions, reactions and self-medication)
TOPIC = {}
for _topic, _rules in {
    "missing_information": ["name_missing", "dose_missing_", "frequency_missing_", "duration_missing_", "source_missing_", "reason_missing_", "allergy_not_mentioned"],
    "uncertain_information": ["unsure_", "name_unconfirmed_", "dose_verify_", "frequency_verify_", "duration_verify_", "status_unclear_", "spelling_", "asr_", "family_", "generic_plus_named", "current_reaction_"],
    "contradiction": ["denied_vs_named", "dose_conflict_", "frequency_conflict_", "dur_conflict_", "conflict_", "allergy_overlap_"],
    "historical_reaction": ["reaction_overlap_"],
    "self_medication": ["leftover_", "self_", "prescription_unverified_"],
    "medication_change": ["early_stop_", "self_stopped_", "adherence_"],
    "clinical_follow_up": ["persistent_symptoms_"],
    "information": ["no_antibiotic_mentioned", "denied_", "historical_"],
}.items():
    for _r in _rules:
        TOPIC[_r] = _topic


def rule_of(prompt_id: str) -> str | None:
    hits = [r[0] for r in RULES if prompt_id.startswith(r[0])]
    return max(hits, key=len) if hits else None


def _prompt(pid, category, text_en, evidence=None, text_kn=None, priority="review"):
    assert_safe(text_en)
    return {"id": pid, "rule": rule_of(pid), "topic": TOPIC.get(rule_of(pid) or "", "information"), "category": category, "priority": priority, "text_en": text_en,
            "text_kn": text_kn or "", "evidence": evidence or []}


def review(extraction: dict) -> dict:
    """Build the AMR documentation review from an extraction result."""
    meds = extraction.get("medications", [])
    abx = [m for m in meds if m.get("is_antibiotic")]
    allergies = extraction.get("allergies", {})
    prompts: list[dict] = []

    if not abx:
        prompts.append(_prompt(
            "no_antibiotic_mentioned", "info",
            "No antibiotic was mentioned in this conversation. This does not mean no antibiotic was used; medicine history may simply not have been discussed.",
            text_kn="ಈ ಸಂಭಾಷಣೆಯಲ್ಲಿ ಆಂಟಿಬಯೋಟಿಕ್ ಬಗ್ಗೆ ಉಲ್ಲೇಖವಿಲ್ಲ. ಆಂಟಿಬಯೋಟಿಕ್ ಬಳಸಿಲ್ಲ ಎಂದು ಇದರ ಅರ್ಥವಲ್ಲ; ಔಷಧ ಇತಿಹಾಸದ ಬಗ್ಗೆ ಚರ್ಚಿಸದೇ ಇರಬಹುದು.",
            priority="info"))
    for m in abx:
        name = m["name"] if m.get("named") else "an unnamed antibiotic"
        label = m["name"] if m.get("named") else "(antibiotic - name not mentioned)"
        ev = m["evidence"][:3]
        if m.get("temporal_context") == "historical" and m["status"] != "denied":
            prompts.append(_prompt(f"historical_{label}", "info",
                                   (f"An earlier (past) mention of {name} was found. It is recorded as history, not as a current course, and no current-course details are requested. "
                                    if m.get("named") else
                                    "A past episode mentioned antibiotics (the patient was unsure or did not remember). It is recorded as history, not as a current course. ") +
                                   "Please add it to the medicine history only if the patient confirms it.", ev,
                                   "ಹಿಂದಿನ ಸಂದರ್ಭದ ಆಂಟಿಬಯೋಟಿಕ್ ಉಲ್ಲೇಖ ಇದು; ಈಗಿನ ಕೋರ್ಸ್ ಎಂದು ಪರಿಗಣಿಸಿಲ್ಲ. ರೋಗಿ ಖಚಿತಪಡಿಸಿದರೆ ಮಾತ್ರ ಔಷಧ ಇತಿಹಾಸಕ್ಕೆ ಸೇರಿಸಿ.", "info"))
            continue
        if m["status"] == "denied":
            prompts.append(_prompt(f"denied_{label}", "info", f"The patient said {name} was not taken. Please record this as reported.", ev, priority="info"))
            continue
        if (m["status"] == "uncertain" or m.get("class_uncertain")) and not m.get("named"):
            prompts.append(_prompt(f"unsure_{label}", "unclear",
                                   "The patient was unsure whether an antibiotic was taken or whether the tablets were an antibiotic (for example in a past episode). Please record this as reported and verify with a record if one is available.",
                                   ev, "ಆಂಟಿಬಯೋಟಿಕ್ ತೆಗೆದುಕೊಂಡಿದ್ದರೇ ಎಂದು ರೋಗಿಗೆ ಖಚಿತವಿಲ್ಲ. ಹೇಳಿದಂತೆ ದಾಖಲಿಸಿ; ದಾಖಲೆ ಲಭ್ಯವಿದ್ದರೆ ಪರಿಶೀಲಿಸಿ.", priority="info"))
            continue
        if not m.get("named"):
            prompts.append(_prompt(
                f"name_missing", "missing",
                "An antibiotic was mentioned, but its name was not available in the conversation. Please verify the name (and prescription details) "
                "with the appropriate source, such as the prescription, the medicine strip, or the dispensing shop, if possible.",
                ev, "ಆಂಟಿಬಯೋಟಿಕ್ ಬಗ್ಗೆ ಉಲ್ಲೇಖವಿದೆ, ಆದರೆ ಅದರ ಹೆಸರು ಸಂಭಾಷಣೆಯಲ್ಲಿ ಲಭ್ಯವಿಲ್ಲ. ಸಾಧ್ಯವಾದರೆ ಚೀಟಿ/ಮಾತ್ರೆ ಪಟ್ಟಿ/ಮೆಡಿಕಲ್ ಅಂಗಡಿಯಿಂದ ಹೆಸರು ಮತ್ತು ವಿವರಗಳನ್ನು ಪರಿಶೀಲಿಸಿ."))
        for k, kn in (("dose", "ಡೋಸ್"), ("frequency", "ಎಷ್ಟು ಬಾರಿ"), ("duration", "ಎಷ್ಟು ದಿನ")):
            if m[k]["status"] == "conflicting" and k != "duration":
                prompts.append(_prompt(f"{k}_conflict_{label}", "conflict",
                                       f"Different {k} values were stated for {name}: {', '.join(a['value'] for a in m[k]['alternatives'])}. Both are kept in the record. "
                                       "Please verify which is correct.", m[k]["evidence"], f"{kn}: ವಿಭಿನ್ನ ಮೌಲ್ಯಗಳನ್ನು ಹೇಳಲಾಗಿದೆ. ಯಾವುದು ಸರಿ ಎಂದು ಪರಿಶೀಲಿಸಿ.", "high"))
            if m[k]["status"] in ("not_mentioned", "unknown"):
                told = " The patient said they do not know it." if m[k]["status"] == "unknown" else ""
                if k == "dose" and (m.get("amount") or {}).get("status") == "found":
                    told += f" (The amount per administration was reported: {m['amount']['value']}.)"
                prompts.append(_prompt(f"{k}_missing_{label}", "missing",
                                       f"The {k if k != 'dose' else 'dose / strength (for example mg per tablet)'} for {name} was not mentioned." + told + " Please record it from the prescription or package if available.",
                                       (m[k]["evidence"] or ev),
                                       f"{kn} ಉಲ್ಲೇಖಿಸಿಲ್ಲ. ಲಭ್ಯವಿದ್ದರೆ ಚೀಟಿ ಅಥವಾ ಪ್ಯಾಕೆಟ್‌ನಿಂದ ದಾಖಲಿಸಿ.", "low"))
            elif m[k]["status"] == "needs_verification" and not all("missed" in f for f in m[k]["flags"]):
                prompts.append(_prompt(f"{k}_verify_{label}", "unclear",
                                       f"The {k} for {name} was taken from a neighbouring sentence. Please verify it refers to this antibiotic.", m[k]["evidence"]))
        if m["prescribed"] == NOT_MENTIONED:
            prompts.append(_prompt(f"source_missing_{label}", "missing",
                                   f"It is not mentioned who prescribed or supplied {name}. Please document the source as reported (for example doctor, clinic, pharmacy).", ev,
                                   "ಇದನ್ನು ಯಾರು ಬರೆದುಕೊಟ್ಟರು ಅಥವಾ ಎಲ್ಲಿಂದ ಪಡೆದರು ಎಂಬುದು ಉಲ್ಲೇಖಿಸಿಲ್ಲ. ರೋಗಿ ಹೇಳಿದಂತೆ ದಾಖಲಿಸಿ."))
        src = m.get("source") or {}
        if (src.get("leftover") or src.get("self_administered") or m["prescribed"].startswith("Self-obtained")) and src.get("current_prescription") != "yes":
            # ONE prompt for reported self-medication + unverified prescription (these used to be three overlapping prompts)
            if src.get("leftover"):
                when = " from an earlier illness" if src.get("prescribed_for") == "earlier illness" or src.get("previously_prescribed") else " (kept at home)"
                pid, lead = f"leftover_{label}", f"The patient reported using leftover {name}{when}, on their own and without a current prescription (as stated)."
            elif m["prescribed"].startswith("Self-obtained"):
                pid, lead = f"self_{label}", f"{name.capitalize()} was reported as obtained without a prescription (as stated by the patient)."
            else:
                pid, lead = f"prescription_unverified_{label}", f"The patient reported taking {name} on their own (as stated); no prescription was reported."
            prompts.append(_prompt(pid, "unclear", lead + " The original prescription was not seen. Please verify the prescription, the medicine strip or the dispensing record if available, "
                                   "and document what was found. Any question about using these antibiotics should be referred to a qualified healthcare professional.",
                                   src.get("evidence", [])[:3] or ev,
                                   "ಸ್ವಂತವಾಗಿ ಆಂಟಿಬಯೋಟಿಕ್ ಬಳಸಿದ್ದಾಗಿ ರೋಗಿ ಹೇಳಿದ್ದಾರೆ; ಪ್ರಿಸ್ಕ್ರಿಪ್ಶನ್ ವರದಿಯಾಗಿಲ್ಲ. ಹೇಳಿದಂತೆ ದಾಖಲಿಸಿ; ಚೀಟಿ/ಮಾತ್ರೆ ಪಟ್ಟಿ ಲಭ್ಯವಿದ್ದರೆ ಪರಿಶೀಲಿಸಿ; ಪ್ರಶ್ನೆಗಳಿದ್ದರೆ ಅರ್ಹ ಆರೋಗ್ಯ ವೃತ್ತಿಪರರಿಗೆ ತಿಳಿಸಿ.", "high"))
        if m["status"] == "stopped" and m["reason_stopped"]["status"] == "not_mentioned":
            prompts.append(_prompt(f"reason_missing_{label}", "missing",
                                   f"The patient reported stopping {name}; the reason for stopping was not mentioned. Please document the reason as reported.", ev,
                                   "ಔಷಧ ನಿಲ್ಲಿಸಿದ್ದಾಗಿ ರೋಗಿ ಹೇಳಿದ್ದಾರೆ, ಆದರೆ ಕಾರಣ ಉಲ್ಲೇಖಿಸಿಲ್ಲ. ರೋಗಿ ಹೇಳಿದ ಕಾರಣವನ್ನು ದಾಖಲಿಸಿ."))
        early = m["status"] == "stopped" and (m["reason_stopped"].get("category") == "symptoms improved"
                or (m["duration_taken"]["status"] == "found" and m["duration_prescribed"]["status"] == "found"
                    and _days(m["duration_taken"]["value"]) is not None and _days(m["duration_prescribed"]["value"]) is not None
                    and _days(m["duration_taken"]["value"]) < _days(m["duration_prescribed"]["value"])))
        if early:
            taken = m["duration_taken"]["value"] if m["duration_taken"]["status"] == "found" else "an unstated number of days"
            prompts.append(_prompt(f"early_stop_{label}", "unclear",
                                   f"The patient reported stopping {name} after {taken}" + (" because symptoms improved" if m["reason_stopped"].get("category") == "symptoms improved" else "") +
                                   ". The intended course length was " + ("recorded as " + m["duration_prescribed"]["value"] if m["duration_prescribed"]["status"] == "found" else "not documented") +
                                   ". Please document the intended course length and when it was stopped; any question about stopping early should go to a qualified healthcare professional.",
                                   m["reason_stopped"].get("evidence", [])[:2] + m["duration_taken"].get("evidence", [])[:1] or ev,
                                   "ಲಕ್ಷಣ ಕಡಿಮೆಯಾದ ಕಾರಣ ಅಥವಾ ಬೇಗನೆ ಔಷಧ ನಿಲ್ಲಿಸಿದ್ದಾಗಿ ರೋಗಿ ಹೇಳಿದ್ದಾರೆ. ಸೂಚಿಸಿದ ಕೋರ್ಸ್ ಅವಧಿ ದಾಖಲಿಸಿ; ಪ್ರಶ್ನೆಗಳಿದ್ದರೆ ಅರ್ಹ ಆರೋಗ್ಯ ವೃತ್ತಿಪರರಿಗೆ ತಿಳಿಸಿ.", "high"))
        persistent = [s["name"] for s in extraction.get("symptoms", []) if s["status"] == "present" and "persistent" in (s.get("course") or {}).get("tags", [])]
        if persistent and m["status"] in ("stopped", "completed", "current", "taken_past_or_unclear"):
            ev_p = [e for s in extraction["symptoms"] if s["name"] in persistent for e in (s.get("course") or {}).get("evidence", [])][:3]
            prompts.append(_prompt(f"persistent_symptoms_{label}", "unclear",
                                   f"Symptoms ({', '.join(persistent)}) were reported as still present after {name} was used. Please document this as reported and refer the patient to a "
                                   "qualified healthcare professional for assessment.", ev_p or ev,
                                   "ಆಂಟಿಬಯೋಟಿಕ್ ಬಳಸಿದ ನಂತರವೂ ಲಕ್ಷಣಗಳು ಮುಂದುವರಿದಿವೆ ಎಂದು ರೋಗಿ ಹೇಳಿದ್ದಾರೆ. ಹೇಳಿದಂತೆ ದಾಖಲಿಸಿ; ಅರ್ಹ ಆರೋಗ್ಯ ವೃತ್ತಿಪರರಿಂದ ಪರೀಕ್ಷೆಗೆ ಕಳುಹಿಸಿ.", "high"))
        if m.get("stopped_by_patient"):
            prompts.append(_prompt(f"self_stopped_{label}", "unclear",
                                   f"The patient reported stopping {name} on their own, without consulting the doctor (as stated). Please document this as reported; "
                                   "any question about the medicine should be referred to a qualified healthcare professional.",
                                   [m["stopped_by_patient"]],
                                   "ವೈದ್ಯರನ್ನು ಕೇಳದೆ ತಾವೇ ಔಷಧ ನಿಲ್ಲಿಸಿದ್ದಾಗಿ ರೋಗಿ ಹೇಳಿದ್ದಾರೆ. ಹೇಳಿದಂತೆ ದಾಖಲಿಸಿ; ಔಷಧದ ಬಗ್ಗೆ ಪ್ರಶ್ನೆಗಳಿದ್ದರೆ ಅರ್ಹ ಆರೋಗ್ಯ ವೃತ್ತಿಪರರಿಗೆ ತಿಳಿಸಿ.", "high"))
        if m.get("name_unconfirmed"):
            prompts.append(_prompt(f"name_unconfirmed_{label}", "unclear",
                                   f"The patient was not sure of the antibiotic name; '{m['name']}' is only a possible name heard from the patient and is not confirmed. "
                                   "Please verify the name against the prescription, the medicine strip or the dispensing shop.",
                                   m.get("name_evidence") or ev,
                                   "ಆಂಟಿಬಯೋಟಿಕ್ ಹೆಸರು ರೋಗಿಗೆ ಖಚಿತವಿಲ್ಲ; ಇದು ಸಂಭಾವ್ಯ ಹೆಸರು ಮಾತ್ರ. ಚೀಟಿ/ಮಾತ್ರೆ ಪಟ್ಟಿಯಿಂದ ಪರಿಶೀಲಿಸಿ."))
        for a in m.get("adherence", []):
            prompts.append(_prompt(f"adherence_{label}", "unclear",
                                   f"For {name}: {a['note']}. Please document how many days were actually taken and whether it is still being taken, as reported by the patient.",
                                   [a["evidence"]], "ತಪ್ಪಿದ ದಿನ ಮತ್ತು ಮರುಪ್ರಾರಂಭದ ಬಗ್ಗೆ ರೋಗಿ ಹೇಳಿದ್ದಾರೆ. ಎಷ್ಟು ದಿನ ತೆಗೆದುಕೊಂಡರು ಎಂದು ದಾಖಲಿಸಿ.", "low"))
        if m["status"] in ("taken_past_or_unclear", "unclear", "uncertain"):
            prompts.append(_prompt(f"status_unclear_{label}", "unclear",
                                   f"It is unclear whether {name} is still being taken or was finished or stopped. Please clarify with the patient and document the answer.",
                                   ([a["evidence"] for a in m.get("adherence", [])] or ev),
                                   "ಈಗಲೂ ತೆಗೆದುಕೊಳ್ಳುತ್ತಿದ್ದಾರೋ, ಮುಗಿಸಿದ್ದಾರೋ ಅಥವಾ ನಿಲ್ಲಿಸಿದ್ದಾರೋ ಸ್ಪಷ್ಟವಿಲ್ಲ. ರೋಗಿಯಿಂದ ಕೇಳಿ ದಾಖಲಿಸಿ.", "low"))
        for ci, c in enumerate(m.get("conflicts", [])):
            prompts.append(_prompt(f"conflict_{label}" + (f"_{ci + 1}" if ci else ""), "conflict",
                                   f"Possible conflict for {name}: {c}. Please verify with the patient and document the correct information.", ev,
                                   "ಮಾಹಿತಿಯಲ್ಲಿ ಸಂಭಾವ್ಯ ಗೊಂದಲವಿದೆ. ರೋಗಿಯಿಂದ ಪರಿಶೀಲಿಸಿ ಸರಿಯಾದ ಮಾಹಿತಿ ದಾಖಲಿಸಿ.", "high"))
        if len(m.get("duration_values", [])) > 1 or m["duration"]["status"] == "conflicting":
            prompts.append(_prompt(f"dur_conflict_{label}", "conflict",
                                   f"Different durations were mentioned for {name}: {', '.join(m['duration_values'])}. Please verify which is correct.", ev,
                                   "ವಿಭಿನ್ನ ಅವಧಿಗಳನ್ನು ಹೇಳಲಾಗಿದೆ. ಯಾವುದು ಸರಿ ಎಂದು ಪರಿಶೀಲಿಸಿ.", "high"))
        for f in m.get("flags", []):
            if f.startswith("spelling uncertain"):
                prompts.append(_prompt(f"spelling_{label}", "unclear", f"The antibiotic name may be misheard ({f.split(':', 1)[1].strip()}). Please verify the spelling against the prescription or strip.", ev))
            if f.startswith("low ASR"):
                prompts.append(_prompt(f"asr_{label}", "unclear", "The audio transcription of this part had low confidence. Please listen to the audio again and verify.", ev))
            if "family member" in f:
                prompts.append(_prompt(f"family_{label}", "unclear", f"The sentence about {name} also mentions a family member. Please verify who took it.", ev))

    # general cross-checks
    current_abx = [m for m in abx if m.get("temporal_context") != "historical"]
    named = [m for m in current_abx if m.get("named") and m["status"] != "denied"]
    unnamed = [m for m in current_abx if not m.get("named") and m["status"] != "denied"]
    denied_generic = [m for m in abx if not m.get("named") and m["status"] == "denied"]
    if named and denied_generic:
        prompts.append(_prompt("denied_vs_named", "conflict",
                               "The patient appears to have said no antibiotic was taken, but a named antibiotic was also mentioned. Please verify with the patient.",
                               denied_generic[0]["evidence"][:1] + named[0]["evidence"][:1],
                               "ಆಂಟಿಬಯೋಟಿಕ್ ತೆಗೆದುಕೊಂಡಿಲ್ಲ ಎಂದೂ, ಹೆಸರಿಸಿದ ಆಂಟಿಬಯೋಟಿಕ್ ಇದೆ ಎಂದೂ ಹೇಳಿದಂತಿದೆ. ರೋಗಿಯಿಂದ ಪರಿಶೀಲಿಸಿ.", "high"))
    if named and unnamed:
        prompts.append(_prompt("generic_plus_named", "unclear",
                               "Both a named antibiotic and a general 'antibiotic' mention are present. Please verify whether they refer to the same course or to different courses.",
                               unnamed[0]["evidence"][:1]))
    if abx and allergies.get("status") == "not_mentioned":
        prompts.append(_prompt("allergy_not_mentioned", "missing",
                               "Allergy status was not mentioned in this conversation. It is recorded as 'Not mentioned', not as 'no allergies'. Please ask and document it.",
                               [], "ಅಲರ್ಜಿ ಬಗ್ಗೆ ಉಲ್ಲೇಖವಿಲ್ಲ. ಇದನ್ನು 'ಅಲರ್ಜಿ ಇಲ್ಲ' ಎಂದು ಪರಿಗಣಿಸಿಲ್ಲ. ದಯವಿಟ್ಟು ಕೇಳಿ ದಾಖಲಿಸಿ."))
    # allergy vs medicine documentation overlap (documentation conflict only; no advice)
    for x in allergies.get("reactions", []):      # reactions are documentation items; they never become "current antibiotic courses"
        if x["kind"] == "historical" and x["medicine"] != "not identified":
            for m in named:
                if m["name"] == x["medicine"] or (_CLASS_OF.get(x["medicine"]) and _CLASS_OF.get(x["medicine"]) == m["drug_class"]):
                    possible = " (possible name - not confirmed by the patient)" if m.get("name_confidence") == "suspected" else ""
                    prompts.append(_prompt(f"reaction_overlap_{m['name']}", "unclear",
                                           f"The patient reported a historical reaction ({', '.join(x['symptoms'])}) after {x['medicine']} and also reported using {m['name']}{possible} recently. "
                                           "These are not treated as a contradiction. The identity of the medicine and the reaction history should be reviewed by a qualified healthcare professional; "
                                           "this record does not diagnose an allergy.", [x["evidence"]] + m["evidence"][:1],
                                           "ಹಿಂದೆ ಪೆನಿಸಿಲಿನ್ ನಂತರ ತೊಂದರೆ ವರದಿಯಾಗಿದೆ ಮತ್ತು ಇತ್ತೀಚೆಗೆ ಸಂಬಂಧಿತ ಔಷಧ ಬಳಸಿದ್ದಾಗಿ ಹೇಳಿದ್ದಾರೆ. ಇದು ವಿರೋಧಾಭಾಸವಲ್ಲ. ಔಷಧದ ಗುರುತು ಮತ್ತು ಹಿಂದಿನ ಪ್ರತಿಕ್ರಿಯೆಯನ್ನು ಅರ್ಹ ಆರೋಗ್ಯ ವೃತ್ತಿಪರರು ಪರಿಶೀಲಿಸಬೇಕು; ಇದು ಅಲರ್ಜಿ ರೋಗನಿರ್ಣಯವಲ್ಲ.", "high"))
        elif x["kind"] == "current" and abx:
            prompts.append(_prompt("current_reaction_medicine_unidentified" if x["medicine"] == "not identified" else f"current_reaction_{x['medicine']}", "unclear",
                                   f"A new {' and '.join(x['symptoms'])} was reported after a recent medicine"
                                   + ("; which medicine is not identified. " if x["medicine"] == "not identified" else f" ({x['medicine']}). ")
                                   + "Please document which medicines were taken and when it started, and inform the treating healthcare professional. The cause is not established.",
                                   [x["evidence"]], "ಇತ್ತೀಚಿನ ಔಷಧದ ನಂತರ ಹೊಸ ತೊಂದರೆ ವರದಿಯಾಗಿದೆ; ಯಾವ ಔಷಧ ಎಂದು ಗೊತ್ತಿಲ್ಲ. ದಾಖಲಿಸಿ ಮತ್ತು ಚಿಕಿತ್ಸಕ ಆರೋಗ್ಯ ವೃತ್ತಿಪರರಿಗೆ ತಿಳಿಸಿ.", "review"))
    for r in allergies.get("reported", []):
        allergens = {a.strip() for a in r["allergen"].split(",")}
        for m in named:
            if m["name"] in allergens or (m["drug_class"] == "penicillin" and "penicillin" in allergens):
                prompts.append(_prompt(f"allergy_overlap_{m['name']}", "conflict",
                                       f"An allergy ({r['allergen']}) and a medicine mention ({m['name']}) appear related in this record. Please verify both statements and "
                                       "inform the treating healthcare professional.", [r["evidence"]] + m["evidence"][:1],
                                       "ದಾಖಲೆಯಲ್ಲಿ ಅಲರ್ಜಿ ಮತ್ತು ಔಷಧ ಒಂದಕ್ಕೊಂದು ಸಂಬಂಧಿಸಿದಂತಿವೆ. ಎರಡನ್ನೂ ಪರಿಶೀಲಿಸಿ ಮತ್ತು ಚಿಕಿತ್ಸಕ ಆರೋಗ್ಯ ವೃತ್ತಿಪರರಿಗೆ ತಿಳಿಸಿ.", "high"))
    seen_ids, unique = set(), []
    for p_ in prompts:                       # the same prompt id is never listed twice
        if p_["id"] not in seen_ids:
            seen_ids.add(p_["id"])
            unique.append(p_)
    prompts = unique
    order = {"high": 0, "review": 1, "low": 2, "info": 3}
    prompts.sort(key=lambda p: order.get(p["priority"], 1))
    return {
        "antibiotics_mentioned": any(m["status"] != "denied" for m in abx),
        "antibiotics": abx,
        "prompts": prompts,
        "education": EDUCATION,
        "disclaimer_en": DISCLAIMER_EN,
        "disclaimer_kn": DISCLAIMER_KN,
        "label": "Review prompts - not medical recommendations",
    }


for _e in EDUCATION:       # safety check on static text at import time
    assert_safe(_e["text_en"])
