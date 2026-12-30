"""Bilingual (Kannada / English / romanised) lexicons used by the rule-based extractor.

Design notes
* Every canonical entry carries a Kannada display name used by the Kannada report.
* The lists are deliberately conservative: a term only counts when it is in a list.
  Anything else is reported as "Not mentioned" rather than guessed.
* Kannada Whisper output spells loan-words (drug names) inconsistently, so several
  spellings are listed; `antibiotic_fuzzy_candidates` flags near-misses for verification.
* These lists are a starting point for a student prototype, NOT a clinical vocabulary.
  They should be reviewed by a clinician / native speaker before any real use.
"""
from __future__ import annotations

# ------------------------------------------------------------------ symptoms
# canonical -> (kannada display, [terms])
SYMPTOMS: dict[str, tuple[str, list[str]]] = {
    "fever": ("ಜ್ವರ", ["ಜ್ವರ", "jwara", "fever", "temperature", "ಬಿಸಿ ಇದೆ", "jvara", "jwra", "jvra"]),
    "cough": ("ಕೆಮ್ಮು", ["ಕೆಮ್ಮು", "ಕೆಮ್ಮ", "kemmu", "cough", "kemmo", "coughing", "ಕೆಮ್ಮುತ್ತಿದ್ದೇನೆ"]),
    "sputum / phlegm": ("ಕಫ", ["ಕಫ", "sputum", "phlegm", "mucus", "kapha", "kafa"]),
    "cold / runny nose": ("ಶೀತ", ["ಶೀತ", "ನೆಗಡಿ", "ಮೂಗು ಸೋರ", "ಮೂಗಿನಲ್ಲಿ ನೀರು", "runny nose", "common cold", "cold and", "sheeta", "shita", "negadi", "running nose", "a cold", "and cold", "ಮತ್ತೆ cold", "cough and cold", "cold and cough"]),
    "headache": ("ತಲೆನೋವು", ["ತಲೆನೋವು", "ತಲೆ ನೋವು", "ತಲೆನೋವ", "headache", "head ache", "head pain", "tale novu", "talenovu"]),
    "dizziness": ("ತಲೆ ಸುತ್ತು", ["ತಲೆ ಸುತ್ತ", "ತಲೆಸುತ್ತ", "dizzy", "dizziness", "giddiness"]),
    "fatigue / tiredness": ("ದಣಿವು / ಸುಸ್ತು", ["ದಣಿವು", "ದಣಿವ", "ಸುಸ್ತು", "ಸುಸ್ತ", "ಆಯಾಸ", "tired", "tiredness", "fatigue", "exhausted"]),
    "weakness": ("ನಿಶ್ಯಕ್ತಿ", ["ನಿಶ್ಯಕ್ತಿ", "ಅಶಕ್ತಿ", "ಬಲಹೀನ", "weakness", "feeling weak", "feel weak", "sustu", "nishakti"]),
    "sore throat": ("ಗಂಟಲು ನೋವು", ["ಗಂಟಲು ನೋವು", "ಗಂಟಲಿನಲ್ಲಿ ನೋವು", "ಗಂಟಲ ನೋವು", "ಗಂಟಲುನೋವು", "sore throat", "throat pain", "gantalu novu", "gantalunovu", "throat is paining", "throat paining", "throat is sore"]),
    "stomach pain": ("ಹೊಟ್ಟೆ ನೋವು", ["ಹೊಟ್ಟೆ ನೋವು", "ಹೊಟ್ಟೆನೋವು", "ಹೊಟ್ಟೆಯಲ್ಲಿ ನೋವು", "stomach pain", "stomach ache", "abdominal pain", "belly pain", "hotte novu", "hottenovu"]),
    "diarrhoea": ("ಭೇದಿ", ["ಭೇದಿ", "ಬೇಧಿ", "ಅತಿಸಾರ", "diarrhoea", "diarrhea", "loose motion", "loose stools", "bhedi", "bedhi", "loose motions"]),
    "vomiting": ("ವಾಂತಿ", ["ವಾಂತಿ", "vomit", "vomiting", "vaanti", "vanti", "vomiting aagide"]),
    "nausea": ("ವಾಕರಿಕೆ", ["ವಾಕರಿಕೆ", "nausea", "nauseous"]),
    "burning urination": ("ಮೂತ್ರದಲ್ಲಿ ಉರಿ", ["ಮೂತ್ರದಲ್ಲಿ ಉರಿ", "ಮೂತ್ರ ಮಾಡುವಾಗ ಉರಿ", "ಉರಿ ಮೂತ್ರ", "ಮೂತ್ರ ಉರಿ", "burning urination", "burning while passing urine", "burning during urination", "burning micturition", "urine alli uri", "mootra uri", "urine burning", "ಮೂತ್ರ ಮಾಡುವಾಗ ತುಂಬಾ ಉರಿ", "ಮೂತ್ರ ಮಾಡುವಾಗ burning", "burning while urinating"]),
    "body ache": ("ಮೈ ಕೈ ನೋವು", ["ಮೈ ಕೈ ನೋವು", "ಮೈಕೈ ನೋವು", "ಮೈ ನೋವು", "ಮೈಕೈನೋವು", "body ache", "body pain", "body aches", "mai kai novu", "maikai novu", "mai novu"]),
    "chest pain": ("ಎದೆ ನೋವು", ["ಎದೆ ನೋವು", "ಎದೆನೋವು", "chest pain", "ede novu", "edenovu"]),
    "breathlessness": ("ಉಸಿರಾಟದ ತೊಂದರೆ", ["ಉಸಿರಾಟದ ತೊಂದರೆ", "ಉಸಿರಾಡಲು ಕಷ್ಟ", "ಉಸಿರು ಕಟ್ಟ", "ಉಸಿರಾಟ ಕಷ್ಟ", "ಉಸಿರಾಟಕ್ಕೆ ತೊಂದರೆ", "ಉಸಿರಾಟಕ್ಕೆ ಕಷ್ಟ", "ಉಸಿರಾಟದಲ್ಲಿ ತೊಂದರೆ", "breathless", "breathlessness", "difficulty breathing", "shortness of breath", "ದಮ್ಮು", "dammu", "breathless when"]),
    "rash": ("ದದ್ದು", ["ದದ್ದು", "ದದ್ದ", "rash", "daddu", "ಗುಳ್ಳೆ", "gulle", "rashes"]),
    "itching": ("ತುರಿಕೆ", ["ತುರಿಕೆ", "itching", "itchy", "turike"]),
    "chills": ("ಚಳಿ / ನಡುಕ", ["ಚಳಿ ಜ್ವರ", "ಚಳಿ ಆಗ", "ನಡುಕ", "chills", "shivering", "ಚಳಿ", "chali", "nadugutte", "ನಡುಗುತ್ತೆ"]),
    "loss of appetite": ("ಹಸಿವು ಕಡಿಮೆ", ["ಹಸಿವು ಕಡಿಮೆ", "ಹಸಿವೇ ಆಗ", "loss of appetite", "poor appetite", "not feeling hungry", "appetite has reduced", "appetite is reduced", "appetite reduced", "reduced appetite", "less appetite", "don't feel like eating", "do not feel like eating", "ಊಟ ಸೇರುತ್ತಿಲ್ಲ", "ಊಟ ಸೇರ್ತಿಲ್ಲ", "hasivu illa", "ಹಸಿವಿಲ್ಲ", "ಹಸಿವೇ ಇಲ್ಲ", "not eating", "ಊಟ ಸರಿಯಾಗಿ ಮಾಡ್ತಿಲ್ಲ", "ಊಟ ಮಾಡ್ತಿಲ್ಲ", "ಊಟ ಮಾಡುತ್ತಿಲ್ಲ"]),
    "swelling": ("ಊತ", ["ಊತ", "swelling", "swollen", "ಊದಿಕೊಂಡ", "ಬಾವು", "ಊತ ಇದೆ"]),
    "wound / pus": ("ಗಾಯ / ಕೀವು", ["ಕೀವು", "ಗಾಯ", "pus", "wound"]),
    "joint pain": ("ಕೀಲು ನೋವು", ["ಕೀಲು ನೋವು", "ಮೊಳಕಾಲು ನೋವು", "ಮಂಡಿ ನೋವು", "joint pain", "knee pain", "keelu novu", "keelugalu", "ಕೀಲುಗಳು"]),
    "back pain": ("ಬೆನ್ನು ನೋವು", ["ಬೆನ್ನು ನೋವು", "ಬೆನ್ನುನೋವು", "back pain", "bennu novu", "ಬೆನ್ನು ನೋವು ಬೇರೆ"]),
    "ear pain": ("ಕಿವಿ ನೋವು", ["ಕಿವಿ ನೋವು", "ಕಿವಿನೋವು", "ear pain", "earache", "kivi novu", "kivinovu"]),
    "sleep problem": ("ನಿದ್ರೆ ಸಮಸ್ಯೆ", ["ನಿದ್ರೆ ಸರಿಯಾಗಿಲ್ಲ", "ನಿದ್ರೆ ಬರ್ತಿಲ್ಲ", "ನಿದ್ರೆ ಬರುತ್ತಿಲ್ಲ", "can't sleep", "cannot sleep", "poor sleep", "not sleeping"]),
}

