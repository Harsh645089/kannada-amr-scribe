"""English / Kannada labels for the report and UI.

IMPORTANT: Kannada strings here are a first draft written for the prototype. Machine-style
translation of medical text is error-prone, so a native Kannada speaker (ideally a health
professional) must review them before real use. Free-text quotes are never translated: they stay
in the language spoken, so the original wording can always be checked.
"""
from __future__ import annotations

import re

from .textutil import NEEDS_VERIFICATION, NOT_MENTIONED

KN = {
    NOT_MENTIONED: "ಉಲ್ಲೇಖಿಸಿಲ್ಲ",
    NEEDS_VERIFICATION: "ಪರಿಶೀಲನೆ ಅಗತ್ಯ",
    "Not applicable": "ಅನ್ವಯಿಸುವುದಿಲ್ಲ",
    # status words
    "present": "ಇದೆ (ರೋಗಿ ಹೇಳಿದಂತೆ)", "denied": "ಇಲ್ಲ ಎಂದು ರೋಗಿ ಹೇಳಿದ್ದಾರೆ", "uncertain": "ಖಚಿತವಿಲ್ಲ - ಪರಿಶೀಲನೆ ಅಗತ್ಯ",
    "needs_verification": "ಪರಿಶೀಲನೆ ಅಗತ್ಯ", "stopped": "ನಿಲ್ಲಿಸಿದ್ದಾರೆ", "completed": "ಕೋರ್ಸ್ ಮುಗಿಸಿದ್ದಾರೆ (ರೋಗಿ ಹೇಳಿದಂತೆ)", "current": "ಈಗ ತೆಗೆದುಕೊಳ್ಳುತ್ತಿದ್ದಾರೆ",
    "taken_past_or_unclear": "ತೆಗೆದುಕೊಂಡಿದ್ದಾರೆ (ಈಗಿನ ಸ್ಥಿತಿ ಸ್ಪಷ್ಟವಿಲ್ಲ)", "unclear": "ಸ್ಪಷ್ಟವಿಲ್ಲ", "reported": "ಇದೆ ಎಂದು ರೋಗಿ ಹೇಳಿದ್ದಾರೆ",
    "not_mentioned": "ಉಲ್ಲೇಖಿಸಿಲ್ಲ", "not_applicable": "ಅನ್ವಯಿಸುವುದಿಲ್ಲ",
    "reaction_reported": "ಪ್ರತಿಕ್ರಿಯೆ ವರದಿಯಾಗಿದೆ (ಅಲರ್ಜಿ ಖಚಿತವಿಲ್ಲ)", "emergency": "ತುರ್ತು ಚಿಕಿತ್ಸೆ ಸಲಹೆ", "bring_documents": "ಚೀಟಿ/ಮಾತ್ರೆ ಪಟ್ಟಿ ತರಲು ಸಲಹೆ",
    "Duration since diagnosis": "ಅವಧಿ", "advice": "ಸಲಹೆ", "referral": "ರೆಫರಲ್ (ವೈದ್ಯರ ಬಳಿ ಕಳುಹಿಸುವ ಸಲಹೆ)", "follow_up": "ಮುಂದಿನ ಭೇಟಿ (ಫಾಲೋ-ಅಪ್)", "investigation": "ಪರೀಕ್ಷೆ",
    "Prescribed / given by doctor or clinic (as reported)": "ವೈದ್ಯರು/ಕ್ಲಿನಿಕ್ ಕೊಟ್ಟಿದ್ದು (ರೋಗಿ ಹೇಳಿದಂತೆ)",
    "Self-obtained / pharmacy / leftover (as reported)": "ಸ್ವಯಂ / ಮೆಡಿಕಲ್ / ಉಳಿದಿದ್ದು (ರೋಗಿ ಹೇಳಿದಂತೆ)",
    "past": "ಹಿಂದಿನದು", "Patient stated no allergies": "ಅಲರ್ಜಿ ಇಲ್ಲ ಎಂದು ರೋಗಿ ಹೇಳಿದ್ದಾರೆ",
    # fields
    "Name": "ಹೆಸರು", "Age": "ವಯಸ್ಸು", "Gender": "ಲಿಂಗ", "Location": "ಸ್ಥಳ",
    # section titles
    "1. Patient Information": "೧. ರೋಗಿಯ ಮಾಹಿತಿ", "2. Chief Complaints": "೨. ಮುಖ್ಯ ದೂರುಗಳು",
    "3. Symptoms and Duration": "೩. ಲಕ್ಷಣಗಳು ಮತ್ತು ಅವಧಿ", "4. Relevant Medical History": "೪. ಸಂಬಂಧಿತ ವೈದ್ಯಕೀಯ ಇತಿಹಾಸ",
    "5. Current Medications": "೫. ಈಗಿನ ಔಷಧಗಳು", "6. Antibiotic Information": "೬. ಆಂಟಿಬಯೋಟಿಕ್ ಮಾಹಿತಿ",
    "7. Allergies": "೭. ಅಲರ್ಜಿಗಳು", "8. Advice Given": "೮. ನೀಡಿದ ಸಲಹೆ", "9. Follow-up Information": "೯. ಫಾಲೋ-ಅಪ್ ಮಾಹಿತಿ",
    "10. AMR-Related Review": "೧೦. AMR ಸಂಬಂಧಿತ ಪರಿಶೀಲನೆ", "11. Information Requiring Verification": "೧೧. ಪರಿಶೀಲನೆ ಅಗತ್ಯವಿರುವ ಮಾಹಿತಿ",
    # column headers
    "Field": "ಅಂಶ", "Value": "ಮಾಹಿತಿ", "Source quote": "ಮೂಲ ಹೇಳಿಕೆ", "Symptom": "ಲಕ್ಷಣ", "Status": "ಸ್ಥಿತಿ", "Duration": "ಅವಧಿ",
    "Severity (as stated)": "ತೀವ್ರತೆ (ಹೇಳಿದಂತೆ)", "Item": "ವಿಷಯ", "Timing": "ಯಾವಾಗ", "Medicine": "ಔಷಧ", "Dose": "ಡೋಸ್", "Frequency": "ದಿನಕ್ಕೆ ಎಷ್ಟು ಬಾರಿ",
    "Antibiotic": "ಆಂಟಿಬಯೋಟಿಕ್", "Prescribed / source": "ಯಾರು ಕೊಟ್ಟರು / ಎಲ್ಲಿಂದ ಪಡೆದರು", "Reason stopped": "ನಿಲ್ಲಿಸಿದ ಕಾರಣ", "Details": "ವಿವರಗಳು",
    "Advice": "ಸಲಹೆ", "Type": "ವಿಧ", "Review prompt": "ಪರಿಶೀಲನೆ ಸೂಚನೆ", "Category": "ವರ್ಗ", "Reason": "ಕಾರಣ",
    "Report title": "ವೈದ್ಯಕೀಯ ಸಂಭಾಷಣೆ ವರದಿ (ಡ್ರಾಫ್ಟ್)",
    "Report title approved": "ವೈದ್ಯಕೀಯ ಸಂಭಾಷಣೆ ವರದಿ (ಮಾನವ ಪರಿಶೀಲಕರಿಂದ ಪರಿಶೀಲಿಸಿ ಅನುಮೋದಿಸಲಾಗಿದೆ)",
    "Generated": "ತಯಾರಿಸಿದ ಸಮಯ", "Review status": "ಪರಿಶೀಲನಾ ಸ್ಥಿತಿ", "draft": "ಡ್ರಾಫ್ಟ್ - ಮಾನವ ಪರಿಶೀಲನೆ ಬಾಕಿ", "approved": "ಅನುಮೋದಿತ",
    "improving": "ಸುಧಾರಿಸುತ್ತಿದೆ", "persistent": "ಇನ್ನೂ ಇದೆ", "worsening": "ಹೆಚ್ಚಾಗುತ್ತಿದೆ", "resolved": "ಗುಣವಾಗಿದೆ",
    "worse at night": "ರಾತ್ರಿ ಹೆಚ್ಚು", "worse at evening": "ಸಂಜೆ ಹೆಚ್ಚು", "worse at morning": "ಬೆಳಿಗ್ಗೆ ಹೆಚ್ಚು", "worse at afternoon": "ಮಧ್ಯಾಹ್ನ ಹೆಚ್ಚು",
    "caution": "ಎಚ್ಚರಿಕೆ ಸಲಹೆ", "Course": "ಲಕ್ಷಣದ ಬದಲಾವಣೆ",
    "family history": "ಕುಟುಂಬದ ಇತಿಹಾಸ", "hospital/clinic visit": "ಆಸ್ಪತ್ರೆ/ಕ್ಲಿನಿಕ್ ಭೇಟಿ",
    # round 10 (AI review, to be confirmed by a native speaker): statuses, AMR categories, frequencies, severities
    "historical": "ಹಿಂದಿನ ಘಟನೆ (ಈಗಿನ ಬಳಕೆ ಅಲ್ಲ)", "conflicting": "ವಿರುದ್ಧ ಹೇಳಿಕೆಗಳು - ಪರಿಶೀಲನೆ ಅಗತ್ಯ", "unverified": "ದೃಢೀಕರಿಸಲಾಗಿಲ್ಲ (UNVERIFIED)",
    "unknown": "ಗೊತ್ತಿಲ್ಲ (ರೋಗಿಗೆ ತಿಳಿದಿಲ್ಲ)", "found": "ಇದೆ",
    "missing": "ಮಾಹಿತಿ ಇಲ್ಲ", "unclear": "ಸ್ಪಷ್ಟವಿಲ್ಲ", "info": "ಮಾಹಿತಿಗಾಗಿ", "conflict": "ವಿರೋಧಾಭಾಸ",
    "once daily": "ದಿನಕ್ಕೆ ಒಂದು ಬಾರಿ", "twice daily": "ದಿನಕ್ಕೆ ಎರಡು ಬಾರಿ", "three times daily": "ದಿನಕ್ಕೆ ಮೂರು ಬಾರಿ", "four times daily": "ದಿನಕ್ಕೆ ನಾಲ್ಕು ಬಾರಿ",
    "once a day": "ದಿನಕ್ಕೆ ಒಂದು ಬಾರಿ", "twice a day": "ದಿನಕ್ಕೆ ಎರಡು ಬಾರಿ", "three times a day": "ದಿನಕ್ಕೆ ಮೂರು ಬಾರಿ",
    "twice daily (morning and night)": "ದಿನಕ್ಕೆ ಎರಡು ಬಾರಿ (ಬೆಳಿಗ್ಗೆ ಮತ್ತು ರಾತ್ರಿ)",
    "mild": "ಸ್ವಲ್ಪ", "very": "ತುಂಬಾ", "severe": "ತೀವ್ರ", "increasing": "ಹೆಚ್ಚಾಗುತ್ತಿದೆ",
    "Transcript": "ಸಂಭಾಷಣೆ ಪಠ್ಯ", "Allergies": "ಅಲರ್ಜಿ", "Patient name": "ರೋಗಿಯ ಹೆಸರು", "Patient age": "ರೋಗಿಯ ವಯಸ್ಸು",
    "Patient location": "ರೋಗಿಯ ಸ್ಥಳ", "Patient gender": "ರೋಗಿಯ ಲಿಂಗ", "denied by patient": "ಇಲ್ಲ ಎಂದು ರೋಗಿ ಹೇಳಿದ್ದಾರೆ",
    "(no other medicines)": "(ಬೇರೆ ಔಷಧಗಳಿಲ್ಲ)",
}
_UNITS = {"day": "ದಿನ", "days": "ದಿನ", "week": "ವಾರ", "weeks": "ವಾರ", "month": "ತಿಂಗಳು", "months": "ತಿಂಗಳು", "year": "ವರ್ಷ", "years": "ವರ್ಷ", "hour": "ಗಂಟೆ", "hours": "ಗಂಟೆ"}
_DIGITS = str.maketrans("0123456789", "೦೧೨೩೪೫೬೭೮೯")


