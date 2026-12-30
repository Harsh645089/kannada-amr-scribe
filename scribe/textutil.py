"""Text normalisation, sentence splitting, number words, negation / question cues.

All matching in the project runs on *normalised* text (NFC, Kannada digits -> ASCII,
zero-width joiners removed, lower-cased). Evidence quotes shown to the user always
come from the *original* text, so every extracted value can be verified.
"""
from __future__ import annotations

import re
import unicodedata

NOT_MENTIONED = "Not mentioned"
NEEDS_VERIFICATION = "Needs verification"

_KN_DIGITS = str.maketrans("೦೧೨೩೪೫೬೭೮೯", "0123456789")
_ZW = dict.fromkeys(map(ord, "​‌‍⁠﻿"))


def normalize(text: str) -> str:
    """Normalise for matching only (never for display)."""
    text = unicodedata.normalize("NFC", text or "")
    text = text.translate(_ZW).translate(_KN_DIGITS)
    text = text.replace("’", "'").replace("‘", "'")
    return re.sub(r"[ \t]+", " ", text).lower()


def split_sentences(text: str) -> list[str]:
    """Split a turn into sentences. Keeps the terminating '?' so questions are detectable."""
    parts = re.split(r"(?<=[.?!।])\s+|\n+", text.strip())
    return [p.strip() for p in parts if p and p.strip()]


# ---------------------------------------------------------------- number words
KN_NUMBERS = {
    "ಒಂದು": 1, "ಒಂದ್": 1, "ಎರಡು": 2, "ಎರಡ್": 2, "ಮೂರು": 3, "ಮೂರ್": 3, "ನಾಲ್ಕು": 4,
    "ನಾಲ್ಕ್": 4, "ಐದು": 5, "ಅಯ್ದು": 5, "ಆರು": 6, "ಏಳು": 7, "ಎಂಟು": 8, "ಒಂಬತ್ತು": 9,
    "ಹತ್ತು": 10, "ಹನ್ನೆರಡು": 12, "ಹದಿನೈದು": 15, "ಇಪ್ಪತ್ತು": 20, "ಮೂವತ್ತು": 30,
}
EN_NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
KN_NUMBERS.update({"ನಲವತ್ತು": 40, "ಐವತ್ತು": 50, "ಅರವತ್ತು": 60, "ಎಪ್ಪತ್ತು": 70, "ಇಪ್ಪತ್ತೈದು": 25, "ಮೂವತ್ತೈದು": 35, "ಹದಿನಾರು": 16, "ಹದಿನೆಂಟು": 18})
# Roman-script Kannada number words (code-mixed speech typed in Latin script: "moru dina" = three days)
KN_ROMAN_NUMBERS = {"ondu": 1, "eradu": 2, "yeradu": 2, "mooru": 3, "moru": 3, "naalku": 4, "nalku": 4, "aidu": 5, "aaru": 6,
                    "elu": 7, "yelu": 7, "entu": 8, "ombattu": 9, "hattu": 10, "hadinaidu": 15, "ippattu": 20}
def _kn_compounds() -> dict:
    """Spoken Kannada tens+units: ಇಪ್ಪತ್ತೈದು, ಮೂವತ್ನಾಲ್ಕು / ಮೂವತ್ತನಾಲ್ಕು, ಅರವತ್ತೆರಡು ... and Roman 'aravattaidu'."""
    tens = {20: "ಇಪ್ಪತ್", 30: "ಮೂವತ್", 40: "ನಲವತ್", 50: "ಐವತ್", 60: "ಅರವತ್", 70: "ಎಪ್ಪತ್", 80: "ಎಂಬತ್", 90: "ತೊಂಬತ್"}
    units = {1: ["ತೊಂದು", "ತ್ತೊಂದು"], 2: ["ತೆರಡು", "ತ್ತೆರಡು"], 3: ["ಮೂರು", "ತ್ಮೂರು", "ತ್ತಮೂರು", "ತಮೂರು"], 4: ["ನಾಲ್ಕು", "ತ್ನಾಲ್ಕು", "ತ್ತನಾಲ್ಕು", "ತನಾಲ್ಕು"],
             5: ["ತೈದು", "ತ್ತೈದು"], 6: ["ತಾರು", "ತ್ತಾರು"], 7: ["ತೇಳು", "ತ್ತೇಳು"], 8: ["ತೆಂಟು", "ತ್ತೆಂಟು"], 9: ["ತೊಂಬತ್ತು", "ತ್ತೊಂಬತ್ತು"]}
    out = {}
    for t, stem in tens.items():
        for u, forms in units.items():
            for f in forms:
                w = stem + f if not f.startswith("ತ್") else stem[:-1] + f      # stem ends in ತ್ ; forms may repeat it
                out[w] = t + u
    rtens = {20: ["ippatt"], 30: ["moovatt", "muvatt", "movatt"], 40: ["nalavatt", "nalvatt"], 50: ["aivatt", "aivat"], 60: ["aravatt"],
             70: ["eppatt"], 80: ["embatt"], 90: ["tombatt"]}
    runits = {1: "ondu", 2: "eradu", 3: "mooru", 4: "naalku", 5: "aidu", 6: "aaru", 7: "elu", 8: "entu", 9: "ombattu"}
    rtens = [(t, st) for t, sts in rtens.items() for st in sts]
    for t, stem in rtens:
        out[stem + "u"] = t
        for u, w in runits.items():
            out[stem + w] = t + u
            out[stem + w.replace("oo", "o").replace("aa", "a")] = t + u
    out.update({"ನೂರು": 100, "ಇನ್ನೂರು": 200, "ಮುನ್ನೂರು": 300, "ನಾನೂರು": 400, "ಐನೂರು": 500, "ಆರುನೂರು": 600,
                "ಇನ್ನೂರೈವತ್ತು": 250, "ಆರುನೂರಿಪ್ಪತ್ತೈದು": 625, "ಸಾವಿರ": 1000, "ಎಪ್ಪತ್ತು": 70, "ಎಂಬತ್ತು": 80, "ತೊಂಬತ್ತು": 90,
                "nooru": 100, "innooru": 200, "ainooru": 500, "aivattu": 50, "aravattu": 60, "eppattu": 70, "nalavattu": 40, "moovattu": 30})
    return out