# words whose own text contains a negation ("ನಿದ್ರೆ ಸರಿಯಾಗಿಲ್ಲ" = "sleep is not proper"):
# negation detection must not cancel these.
NEGATION_IMMUNE_TERMS = {"sleep problem"}

SEVERITY_CUES = {
    "very": ["ತುಂಬಾ", "ತುಂಬ", "ಬಹಳ", "very", "really"],
    "severe": ["ತೀವ್ರ", "ಸಿಕ್ಕಾಪಟ್ಟೆ", "ಅಸಹನೀಯ", "severe", "unbearable", "terrible", "worst"],
    "mild": ["ಸ್ವಲ್ಪ", "ಸಣ್ಣ", "mild", "slight", "a little", "a bit", "little"],
    "increasing": ["ಜಾಸ್ತಿ ಆಗ್ತಿದೆ", "ಹೆಚ್ಚಾಗ್ತಿದೆ", "getting worse", "worsening", "increasing"],
}

# ------------------------------------------------------------------ medical history
CONDITIONS: dict[str, tuple[str, list[str]]] = {
    "diabetes": ("ಮಧುಮೇಹ / ಸಕ್ಕರೆ ಕಾಯಿಲೆ", ["ಸಕ್ಕರೆ ಕಾಯಿಲೆ", "ಮಧುಮೇಹ", "ಡಯಾಬಿಟಿಸ್", "ಶುಗರ್", "diabetes", "diabetic", "sugar disease", "sugar problem", "sakkare kaayile", "sugar ide", "shugar", "sugar"]),
    "hypertension": ("ರಕ್ತದೊತ್ತಡ", ["ರಕ್ತದೊತ್ತಡ", "ಬಿಪಿ", "ಬಿ.ಪಿ", "hypertension", "high bp", "blood pressure", "bp problem", "bp", "bp ide"]),
    "asthma": ("ಅಸ್ತಮಾ", ["ಅಸ್ತಮಾ", "ಆಸ್ತಮಾ", "ಅಸ್ತಮ", "asthma", "wheezing"]),
    "tuberculosis": ("ಕ್ಷಯ (ಟಿಬಿ)", ["ಕ್ಷಯ", "ಟಿಬಿ", "ಟಿ.ಬಿ", "tuberculosis", "tb"]),
    "thyroid disorder": ("ಥೈರಾಯ್ಡ್", ["ಥೈರಾಯ್ಡ್", "thyroid"]),
    "heart disease": ("ಹೃದಯ ಕಾಯಿಲೆ", ["ಹೃದಯ ಕಾಯಿಲೆ", "ಹಾರ್ಟ್ ಪ್ರಾಬ್ಲಂ", "heart disease", "heart problem", "heart attack", "ಹಾರ್ಟ್ ಅಟ್ಯಾಕ್"]),
    "kidney disease": ("ಕಿಡ್ನಿ ಸಮಸ್ಯೆ", ["ಕಿಡ್ನಿ ಸಮಸ್ಯೆ", "ಕಿಡ್ನಿ ತೊಂದರೆ", "ಮೂತ್ರಪಿಂಡ", "kidney disease", "kidney problem"]),
    "anaemia": ("ರಕ್ತಹೀನತೆ", ["ರಕ್ತಹೀನತೆ", "ಅನೀಮಿಯಾ", "anemia", "anaemia", "hb ಕಡಿಮೆ", "low hb", "hb is low", "hemoglobin is low", "ರಕ್ತ ಕಡಿಮೆ"]),
    "pregnancy": ("ಗರ್ಭಧಾರಣೆ", ["ಗರ್ಭಿಣಿ", "ಗರ್ಭ ", "pregnant", "pregnancy"]),
    "typhoid": ("ಟೈಫಾಯಿಡ್", ["ಟೈಫಾಯಿಡ್", "typhoid"]),
    "malaria": ("ಮಲೇರಿಯಾ", ["ಮಲೇರಿಯಾ", "malaria"]),
    "dengue": ("ಡೆಂಗ್ಯೂ", ["ಡೆಂಗ್ಯೂ", "dengue"]),
    "urinary tract infection": ("ಮೂತ್ರದ ಸೋಂಕು", ["ಮೂತ್ರದ ಸೋಂಕು", "ಯುಟಿಐ", "urinary infection", "uti"]),
    "pneumonia": ("ನ್ಯುಮೋನಿಯಾ", ["ನ್ಯುಮೋನಿಯಾ", "pneumonia"]),
}