def tr(text: str, lang: str) -> str:
    """Translate a canonical label/value; unknown strings (quotes, free text) pass through."""
    if lang != "kn" or text is None:
        return text
    if text in KN:
        return KN[text]
    parts = text.split()
    if len(parts) == 2 and parts[1] in _UNITS and parts[0].replace(".", "").isdigit():
        return f"{parts[0].translate(_DIGITS)} {_UNITS[parts[1]]}"
    return text


def tr_name(canon: str, name_kn: str, lang: str) -> str:
    return f"{name_kn} ({canon})" if lang == "kn" and name_kn and name_kn != canon else canon


# Fixed English phrases inside flags / notes / verification reasons (applied longest first).
# AI-drafted in round 10; must be confirmed by a native Kannada speaker (docs/KANNADA_REVIEW.md).
PHRASES_KN = {
    "not a confirmed allergy and the cause is not established - verify with a healthcare professional":
        "ಇದು ಖಚಿತ ಅಲರ್ಜಿ ಅಲ್ಲ, ಕಾರಣವೂ ಖಚಿತವಾಗಿಲ್ಲ - ಆರೋಗ್ಯ ವೃತ್ತಿಪರರಿಂದ ಪರಿಶೀಲಿಸಿ",
    "patient-reported reaction after a medicine": "ಔಷಧ ತೆಗೆದುಕೊಂಡ ನಂತರ ಆದ ಪ್ರತಿಕ್ರಿಯೆ (ರೋಗಿ ಹೇಳಿದಂತೆ)",
    "location parsed by pattern - confirm spelling": "ಸ್ಥಳದ ಹೆಸರನ್ನು ಸ್ವಯಂಚಾಲಿತವಾಗಿ ಗುರುತಿಸಲಾಗಿದೆ - ಕಾಗುಣಿತ ಪರಿಶೀಲಿಸಿ",
    "allergy statement unclear or conflicting": "ಅಲರ್ಜಿ ಬಗ್ಗೆ ಹೇಳಿಕೆ ಸ್ಪಷ್ಟವಿಲ್ಲ ಅಥವಾ ವಿರುದ್ಧವಾಗಿದೆ",
    "patient unsure / tentative wording": "ರೋಗಿಗೆ ಖಚಿತವಿಲ್ಲ",
    "mentions a family member - verify who it refers to": "ಕುಟುಂಬದ ಸದಸ್ಯರ ಉಲ್ಲೇಖವಿದೆ - ಯಾರ ಬಗ್ಗೆ ಎಂದು ಪರಿಶೀಲಿಸಿ",
    "from a neighbouring sentence - verify it refers to this antibiotic": "ಪಕ್ಕದ ವಾಕ್ಯದಿಂದ ತೆಗೆದುಕೊಳ್ಳಲಾಗಿದೆ - ಇದೇ ಆಂಟಿಬಯೋಟಿಕ್ ಬಗ್ಗೆ ಎಂದು ಪರಿಶೀಲಿಸಿ",
    "speaker unknown": "ಮಾತನಾಡಿದವರು ಯಾರು ಎಂದು ತಿಳಿದಿಲ್ಲ",
    "said as a question": "ಪ್ರಶ್ನೆಯಾಗಿ ಹೇಳಲಾಗಿದೆ",
    "name unconfirmed - patient was not sure of the medicine name": "ಹೆಸರು ಖಚಿತವಿಲ್ಲ - ಔಷಧದ ಹೆಸರಿನ ಬಗ್ಗೆ ರೋಗಿಗೆ ಖಚಿತವಿಲ್ಲ",
    "name given by a caregiver for a child/relative - confirm this person is the patient": "ಮಗು/ಸಂಬಂಧಿಕರ ಪರವಾಗಿ ಆರೈಕೆದಾರರು ಹೇಳಿದ ಹೆಸರು - ಇವರೇ ರೋಗಿ ಎಂದು ದೃಢಪಡಿಸಿ",
    "'it' refers to the condition named for a relative in the previous sentence - verify": "'ಅದು' ಹಿಂದಿನ ವಾಕ್ಯದಲ್ಲಿ ಹೇಳಿದ ಸಂಬಂಧಿಕರ ಕಾಯಿಲೆಯನ್ನು ಸೂಚಿಸುತ್ತದೆ - ಪರಿಶೀಲಿಸಿ",
    "relative's condition - not the patient's": "ಸಂಬಂಧಿಕರ ಕಾಯಿಲೆ - ರೋಗಿಯದ್ದಲ್ಲ",
    "reason taken from the sentence right after the stop - verify it is the reason": "ನಿಲ್ಲಿಸಿದ ನಂತರದ ವಾಕ್ಯದಿಂದ ಕಾರಣ ತೆಗೆದುಕೊಳ್ಳಲಾಗಿದೆ - ಅದೇ ಕಾರಣವೇ ಎಂದು ಪರಿಶೀಲಿಸಿ",
    "medicine inferred from 'the tablets' referring to the only medicine named earlier - verify": "'ಆ ಮಾತ್ರೆ' ಎಂದರೆ ಹಿಂದೆ ಹೇಳಿದ ಒಂದೇ ಔಷಧ ಎಂದು ಊಹಿಸಲಾಗಿದೆ - ಪರಿಶೀಲಿಸಿ",
    "(inferred from 'the tablets')": "('ಆ ಮಾತ್ರೆ' ಎಂಬುದರಿಂದ ಊಹಿಸಲಾಗಿದೆ)",
    "cause not established, verify with a healthcare professional": "ಕಾರಣ ಖಚಿತವಾಗಿಲ್ಲ, ಆರೋಗ್ಯ ವೃತ್ತಿಪರರಿಂದ ಪರಿಶೀಲಿಸಿ",
    "cause not established": "ಕಾರಣ ಖಚಿತವಾಗಿಲ್ಲ",
    "onset reported after one of the recently taken medicines (which one is not identified)": "ಇತ್ತೀಚೆಗೆ ತೆಗೆದುಕೊಂಡ ಯಾವುದೋ ಔಷಧದ ನಂತರ ಶುರುವಾಯಿತು (ಯಾವುದು ಎಂದು ತಿಳಿದಿಲ್ಲ)",
    "onset reported after taking": "ಈ ಔಷಧ ತೆಗೆದುಕೊಂಡ ನಂತರ ಶುರುವಾಯಿತು:",
    "conflicting statements (present and denied)": "ವಿರುದ್ಧ ಹೇಳಿಕೆಗಳು (ಇದೆ ಮತ್ತು ಇಲ್ಲ ಎರಡೂ)",
    "conflicting statements": "ವಿರುದ್ಧ ಹೇಳಿಕೆಗಳು",
    "reported as both currently taken and stopped": "ಈಗಲೂ ತೆಗೆದುಕೊಳ್ಳುತ್ತಿದ್ದಾರೆ ಮತ್ತು ನಿಲ್ಲಿಸಿದ್ದಾರೆ ಎಂದು ಎರಡೂ ಹೇಳಲಾಗಿದೆ",
    "derived, not stated directly": "ನೇರವಾಗಿ ಹೇಳಿಲ್ಲ, ಲೆಕ್ಕ ಹಾಕಲಾಗಿದೆ",
    "approximate, please verify": "ಅಂದಾಜು, ದಯವಿಟ್ಟು ಪರಿಶೀಲಿಸಿ",
    "first patient turn with symptoms not found": "ಲಕ್ಷಣಗಳಿರುವ ಮೊದಲ ರೋಗಿಯ ಹೇಳಿಕೆ ಸಿಗಲಿಲ್ಲ",
    "listing all present symptoms": "ಇರುವ ಎಲ್ಲಾ ಲಕ್ಷಣಗಳನ್ನು ಪಟ್ಟಿ ಮಾಡಲಾಗಿದೆ",
    "The patient said an unnamed antibiotic was not taken. Please record this as reported": "ಹೆಸರು ಹೇಳದ ಆಂಟಿಬಯೋಟಿಕ್ ತೆಗೆದುಕೊಂಡಿಲ್ಲ ಎಂದು ರೋಗಿ ಹೇಳಿದ್ದಾರೆ. ಹೇಳಿದಂತೆ ದಾಖಲಿಸಿ",
    "No explicit allergy statement was made. The reactions above are reported events, not confirmed allergies":
        "ಅಲರ್ಜಿ ಬಗ್ಗೆ ಸ್ಪಷ್ಟ ಹೇಳಿಕೆ ಇಲ್ಲ. ಮೇಲಿನ ಪ್ರತಿಕ್ರಿಯೆಗಳು ವರದಿಯಾದ ಘಟನೆಗಳು, ಖಚಿತ ಅಲರ್ಜಿಗಳಲ್ಲ",
    "The patient said there is no other allergy": "ಬೇರೆ ಯಾವುದೇ ಅಲರ್ಜಿ ಇಲ್ಲ ಎಂದು ರೋಗಿ ಹೇಳಿದ್ದಾರೆ",
    "The reported reaction is not a confirmed allergy": "ವರದಿಯಾದ ಪ್ರತಿಕ್ರಿಯೆ ಖಚಿತ ಅಲರ್ಜಿ ಅಲ್ಲ",
    "it should be verified by a healthcare professional": "ಆರೋಗ್ಯ ವೃತ್ತಿಪರರು ಇದನ್ನು ಪರಿಶೀಲಿಸಬೇಕು",
    "confirmed allergy - not established": "ಖಚಿತ ಅಲರ್ಜಿ - ದೃಢಪಟ್ಟಿಲ್ಲ",
    "other allergies - denied": "ಬೇರೆ ಅಲರ್ಜಿಗಳು - ಇಲ್ಲ",
    "reaction - current (recent)": "ಪ್ರತಿಕ್ರಿಯೆ - ಇತ್ತೀಚಿನದು",
    "reaction - historical": "ಪ್ರತಿಕ್ರಿಯೆ - ಹಿಂದಿನದು",
    "No speaker labels found: turns were ASSUMED to alternate ASHA/Patient starting with ASHA": "ಮಾತನಾಡುವವರ ಹೆಸರು ಇರಲಿಲ್ಲ: ಆಶಾ ಮತ್ತು ರೋಗಿ ಸರದಿಯಲ್ಲಿ ಮಾತನಾಡಿದರು ಎಂದು ಊಹಿಸಲಾಗಿದೆ",
    "Please check the speaker labels on the Transcript page": "ಸಂಭಾಷಣೆ ಪುಟದಲ್ಲಿ ಮಾತನಾಡುವವರನ್ನು ಪರಿಶೀಲಿಸಿ",
    "Please verify it refers to this antibiotic": "ಇದೇ ಆಂಟಿಬಯೋಟಿಕ್ ಬಗ್ಗೆ ಎಂದು ಪರಿಶೀಲಿಸಿ",
    "Please verify who took it": "ಯಾರು ತೆಗೆದುಕೊಂಡರು ಎಂದು ಪರಿಶೀಲಿಸಿ",
    "Reaction (historical)": "ಪ್ರತಿಕ್ರಿಯೆ (ಹಿಂದಿನದು)", "Reaction (current)": "ಪ್ರತಿಕ್ರಿಯೆ (ಇತ್ತೀಚಿನದು)",
    "Symptom:": "ಲಕ್ಷಣ:", "Medicine:": "ಔಷಧ:", "History:": "ಇತಿಹಾಸ:", "Allergies": "ಅಲರ್ಜಿ",
    "Self-administered leftover medicine": "ಮನೆಯಲ್ಲಿ ಉಳಿದಿದ್ದ ಔಷಧವನ್ನು ಸ್ವತಃ ತೆಗೆದುಕೊಂಡಿದ್ದಾರೆ",
    "no prescription reported": "ಪ್ರಿಸ್ಕ್ರಿಪ್ಶನ್ ಬಗ್ಗೆ ಹೇಳಿಲ್ಲ",
    "no current prescription (patient said the doctor did not advise these tablets for the current illness)":
        "ಈಗಿನ ಪ್ರಿಸ್ಕ್ರಿಪ್ಶನ್ ಇಲ್ಲ (ಈ ಕಾಯಿಲೆಗೆ ವೈದ್ಯರು ಈ ಮಾತ್ರೆ ಹೇಳಿಲ್ಲ ಎಂದು ರೋಗಿ ಹೇಳಿದ್ದಾರೆ)",
    "doctor advised these tablets for the current illness (as reported)": "ಈ ಕಾಯಿಲೆಗೆ ವೈದ್ಯರು ಈ ಮಾತ್ರೆ ಹೇಳಿದ್ದಾರೆ (ರೋಗಿ ಹೇಳಿದಂತೆ)",
    "current prescription: not reported": "ಈಗಿನ ಪ್ರಿಸ್ಕ್ರಿಪ್ಶನ್: ಹೇಳಿಲ್ಲ",
    "Leftover tablets from an earlier prescription": "ಹಿಂದಿನ ಪ್ರಿಸ್ಕ್ರಿಪ್ಶನ್‌ನಿಂದ ಉಳಿದ ಮಾತ್ರೆಗಳು",
    "Leftover tablets": "ಉಳಿದ ಮಾತ್ರೆಗಳು", "(earlier illness)": "(ಹಿಂದಿನ ಕಾಯಿಲೆ)",
    "Self-obtained": "ಸ್ವತಃ ಪಡೆದದ್ದು", "self-administered": "ಸ್ವತಃ ತೆಗೆದುಕೊಂಡಿದ್ದಾರೆ",
    "Prescribed by a doctor": "ವೈದ್ಯರು ಬರೆದುಕೊಟ್ಟಿದ್ದು", "Source not mentioned": "ಮೂಲ ಉಲ್ಲೇಖಿಸಿಲ್ಲ",
    "(patient-reported)": "(ರೋಗಿ ಹೇಳಿದಂತೆ)", "(as reported)": "(ರೋಗಿ ಹೇಳಿದಂತೆ)",
    "was taken from a neighbouring sentence.": "ಪಕ್ಕದ ವಾಕ್ಯದಿಂದ ತೆಗೆದುಕೊಳ್ಳಲಾಗಿದೆ.",
    "also mentions a family member.": "ಕುಟುಂಬದ ಸದಸ್ಯರನ್ನೂ ಉಲ್ಲೇಖಿಸುತ್ತದೆ.",
    "Ignored the metadata header (title / language / patient / location lines)": "ಶೀರ್ಷಿಕೆ ಭಾಗವನ್ನು (ಶೀರ್ಷಿಕೆ / ಭಾಷೆ / ರೋಗಿ / ಸ್ಥಳ ಸಾಲುಗಳು) ಸಂಭಾಷಣೆ ಎಂದು ಪರಿಗಣಿಸಿಲ್ಲ",
    "years ago": "ವರ್ಷಗಳ ಹಿಂದೆ", "Male": "ಪುರುಷ", "Female": "ಮಹಿಳೆ",
    "Not mentioned": "ಉಲ್ಲೇಖಿಸಿಲ್ಲ", "please verify": "ದಯವಿಟ್ಟು ಪರಿಶೀಲಿಸಿ",
    " - duration": " - ಅವಧಿ", " - source": " - ಮೂಲ", " - dose": " - ಡೋಸ್", " - frequency": " - ಎಷ್ಟು ಬಾರಿ",
}
_PH_ORDER = sorted(PHRASES_KN, key=len, reverse=True)
_FIELD_KN = {"duration": "ಅವಧಿ", "dose": "ಡೋಸ್", "frequency": "ಎಷ್ಟು ಬಾರಿ"}
_LIST_RE = re.compile(r"[a-z][a-z /\-]*(?:, [a-z][a-z /\-]*)*")
_DUR_EN_RE = re.compile(r"\b(about )?(\d+) (days?|weeks?|months?|years?)\b")