KN_COMPOUND_NUMBERS = _kn_compounds()
NUMBER_WORDS = {**KN_NUMBERS, **EN_NUMBERS, **KN_ROMAN_NUMBERS, **KN_COMPOUND_NUMBERS}
_TENS = "twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety"
_UNITS = "one|two|three|four|five|six|seven|eight|nine"
NUM_RE = r"(?:\d+(?:\.\d+)?|(?:" + _TENS + r")[ -](?:" + _UNITS + ")|" + "|".join(sorted(map(re.escape, NUMBER_WORDS), key=len, reverse=True)) + ")"


def num_value(token: str):
    token = token.strip().lower()
    if token in NUMBER_WORDS:
        return NUMBER_WORDS[token]
    parts = re.split(r"[ -]+", token)
    if len(parts) == 2 and parts[0] in NUMBER_WORDS and parts[1] in NUMBER_WORDS and NUMBER_WORDS[parts[0]] % 10 == 0 and NUMBER_WORDS[parts[1]] < 10:
        return NUMBER_WORDS[parts[0]] + NUMBER_WORDS[parts[1]]     # "thirty five" -> 35
    try:
        v = float(token)
        return int(v) if v.is_integer() else v
    except ValueError:
        return None


# ---------------------------------------------------------------- negation / question / yes-no
# NB: "ಇಲ್ಲಿ" (here) and "ಅಲ್ಲಿ" (there) must NOT count as negation; "ಇಲ್ಲಂದ್ರೆ" = "otherwise".
NEGATION_RE = re.compile(
    r"(ಇಲ್ಲ(?![ಿೀ]|ಂದ್ರೆ|ಂದರೆ)|ಿಲ್ಲ(?![ಿೀ]|ಂದ್ರೆ|ಂದರೆ)|ಇಲ್ವ|ಇಲ್ರಿ|ಅಲ್ಲ(?![ಿೀ])|"
    r"\b(no|not|never|without(?!\s+(?:a\s+|any\s+|the\s+)?(?:prescription|doctor|consult\w*|asking|telling))|none|nothing|neither|nor|denies|denied|cannot|can't|"
    r"don't|doesn't|didn't|haven't|hasn't|hadn't|isn't|aren't|wasn't|weren't|won't|illa|illri|illaa)\b|n't\b|\b[a-z]{2,}(?:dilla|lilla|silla|gilla|tilla|killa|rilla)\b)"
)
UNCERTAIN_RE = re.compile(
    r"(ಗೊತ್ತಿಲ್ಲ|ಗೊತ್ತಾಗ್ತಿಲ್ಲ|ನೆನಪಿಲ್ಲ|ಇರಬಹುದು|ಇರಬೇಕು|"
    r"\b(maybe|perhaps|not sure|unsure|don't know|do not know|don't remember|do not remember|can't remember|cannot remember|i think|might|probably|gottilla|gotilla|nenapilla|irabahudu|irbodu|not that i know(?: of)?|not that i'm aware(?: of)?|not that i am aware(?: of)?)\b)"
)
CONTRAST_RE = re.compile(r"(\bbut\b|\bonly\b|\bjust\b|\bhowever\b|\bexcept\b|\bbecause\b|ಆದರೆ|ಆದ್ರೆ|ಆದರೂ|ಆದ್ರೂ|ಬಿಟ್ಟು)")