HOSPITAL_TERMS = [
    "ಆಸ್ಪತ್ರೆ", "ಕ್ಲಿನಿಕ್", "ಆರೋಗ್ಯ ಕೇಂದ್ರ", "ಪಿಎಚ್ಸಿ", "ಪಿ.ಎಚ್.ಸಿ", "ಡಾಕ್ಟರ್ ಹತ್ರ", "ವೈದ್ಯರ ಬಳಿ",
    "hospital", "clinic", "phc", "health centre", "health center", "chc",
    # bare "doctor" is not a visit ("the doctor prescribed ..."), so only visit phrasings are listed
    "went to the doctor", "went to a doctor", "saw the doctor", "saw a doctor", "visited the doctor", "visited a doctor", "consulted a doctor", "consulted the doctor",
]
PAST_CUES = [
    "ಹೋಗಿದ್ದೆ", "ಹೋಗಿದ್ದೆವು", "ಹೋಗಿದ್ದೆನೆ", "ಹೋಗಿದ್ದೇನೆ", "ತೋರಿಸಿದ್ದೆ", "ತೋರಿಸಿದ್ದೆವು", "ಮೊದಲು", "ಹಿಂದೆ", "ಕಳೆದ", "ಅಡ್ಮಿಟ್",
    "went", "visited", "admitted", "last week", "last month", "earlier", "before", "previously", "ago", "had been",
]