def tr_cell(text, names=None):
    """Kannada report: translate fixed English phrases inside a GENERATED cell (never spoken quotes or advice text).
    `names` maps canonical medical names to Kannada ('fever' -> 'ಜ್ವರ') for comma lists such as chief complaints."""
    if not isinstance(text, str) or not text:
        return text
    if text in KN:
        return KN[text]
    if names and _LIST_RE.fullmatch(text) and all(p in names for p in text.split(", ")):
        return ", ".join(names[p] for p in text.split(", "))
    out = text
    for ph in _PH_ORDER:
        if ph in out:
            out = out.replace(ph, PHRASES_KN[ph])
    out = re.sub(r"^The (duration|dose|frequency) for (\S+) ", lambda m: f"{m.group(2)} - {_FIELD_KN[m.group(1)]}: ", out)
    out = re.sub(r"^The sentence about (\S+) ", r"\1 ಬಗ್ಗೆಯ ವಾಕ್ಯ ", out)
    out = re.sub(r"started (.+?) after (\S+)", r"\2 ಶುರುವಾದ \1 ನಂತರ ಶುರುವಾಯಿತು", out)
    return _DUR_EN_RE.sub(lambda m: ("ಸುಮಾರು " if m.group(1) else "") + m.group(2).translate(_DIGITS) + " " + _UNITS[m.group(3)], out)
