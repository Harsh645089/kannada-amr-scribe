# Kannada report wording – AI review (round 10), to be confirmed by a native speaker

**Status:** reviewed by the AI coding assistant, **not** by a native Kannada speaker. Every change below is a proposal. A native speaker
(ideally an ASHA trainer or health worker) should tick ✅ or write a correction, and the result should be applied in `scribe/i18n.py`.

## 1. Labels that were wrong or misleading (changed)
| English | Before | Problem | Now | Native speaker ✅ / correction |
|---|---|---|---|---|
| Referral | ಉಲ್ಲೇಖ (ರೆಫರಲ್) | ಉಲ್ಲೇಖ means "mention/reference"; easily confused with ಉಲ್ಲೇಖಿಸಿಲ್ಲ (not mentioned) on the same page | ರೆಫರಲ್ (ವೈದ್ಯರ ಬಳಿ ಕಳುಹಿಸುವ ಸಲಹೆ) | |
| Value (column) | ಮೌಲ್ಯ | means worth / price / moral value | ಮಾಹಿತಿ | |
| Field (column) | ವಿವರ | clashes with "Details" (ವಿವರಗಳು) | ಅಂಶ | |
| Course (symptom) | ಹಾದಿ (ಹೇಗೆ ಬದಲಾಗುತ್ತಿದೆ) | ಹಾದಿ = path/road | ಲಕ್ಷಣದ ಬದಲಾವಣೆ | |
| Frequency | ಎಷ್ಟು ಬಾರಿ | ambiguous (how many times in total?) | ದಿನಕ್ಕೆ ಎಷ್ಟು ಬಾರಿ | |
| Prescribed / source | ಬರೆದುಕೊಟ್ಟಿದ್ದು / ಮೂಲ | ಮೂಲ is abstract | ಯಾರು ಕೊಟ್ಟರು / ಎಲ್ಲಿಂದ ಪಡೆದರು | |
| Follow-up | ಫಾಲೋ-ಅಪ್ | English loan only | ಮುಂದಿನ ಭೇಟಿ (ಫಾಲೋ-ಅಪ್) | |
| persistent | ಮುಂದುವರಿದಿದೆ | formal | ಇನ್ನೂ ಇದೆ | |
| Timing | ಸಮಯ | means "time (of day)" | ಯಾವಾಗ | |
| reported (allergy) | ವರದಿಯಾಗಿದೆ | "has been reported" – unclear what | ಇದೆ ಎಂದು ರೋಗಿ ಹೇಳಿದ್ದಾರೆ | |

## 2. English that used to appear inside the Kannada report (now translated)
Measured on all 33 development samples: English phrases in generated (non-quote) cells went from **187 distinct phrases** to **~70**, and the
remaining ones are names, places and values kept exactly as spoken (correct by design). Newly translated groups – please check each:
* AMR categories: missing → ಮಾಹಿತಿ ಇಲ್ಲ, unclear → ಸ್ಪಷ್ಟವಿಲ್ಲ, info → ಮಾಹಿತಿಗಾಗಿ, conflict → ವಿರೋಧಾಭಾಸ
* Frequencies: once/twice/three times daily → ದಿನಕ್ಕೆ ಒಂದು / ಎರಡು / ಮೂರು ಬಾರಿ
* Severity: mild → ಸ್ವಲ್ಪ, very → ತುಂಬಾ, severe → ತೀವ್ರ
* Statuses: historical → ಹಿಂದಿನ ಘಟನೆ (ಈಗಿನ ಬಳಕೆ ಅಲ್ಲ), conflicting → ವಿರುದ್ಧ ಹೇಳಿಕೆಗಳು, unverified → ದೃಢೀಕರಿಸಲಾಗಿಲ್ಲ, unknown → ಗೊತ್ತಿಲ್ಲ (ರೋಗಿಗೆ ತಿಳಿದಿಲ್ಲ)
* ~45 verification notes (e.g. "not a confirmed allergy and the cause is not established – verify with a healthcare professional" →
  "ಇದು ಖಚಿತ ಅಲರ್ಜಿ ಅಲ್ಲ, ಕಾರಣವೂ ಖಚಿತವಾಗಿಲ್ಲ - ಆರೋಗ್ಯ ವೃತ್ತಿಪರರಿಂದ ಪರಿಶೀಲಿಸಿ"); the full list is `PHRASES_KN` in `scribe/i18n.py`.
* Medicine source summaries (leftover / self-obtained / prescribed / no current prescription).
* Chief-complaint lists now use Kannada names (ಜ್ವರ, ಕೆಮ್ಮು, ಗಂಟಲು ನೋವು); verification items "Symptom: fever" → "ಲಕ್ಷಣ: ಜ್ವರ (fever)".

**Never translated (by design):** the patient's and ASHA's own words (source-quote and advice columns), names, places, medicine names in
brackets (so the English canonical name can always be checked).

## 3. Points a native speaker should look at specifically
1. Register: the report uses formal written Kannada (ಹೇಳಿದ್ದಾರೆ). Is a simpler spoken style better for ASHA workers?
2. Loan words: ಡೋಸ್, ಆಂಟಿಬಯೋಟಿಕ್, ಪ್ರಿಸ್ಕ್ರಿಪ್ಶನ್, ಅಲರ್ಜಿ are kept as loan words because they are what health workers say. Agree?
3. The AMR prompt sentences (`text_kn` in `scribe/amr.py`) were written earlier and are shorter than the English; check that nothing important is lost.
4. PDF rendering: open a Kannada PDF and check vowel signs are not broken (e.g. ರೇಖಾ must not appear as ರೇಖ).

Reviewer name / date: ____________________