# ------------------------------------------------------------------ antibiotics
# canonical generic -> (kannada display, class, [terms: generic spellings + common Indian brand names])
ANTIBIOTICS: dict[str, tuple[str, str, list[str]]] = {
    "amoxicillin": ("ಅಮೋಕ್ಸಿಸಿಲಿನ್", "penicillin", ["amoxicillin", "amoxycillin", "amoxil", "novamox", "mox 500", "ಅಮೋಕ್ಸಿಸಿಲಿನ್", "ಅಮಾಕ್ಸಿಸಿಲಿನ್", "ಅಮೋಕ್ಸಿಲಿನ್", "ಅಮೋಕ್ಸಿ", "amoxicilin", "amoxcillin", "amoxycilin", "amoxy", "amoxi", "almox", "wymox", "mox", "ಅಮಾಕ್ಸಿ", "ಅಮಾಕ್ಸಿಲಿನ್"]),
    "amoxicillin-clavulanate": ("ಅಮೋಕ್ಸಿಸಿಲಿನ್-ಕ್ಲಾವುಲನೇಟ್", "penicillin", ["amoxicillin-clavulanate", "co-amoxiclav", "amoxyclav", "augmentin", "clavulanate", "ಆಗ್ಮೆಂಟಿನ್", "ಆಗ್ಮೆಂಟಿನ", "moxclav", "mox-clav", "clavam", "moxikind-cv", "moxikind cv", "augmentin duo", "ಮಾಕ್ಸ್‌ಕ್ಲಾವ್", "ಮಾಕ್ಸ್ಕ್ಲಾವ್", "ಕ್ಲಾವಮ್"]),
    "ampicillin": ("ಆಂಪಿಸಿಲಿನ್", "penicillin", ["ampicillin", "ಆಂಪಿಸಿಲಿನ್"]),
    "penicillin": ("ಪೆನಿಸಿಲಿನ್", "penicillin", ["penicillin", "ಪೆನಿಸಿಲಿನ್", "ಪೆನ್ಸಿಲಿನ್", "pencillin"]),
    "cloxacillin": ("ಕ್ಲೋಕ್ಸಾಸಿಲಿನ್", "penicillin", ["cloxacillin", "ಕ್ಲೋಕ್ಸಾಸಿಲಿನ್"]),
    "azithromycin": ("ಅಜಿತ್ರೊಮೈಸಿನ್", "macrolide", ["azithromycin", "azithral", "azee", "zithromax", "ಅಜಿತ್ರೊಮೈಸಿನ್", "ಅಜಿತ್ರೋಮೈಸಿನ್", "ಅಜಿತ್ರೋಮಿಸಿನ್", "ಅಜಿಥ್ರೊಮೈಸಿನ್", "ಅಜಿಥ್ರೋಮೈಸಿನ್", "azithromicin", "azitromycin", "azithromysin", "azithro", "aziwok", "azibact", "zady", "ಅಜಿತ್ರಾಲ್", "ಅಜಿಥ್ರಾಲ್", "ಅಜಿತ್ರೊ", "ಅಜಿತ್ರೋ", "ಅಜೀ "]),
    "clarithromycin": ("ಕ್ಲಾರಿತ್ರೊಮೈಸಿನ್", "macrolide", ["clarithromycin", "ಕ್ಲಾರಿತ್ರೊಮೈಸಿನ್", "claribid", "ಕ್ಲಾರಿಬಿಡ್"]),
    "erythromycin": ("ಎರಿತ್ರೊಮೈಸಿನ್", "macrolide", ["erythromycin", "ಎರಿತ್ರೊಮೈಸಿನ್"]),
    "ciprofloxacin": ("ಸಿಪ್ರೊಫ್ಲೋಕ್ಸಾಸಿನ್", "fluoroquinolone", ["ciprofloxacin", "cipro", "ciplox", "cifran", "ಸಿಪ್ರೊಫ್ಲೋಕ್ಸಾಸಿನ್", "ಸಿಪ್ರೋಫ್ಲಾಕ್ಸಾಸಿನ್", "ಸಿಪ್ಲಾಕ್ಸ್", "ciprofloxin", "ciprobid", "ಸಿಪ್ರೋ", "ಸಿಪ್ರೊ", "ಸಿಪ್ಲೋಕ್ಸ್"]),
    "norfloxacin": ("ನಾರ್ಫ್ಲಾಕ್ಸಾಸಿನ್", "fluoroquinolone", ["norfloxacin", "norflox", "ನಾರ್ಫ್ಲಾಕ್ಸಾಸಿನ್", "ನಾರ್ಫ್ಲಾಕ್ಸ್", "norbactin", "ನಾರ್ಬ್ಯಾಕ್ಟಿನ್"]),
    "ofloxacin": ("ಒಫ್ಲಾಕ್ಸಾಸಿನ್", "fluoroquinolone", ["ofloxacin", "oflox", "ಒಫ್ಲಾಕ್ಸಾಸಿನ್", "zanocin", "ಝನೋಸಿನ್", "ಆಫ್ಲಾಕ್ಸ್"]),
    "levofloxacin": ("ಲೆವೊಫ್ಲಾಕ್ಸಾಸಿನ್", "fluoroquinolone", ["levofloxacin", "levaquin", "ಲೆವೊಫ್ಲಾಕ್ಸಾಸಿನ್", "levoflox", "glevo", "levomac", "ಲೆವೊಫ್ಲಾಕ್ಸ್"]),
    "doxycycline": ("ಡಾಕ್ಸಿಸೈಕ್ಲಿನ್", "tetracycline", ["doxycycline", "doxy 100", "ಡಾಕ್ಸಿಸೈಕ್ಲಿನ್", "ಡಾಕ್ಸಿಸೈಕ್ಲೀನ್", "doxy", "doxt", "doxicycline", "ಡಾಕ್ಸಿ"]),
    "tetracycline": ("ಟೆಟ್ರಾಸೈಕ್ಲಿನ್", "tetracycline", ["tetracycline", "ಟೆಟ್ರಾಸೈಕ್ಲಿನ್"]),
    "cefixime": ("ಸೆಫಿಕ್ಸಿಮ್", "cephalosporin", ["cefixime", "taxim-o", "taxim o", "zifi", "ಸೆಫಿಕ್ಸಿಮ್", "mahacef", "cefix", "ಟ್ಯಾಕ್ಸಿಮ್", "ಝಿಫಿ", "ಜಿಫಿ", "ಸೆಫಿಕ್ಸ್"]),
    "cefuroxime": ("ಸೆಫುರಾಕ್ಸಿಮ್", "cephalosporin", ["cefuroxime", "ಸೆಫುರಾಕ್ಸಿಮ್", "ceftum", "zocef", "ಸೆಫ್ಟಮ್"]),
    "cefpodoxime": ("ಸೆಫ್ಪೊಡಾಕ್ಸಿಮ್", "cephalosporin", ["cefpodoxime", "ಸೆಫ್ಪೊಡಾಕ್ಸಿಮ್", "cepodem", "ಸೆಪೊಡೆಮ್"]),
    "cephalexin": ("ಸೆಫಾಲೆಕ್ಸಿನ್", "cephalosporin", ["cephalexin", "cefalexin", "ಸೆಫಾಲೆಕ್ಸಿನ್", "phexin", "sporidex", "ಫೆಕ್ಸಿನ್"]),
    "ceftriaxone": ("ಸೆಫ್ಟ್ರಿಯಾಕ್ಸೋನ್", "cephalosporin", ["ceftriaxone", "monocef", "ಸೆಫ್ಟ್ರಿಯಾಕ್ಸೋನ್", "ಮೋನೋಸೆಫ್", "ಮೊನೊಸೆಫ್"]),
    "metronidazole": ("ಮೆಟ್ರೋನಿಡಜೋಲ್", "nitroimidazole", ["metronidazole", "metrogyl", "flagyl", "ಮೆಟ್ರೋನಿಡಜೋಲ್", "ಮೆಟ್ರೋಜಿಲ್", "ಫ್ಲಾಜಿಲ್"]),
    "cotrimoxazole": ("ಕೋಟ್ರಿಮೋಕ್ಸಜೋಲ್", "sulfonamide", ["cotrimoxazole", "co-trimoxazole", "septran", "bactrim", "ಕೋಟ್ರಿಮೋಕ್ಸಜೋಲ್", "ಸೆಪ್ಟ್ರಾನ್", "ಬ್ಯಾಕ್ಟ್ರಿಮ್"]),
    "nitrofurantoin": ("ನೈಟ್ರೊಫ್ಯುರಾಂಟೊಯಿನ್", "nitrofuran", ["nitrofurantoin", "ನೈಟ್ರೊಫ್ಯುರಾಂಟೊಯಿನ್", "niftran", "martifur", "furadantin", "ನಿಫ್ಟ್ರಾನ್"]),
    "clindamycin": ("ಕ್ಲಿಂಡಾಮೈಸಿನ್", "lincosamide", ["clindamycin", "ಕ್ಲಿಂಡಾಮೈಸಿನ್", "dalacin", "ಡಾಲಾಸಿನ್"]),
    "gentamicin": ("ಜೆಂಟಾಮೈಸಿನ್", "aminoglycoside", ["gentamicin", "gentamycin", "ಜೆಂಟಾಮೈಸಿನ್"]),
    "amikacin": ("ಅಮಿಕಾಸಿನ್", "aminoglycoside", ["amikacin", "ಅಮಿಕಾಸಿನ್"]),
    "roxithromycin": ("ರಾಕ್ಸಿಥ್ರೊಮೈಸಿನ್", "macrolide", ["roxithromycin", "roxid", "ರಾಕ್ಸಿಥ್ರೊಮೈಸಿನ್", "ರಾಕ್ಸಿಡ್"]),
    "cefadroxil": ("ಸೆಫಡ್ರಾಕ್ಸಿಲ್", "cephalosporin", ["cefadroxil", "droxyl", "odoxil", "ಸೆಫಡ್ರಾಕ್ಸಿಲ್"]),
    "tinidazole": ("ಟಿನಿಡಜೋಲ್", "nitroimidazole", ["tinidazole", "tiniba", "ಟಿನಿಡಜೋಲ್"]),
    "linezolid": ("ಲೈನ್ಜೋಲಿಡ್", "oxazolidinone", ["linezolid", "ಲೈನ್ಜೋಲಿಡ್", "linospan", "lizolid"]),
}