QUESTION_RE = re.compile(
    r"(\?|ಇದೆಯಾ|ಇದೆಯೇ|ಇದ್ಯಾ|ಇದ್ಯ\b|ಇದ್ದೀರಾ|ಇದ್ದೀರ\b|ದ್ದೀರಾ|ತ್ತಾ\s*[,.]|ತ್ತಾ$|ಆಗ್ತಿದೆಯಾ|ಆಗುತ್ತಿದೆಯಾ|"
    r"ಏನು(?![\w\u0C80-\u0CFF])|ಯಾವಾಗ|ಎಷ್ಟು|ಯಾಕೆ|ಹೇಗೆ|ಯಾವ\b|"
    r"\b(do you|did you|have you|has he|has she|are you|is there|is it|any\b.*\?|how long|how many|when did|what)\b)"
)
DURATION_QUESTION_RE = re.compile(
    r"(ಎಷ್ಟು\s*(ದಿನ|ವಾರ|ತಿಂಗಳ|ಸಮಯ|ದಿನದಿಂದ)|ಯಾವಾಗಿನಿಂದ|ಯಾವಾಗ\s*ಶುರು|ಎಷ್ಟು ಕಾಲ|"
    r"\b(how long|how many (days|weeks|months)|since when|when did it start|when did (this|it) start)\b)"
)
YES_RE = re.compile(r"^\W*(?:ಸರಿ\s*,?\s*)?(ಹೌದು|ಹೌದ್ರಿ|ಹೌದ್ರೀ|ಹೂಂ|ಹೂ(?![\w\u0C80-\u0CFF])|ಹಾಂ|ಇದೆ(?![\w\u0C80-\u0CFF])|ಆಗ್ತಿದೆ|ಆಗುತ್ತಿದೆ|yes|yeah|yep|ya|yup|sure|haudu|houdu|haudri|hoon|hoonu)(?![\w\u0C80-\u0CFF])")
NO_RE = re.compile(r"^\W*(?:ಸರಿ\s*,?\s*)?(?:ನನಗೆ\s*)?(ಅದೇನೂ\s*ಇಲ್ಲ|ಏನೂ\s*ಇಲ್ಲ|ಯಾವುದೂ\s*ಇಲ್ಲ|none of (?:that|them|these)|nothing like that|ಇಲ್ಲ(?![ಿೀ])|ಇಲ್ವ|ಇಲ್ರಿ|ಇಲ್ಲಾ|no\b|nope|not really|never|illa\b|illri\b|illaa\b)")


# "ಎಷ್ಟು mg ಎಂದು ಗೊತ್ತಿಲ್ಲ" (I don't know how many mg) and "ಅವು ಯಾವುದೂ ಇಲ್ಲ" (none of them) contain question words but are STATEMENTS
_NEG_STATEMENT_END_RE = re.compile(r"(?:ಗೊತ್ತಿಲ್ಲ|ಗೊತ್ತಿಲ|ನೆನಪಿಲ್ಲ|ನೆನಪಿಲ|ತಿಳಿದಿಲ್ಲ|ಯಾವುದೂ ಇಲ್ಲ|ಯಾವುದೇ [^?]*ಇಲ್ಲ|\bdon't know|\bdo not know|\bdon't remember|\bdo not remember)\W*$")


def is_question(sentence_norm: str) -> bool:
    if "?" not in sentence_norm and _NEG_STATEMENT_END_RE.search(sentence_norm):
        return False
    return bool(QUESTION_RE.search(sentence_norm))


def has_negation(clause_norm: str) -> bool:
    return bool(NEGATION_RE.search(clause_norm))


def has_uncertainty(clause_norm: str) -> bool:
    return bool(UNCERTAIN_RE.search(clause_norm))


_KN_NEG_END_RE = re.compile(r"ಇಲ್ಲ(?![ಿೀ]|ಂದ್ರೆ|ಂದರೆ)\w*\s*(?=[,;]|ಮತ್ತು|ಹಾಗೂ)")


def clauses(sentence_norm: str) -> list[tuple[int, int, str]]:
    """Split a sentence into clauses that scope negation.

    Splits at contrast words (but / ಆದರೆ) and, because Kannada negation is clause-final,
    right after a Kannada negation followed by a comma/'and'. So
    'ಜ್ವರ ಇಲ್ಲ, ಕೆಮ್ಮು ಇದೆ' -> fever denied, cough present, while
    'ಜ್ವರ, ಕೆಮ್ಮು ಇಲ್ಲ' keeps both in one clause (both denied).
    """
    cuts = []  # (end_of_left, start_of_right)
    for m in CONTRAST_RE.finditer(sentence_norm):
        cuts.append((m.start(), m.end()))
    for m in _KN_NEG_END_RE.finditer(sentence_norm):
        cuts.append((m.end(), m.end()))
    cuts.sort()
    spans, last = [], 0
    for left_end, right_start in cuts:
        if left_end < last:
            continue
        spans.append((last, left_end, sentence_norm[last:left_end]))
        last = right_start
    spans.append((last, len(sentence_norm), sentence_norm[last:]))
    return spans


def clause_of(sentence_norm: str, pos: int) -> str:
    for s, e, t in clauses(sentence_norm):
        if s <= pos <= e:
            return t
    return sentence_norm


def term_regex(term: str) -> re.Pattern:
    """Latin terms match on word start; Kannada terms match as substrings (agglutinative)."""
    t = normalize(term)
    if re.fullmatch(r"[a-z0-9 \-/.]+", t):
        return re.compile(r"(?<![a-z0-9])" + re.escape(t) + r"(?:s|es)?(?![a-z])")
    return re.compile(re.escape(t))