# the word "antibiotic" itself, without a drug name
GENERIC_ANTIBIOTIC_TERMS = [
    "antibiotic", "antibiotics", "anti-biotic", "anti biotic", "antibacterial",
    "ಆಂಟಿಬಯೋಟಿಕ್", "ಆ್ಯಂಟಿಬಯೋಟಿಕ್", "ಆಂಟಿಬಯಾಟಿಕ್", "ಆ್ಯಂಟಿಬಯಾಟಿಕ್", "ಆಂಟಿ ಬಯೋಟಿಕ್", "ಆ್ಯಂಟಿ ಬಯೋಟಿಕ್", "ಪ್ರತಿಜೀವಕ", "antibiotic maatre", "antibayotic", "antibiyotic"]

# ------------------------------------------------------------------ other medicines
OTHER_MEDICINES: dict[str, tuple[str, list[str]]] = {
    "paracetamol": ("ಪ್ಯಾರಸಿಟಮಾಲ್", ["paracetamol", "crocin", "dolo", "calpol", "ಪ್ಯಾರಸಿಟಮಾಲ್", "ಪ್ಯಾರಾಸಿಟಮಾಲ್", "ಕ್ರೋಸಿನ್", "ಡೋಲೋ"]),
    "ibuprofen": ("ಐಬುಪ್ರೊಫೇನ್", ["ibuprofen", "brufen", "ಐಬುಪ್ರೊಫೇನ್"]),
    "cetirizine": ("ಸೆಟಿರಿಜಿನ್", ["cetirizine", "ಸೆಟಿರಿಜಿನ್"]),
    "ORS": ("ಒ.ಆರ್.ಎಸ್", ["ors", "oral rehydration", "ಒಆರ್ಎಸ್", "ಒ.ಆರ್.ಎಸ್"]),
    "iron / folic acid tablets": ("ಕಬ್ಬಿಣ / ಫೋಲಿಕ್ ಆಸಿಡ್", ["iron tablet", "iron folic", "ifa", "folic acid", "ಐರನ್ ಮಾತ್ರೆ", "ಫೋಲಿಕ್"]),
    "metformin": ("ಮೆಟ್ಫಾರ್ಮಿನ್", ["metformin", "ಮೆಟ್ಫಾರ್ಮಿನ್"]),
    "amlodipine": ("ಅಮ್ಲೋಡಿಪೈನ್", ["amlodipine", "ಅಮ್ಲೋಡಿಪೈನ್"]),
    "insulin": ("ಇನ್ಸುಲಿನ್", ["insulin", "ಇನ್ಸುಲಿನ್"]),
    "cough syrup": ("ಕೆಮ್ಮಿನ ಸಿರಪ್", ["cough syrup", "ಕೆಮ್ಮಿನ ಸಿರಪ್", "ಕೆಮ್ಮಿನ ಔಷಧಿ"]),
}
# unnamed medicine words: medicine mentioned, name Not mentioned
GENERIC_MEDICINE_TERMS = ["ಮಾತ್ರೆ", "ಔಷಧಿ", "ಔಷಧ", "ಗುಳಿಗೆ", "ಇಂಜೆಕ್ಷನ್", "ಸಿರಪ್", "tablet", "tablets", "medicine", "medicines", "capsule", "injection", "syrup", "pills", "maatre", "matre", "aushadhi", "oushadhi", "gulige"]

# ------------------------------------------------------------------ allergy
ALLERGY_TERMS = ["ಅಲರ್ಜಿ", "allergy", "allergic", "allergies", "ರಿಯಾಕ್ಷನ್", "reaction"]

# ------------------------------------------------------------------ patient info
FEMALE_SELF = ["ನಾನು ಮಹಿಳೆ", "ನಾನು ಹೆಣ್ಣು", "i am a woman", "i'm a woman", "i am female", "i'm female", "female patient"]
MALE_SELF = ["ನಾನು ಪುರುಷ", "ನಾನು ಗಂಡು", "i am a man", "i'm a man", "i am male", "i'm male", "male patient"]

# ------------------------------------------------------------------ medication detail cues
INTAKE_VERBS = ["ತಗೊ", "ತಗೋ", "ತೆಗೆದುಕೊ", "ತೆಗೆದ್ಕೊ", "ತೆಗೆದು ಕೊ", "ನುಂಗ", "ಕೊಟ್ಟ", "ಕೊಟ್ರು", "ಬರೆದು", "took", "take", "taking", "taken", "given", "gave", "prescribed", "prescribe",
                "finished", "stopped", "continued", "had them", "had it", "used", "tagonde", "tagondidini", "tagondidde", "tagondu", "tagolta", "tagothini", "tegedukonde", "kotte", "kottru", "kotru", "kottidru", "bardu kottru", "bardkottru"]
MED_REFERENTS = ["ಮಾತ್ರೆ", "ಔಷಧಿ", "ಔಷಧ", "ಗುಳಿಗೆ", "ಅದನ್ನು", "ಅವನ್ನು", "them", "it ", "tablet", "medicine", "course", "capsule", "maatre", "matre", "aushadhi", "oushadhi", "gulige"]

PRESCRIBED_CUES = ["doctor gave", "doctor prescribed", "prescribed", "prescription", "clinic gave", "hospital gave", "doctor advised", "doctor told me to take", "given by the doctor",
                   "ಡಾಕ್ಟರ್ ಕೊಟ್ಟ", "ಡಾಕ್ಟರ್ ಬರೆದು", "ಡಾಕ್ಟರ್ ಕೊಟ್ರು", "ವೈದ್ಯರು ಕೊಟ್ಟ", "ವೈದ್ಯರು ಬರೆದು", "ಚೀಟಿ", "ಪ್ರಿಸ್ಕ್ರಿಪ್ಶನ್", "ಕ್ಲಿನಿಕ್ನಲ್ಲಿ ಕೊಟ್ಟ", "ಆಸ್ಪತ್ರೆಯಲ್ಲಿ ಕೊಟ್ಟ", "ಡಾಕ್ಟರ್ ಕೊಟ್ಟರು", "ವೈದ್ಯರು ಕೊಟ್ಟರು", "ಡಾಕ್ಟರ್ ಹೇಳಿ", "doctor kottru", "doctor kotru", "doctor bardu kottru", "doctor bardkottru", "doctor heliddaru", "chiti kottru"]
# "<doctor> ... gave / prescribed" phrased freely (Kannada verbs are clause-final)
PRESCRIBED_RE = (r"(ಡಾಕ್ಟರ್|ಡಾಕ್ಟ್ರು|ವೈದ್ಯರು|ವೈದ್ಯೆ|doctor|dr\.?|dentist|physician|\bphc\b|health cent(?:re|er)|hospital|clinic)[^.?!]{0,60}"
                 r"(ಕೊಟ್ಟರು|ಕೊಟ್ರು|ಕೊಟ್ಟಿದ್ದಾರೆ|ಬರೆದುಕೊಟ್ಟ|ಬರೆದುಕೊಟ್ರು|ಬರೆದಿದ್ದಾರೆ|prescribe|gave|advised|\bkott(?:ru|aru|iddaru)\b|\bkotru\b|\bbard(?:u)? ?kott\w*|\bheliddaru\b)")
SELF_MED_CUES = ["medical shop", "medical store", "pharmacy", "chemist", "on my own", "by myself", "without prescription", "without a prescription", "left over", "leftover", "neighbour gave", "neighbor gave", "friend gave",
                 "ಮೆಡಿಕಲ್ ಶಾಪ್", "ಮೆಡಿಕಲ್ನಲ್ಲಿ", "ಮೆಡಿಕಲ್ ಸ್ಟೋರ್", "ಅಂಗಡಿಯಲ್ಲಿ", "ನಾನೇ ತಗೊಂ", "ನಾನೇ ತೆಗೆದುಕೊಂ", "ಚೀಟಿ ಇಲ್ಲದೆ", "ಉಳಿದಿದ್ದ", "ಮನೇಲಿ ಇದ್ದ", "ಮನೆಯಲ್ಲಿ ಇದ್ದ", "ನೆರೆಮನೆ", "ಫ್ರೆಂಡ್ ಕೊಟ್ಟ", "medical alli", "medical inda", "angadi inda", "naane tagonde", "chiti illade", "ulididda", "maneli idda", "maneyalli idda"]
CURRENT_CUES = ["i take", "i am taking", "i'm taking", "still taking", "currently taking", "am on", "taking it now", "taking them now", "continuing", "still on", "still using",
                "ತಗೊಳ್ತಾ ಇದ್ದೇನೆ", "ತಗೊಳ್ತಾ ಇದ್ದೀನಿ", "ತಗೊಳ್ತಿದ್ದೇನೆ", "ತಗೊಳ್ತಿದ್ದೀನಿ", "ತೆಗೆದುಕೊಳ್ಳುತ್ತಿದ್ದೇನೆ", "ತೆಗೆದುಕೊಳ್ತಾ ಇದ್ದೇನೆ", "ತೆಗೆದುಕೊಳ್ತಿದ್ದೀನಿ", "ತೆಗೆದುಕೊಳ್ತಿದ್ದೇನೆ", "ತೆಗೆದುಕೊಳ್ತಾ ಇದ್ದೀನಿ", "ತೆಗೆದುಕೊಳ್ಳುತ್ತಿದ್ದೀನಿ", "ತೆಗೆದುಕೊಳ್ತಾ ಇದೀನಿ", "ತಗೊಳ್ತಾ ಇದೀನಿ", "ಈಗಲೂ ತಗೊ", "ಈಗಲೂ ತೆಗೆದುಕೊ", "ಇನ್ನೂ ತಗೊ", "ಈಗ ತಗೊ", "ಮುಂದುವರಿಸ", "tagolta iddini", "tagolta iddene", "tagothiddini", "innu tagolta", "eeglu tagolta"]
COMPLETED_CUES = ["finished the course", "finished the whole course", "finished all", "completed the course", "completed the whole course", "finished it all",
                  "finished them all", "completed all", "ಕೋರ್ಸ್ ಮುಗಿಸಿ", "ಪೂರ್ತಿ ತಗೊಂಡೆ", "ಪೂರ್ತಿ ತೆಗೆದುಕೊಂಡೆ", "ಪೂರ್ತಿ ಮುಗಿಸಿ", "ಮುಗಿಸಿದ್ದೇನೆ", "ಮುಗಿಸಿದೆ", "course mugiside", "poorti tagonde", "full course tagonde"]
STOPPED_CUES = ["stopped", "stop taking", "quit", "gave up", "discontinued", "did not finish", "didn't finish", "not finished", "left it", "skipped",
                "ನಿಲ್ಲಿಸಿ", "ನಿಲ್ಸಿ", "ಬಿಟ್ಟೆ", "ಬಿಟ್ಟು ಬಿಟ್ಟೆ", "ಬಿಟ್ಟುಬಿಟ್ಟೆ", "ತಗೊಳ್ಳೋದು ಬಿಟ್ಟ", "ಮುಗಿಸಲಿಲ್ಲ", "nilsde", "nillisde", "nilsbitte", "nillisbitte", "bittbitte", "bittubitte"]
NOT_TAKEN_CUES = ["did not take", "didn't take", "never took", "not taking", "haven't taken", "ತಗೊಳ್ಳಲಿಲ್ಲ", "ತಗೊಂಡಿಲ್ಲ", "ತೆಗೆದುಕೊಂಡಿಲ್ಲ", "ತೆಗೆದುಕೊಳ್ಳಲಿಲ್ಲ", "ತಗೊಳ್ತಿಲ್ಲ", "tagondilla", "tagolilla", "tagolalilla"]
REASON_CUES = ["because", "since i", "as i ", "so i", "felt better", "feeling better", "got better", "side effect", "vomit", "too expensive", "ran out", "forgot",
               "ಯಾಕಂದ್ರೆ", "ಯಾಕೆಂದರೆ", "ಕಾರಣ", "ಕಡಿಮೆ ಆಯ್ತು", "ಕಡಿಮೆಯಾಯ್ತು", "ಗುಣ ಆಯ್ತು", "ಸರಿ ಆಯ್ತು", "ಹುಷಾರಾದೆ", "ಹುಷಾರಾಯ್ತು", "ಹುಷಾರ್ ಆದೆ", "ಮುಗಿದು", "ಸೈಡ್ ಎಫೆಕ್ಟ್", "ವಾಂತಿ ಆಯ್ತು", "kadime aaytu", "kadime aaytu", "gunaa aaytu", "sari aaytu", "hushaar aade"]

DOSE_RE = r"(\d+(?:\.\d+)?|ಐನೂರು|ಇನ್ನೂರೈವತ್ತು|ಇನ್ನೂರು|ಮುನ್ನೂರು|ನಾನೂರು|ಆರುನೂರಿಪ್ಪತ್ತೈದು|ನೂರು)\s*(mg|mcg|ml|gm|g|ಮಿಗ್ರಾಂ|ಮಿ\.ಗ್ರಾಂ|ಎಂಜಿ|ಮಿಲಿ)(?![\w\u0C80-\u0CFF])"
FREQ_PATTERNS = [
    r"\b[0-3]\s*-\s*[0-3]\s*-\s*[0-3](?:\s*-\s*[0-3])?\b",
    r"\b(?:once|twice|thrice)\s+(?:a|per|in a)\s+day\b",
    r"\b(?:once|twice|thrice)\s+daily\b",
    r"\b\d+\s+times\s+(?:a|per|in a)\s+day\b",
    r"\b(?:once|twice|thrice|one|two|three|four|five)\s+times?\s+(?:a|per|in a|each|every)\s+day\b",
    r"\b(?:two|three|four|\d+)\s+times\s+daily\b",
    r"\bevery\s+\d+\s+hours?\b",
    r"\b(?:one|1)\s+(?:tablet\s+|pill\s+|capsule\s+)?(?:each|every|a|per)\s+day\b",
    r"\b(?:od|bd|bid|tds|tid|qid|hs)\b",
    r"\b(?:morning and (?:night|evening)|morning and night)\b",
    r"\b(?:one (?:tablet |pill )?in the )?morning and (?:one |1 )?(?:at |in the )?(?:night|evening)\b",
    r"ದಿನಕ್ಕೆ\s*(?:\d+|ಒಂದು|ಎರಡು|ಮೂರು|ನಾಲ್ಕು)\s*(?:ಬಾರಿ|ಸಲ|ಹೊತ್ತು|ಟೈಮ್)",
    r"(?:ಒಂದು|ಎರಡು|ಮೂರು)\s*ಹೊತ್ತು",
    r"ಬೆಳಿಗ್ಗೆ\s*(?:ಮತ್ತು|ಹಾಗೂ)\s*(?:ರಾತ್ರಿ|ಸಂಜೆ)",
    r"ಬೆಳಗ್ಗೆ\s*(?:ಮತ್ತು|ಹಾಗೂ)\s*(?:ರಾತ್ರಿ|ಸಂಜೆ)",
    r"ದಿನಾ\s*(?:ಒಂದು|ಎರಡು)\s*(?:ಮಾತ್ರೆ|ಬಾರಿ|ಸಲ)",
    # Roman-script Kannada: "dinakke eradu sala" (twice a day), "beligge mattu raatri" (morning and night)
    r"\bdina(?:kke|ke|a)?\s+(?:\d+|ondu|eradu|yeradu|mooru|moru|naalku|nalku)\s+(?:sala|saari|baari|bari|hottu|time)\b",
    r"\b(?:ondu|eradu|yeradu|mooru|moru)\s+hottu\b",
    r"\bbel(?:i|a)gg?e\s+(?:mattu|haagu|and)\s+(?:raatri|ratri|raatre|sanje)\b",
    # "ಬೆಳಿಗ್ಗೆ ಒಂದು, ರಾತ್ರಿ ಒಂದು" / "beligge ondu raatri ondu" (one in the morning, one at night) / "ದಿನಕ್ಕೆ ಒಂದು" / "one tablet daily"
    r"ಬೆಳ(?:ಿ)?ಗ್ಗೆ\s*ಒಂದು\s*,?\s*(?:ರಾತ್ರಿ|ಸಂಜೆ|ಮಧ್ಯಾಹ್ನ)\s*ಒಂದು",
    r"\bbel(?:i|a)gg?e\s+ondu\s*,?\s+(?:raatri|ratri|sanje)\s+ondu\b",
    r"ದಿನಕ್ಕೆ\s*(?:ಒಂದು|ಎರಡು|ಮೂರು)(?:\s*ಮಾತ್ರೆ)?(?=[\s.,]|$)",
    r"\b(?:one|1|two|2)\s+(?:tablet|capsule|pill|spoon)s?\s+(?:daily|a day|every day|each day)\b",
]

# ------------------------------------------------------------------ advice / follow-up cues (clinician turns)
ADVICE_CUES = [
    "ಕುಡಿ", "ತಗೊಳ್ಳಿ", "ತೆಗೆದುಕೊಳ್ಳಿ", "ತೆಗೆದ್ಕೊಳ್ಳಿ", "ಮಾಡಿ", "ಮಾಡ್ಕೊಳ್ಳಿ", "ಹೋಗಿ", "ತೋರಿಸಿ", "ವಿಶ್ರಾಂತಿ", "ಇಟ್ಟುಕೊಳ್ಳಿ",
    "ಇಟ್ಕೊಳ್ಳಿ", "ಮಾಡ್ಬೇಡಿ", "ಮಾಡಬೇಡಿ", "ಬೇಡಿ", "ಪರೀಕ್ಷಿಸಿಕೊಳ್ಳ", "ಪರಿಶೀಲಿಸ", "ತಿನ್ನಿ", "ತಿನ್ನಬೇಡಿ", "ಹಾಕಿಕೊಳ್ಳಿ", "ತೊಳೆದುಕೊಳ್ಳಿ", "ಕಟ್ಟಿಕೊಳ್ಳಿ", "ಮುಚ್ಚಿಕೊಳ್ಳಿ", "ಸ್ವಚ್ಛ", "ಬೇಕು", "ಬೇಕಾಗುತ್ತೆ",
    "should", "make sure", "drink", "eat ", "rest", "avoid", "take ", "wash", "keep ", "use ", "don't", "do not", "must", "advise", "recommend",
]
REFERRAL_CUES = ["ವೈದ್ಯಕೀಯ ಸಿಬ್ಬಂದಿ", "ವೈದ್ಯಕೀಯ ಸಹಾಯ", "ಆಸ್ಪತ್ರೆ", "ಆರೋಗ್ಯ ಕೇಂದ್ರ", "ಪಿಎಚ್ಸಿ", "ಪಿ.ಎಚ್.ಸಿ", "ಡಾಕ್ಟರ್ ಹತ್ರ", "ವೈದ್ಯರ ಬಳಿ", "ರೆಫರ್", "hospital", "phc", "health centre", "health center", "chc", "refer", "specialist", "doctor", "healthcare professional", "health professional", "health care professional", "health worker"]
REFERRAL_ACTION = ["ಪರೀಕ್ಷಿಸಿಕೊಳ್ಳ", "ಪರೀಕ್ಷೆ ಮಾಡಿಸಿಕೊಳ್ಳ", "ತೋರಿಸಿಕೊಳ್ಳ", "ಹೋಗಿ", "ತೋರಿಸಿ", "ಕಳುಹಿಸ", "ರೆಫರ್", "ಬೇಕು", "go ", "visit", "refer", "see ", "consult", "show ", "send", "contact", "review"]
FOLLOWUP_RE = (
    r"(ಮತ್ತೆ\s*(?:ಬನ್ನಿ|ಭೇಟಿ|ಬರ್ರಿ|ಬರಬೇಕು|ಬಂದು|ವಿಚಾರಿಸ|ಫೋನ್|ಕರೆ)|ಮತ್ತೆ ಬರ್ತೀನಿ|ಮತ್ತೆ ಭೇಟಿ|ಭೇಟಿಯಾಗೋಣ|ಅನುಸರಣೆ|ರಿಪೋರ್ಟ್ ಬಂದ ಮೇಲೆ|ರಿಪೋರ್ಟ್ ಬಂದ ನಂತರ|"
    r"(?:ದಿನ|ವಾರ|ತಿಂಗಳ)\w*\s*(?:ನಂತರ|ಆದ ಮೇಲೆ|ಮೇಲೆ).{0,25}(?:ಬನ್ನಿ|ಭೇಟಿ|ಬರ್ರಿ|ತೋರಿಸಿ)|"
    r"come back|follow[- ]?up|visit again|meet again|see you (?:again|in|after)|review after|return (?:if|in|after)|come again|check again|report[s]? (?:come|are ready|is ready))"
)
INVESTIGATION_CUES = ["ಟೆಸ್ಟ್", "ಪರೀಕ್ಷೆ", "ಸ್ಕ್ಯಾನ್", "ಎಕ್ಸ್-ರೇ", "ಎಕ್ಸ್ ರೇ", "ರಕ್ತ ಪರೀಕ್ಷೆ", "test", "scan", "x-ray", "xray", "blood test", "urine test", "sputum"]


# combination products: one brand, two antibiotics ("Norflox-TZ" = norfloxacin + tinidazole)
COMBINATIONS: dict[str, list[str]] = {
    "norflox-tz": ["norfloxacin", "tinidazole"], "norflox tz": ["norfloxacin", "tinidazole"],
    "ciplox-tz": ["ciprofloxacin", "tinidazole"], "ciplox tz": ["ciprofloxacin", "tinidazole"],
    "oflox-tz": ["ofloxacin", "tinidazole"],
}


def all_antibiotic_terms() -> dict[str, str]:
    """Map every lower-case term -> canonical generic name."""
    out: dict[str, str] = {}
    for canon, (_kn, _cls, terms) in ANTIBIOTICS.items():
        out[canon] = canon
        for t in terms:
            out[t.lower()] = canon
    return out


# ------------------------------------------------------------------ extra advice kinds
# "bring the prescription / medicine strips" and "go to emergency care if ..." are advice that a report must not lose
BRING_RE = (r"(?:strip|packet|ಸ್ಟ್ರಿಪ್|ಪ್ಯಾಕೆಟ್|ಪ್ಯಾಕ್)[^.?!]{0,40}(?:ತೆಗೆದುಕೊಂಡು ಹೋಗಿ|ತೆಗೆದುಕೊಂಡು ಬನ್ನಿ|ತನ್ನಿ|ಕೊಂಡೊಯ್ಯಿರಿ)"
            r"|(?:ತೆಗೆದುಕೊಂಡು ಹೋಗಿ|ತೆಗೆದುಕೊಂಡು ಬನ್ನಿ)[^.?!]{0,10}(?:strip|packet|ಸ್ಟ್ರಿಪ್|ಪ್ಯಾಕೆಟ್)"
            r"|\b(?:bring|carry|take along)\b[^.?!]{0,70}\b(?:prescription|strips?|packets?|packs?|medicines?|medications?|tablets?|reports?|records?|bottles?|cards?)\b"
            r"|ಚೀಟಿ[^.?!]{0,30}(?:ತನ್ನಿ|ತೆಗೆದುಕೊಂಡು ಬನ್ನಿ|ತೆಗೆದುಕೊಂಡು ಹೋಗಿ)|ಮಾತ್ರೆ ಪಟ್ಟಿ[^.?!]{0,30}(?:ತನ್ನಿ|ತೆಗೆದುಕೊಂಡು ಬನ್ನಿ|ತೆಗೆದುಕೊಂಡು ಹೋಗಿ)")
EMERGENCY_RE = r"\bemergency\b|\bambulance\b|\b108\b|\bcasualty\b|ತುರ್ತು|ಎಮರ್ಜೆನ್ಸಿ|ಆಂಬ್ಯುಲೆನ್ಸ್"
URGENT_RE = r"\b(?:promptly|urgent(?:ly)?|immediately|right away|as soon as possible|without delay|at once|today|soon)\b|ತಕ್ಷಣ|ಕೂಡಲೇ|ಇವತ್ತೇ|ಈಗಲೇ"
