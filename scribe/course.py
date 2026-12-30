"""Symptom COURSE: how a symptom has been going (improving / persistent / worsening / resolved), separate from whether it is present.

Why this exists: a negative answer to "Has your fever completely gone?" means the fever is STILL PRESENT, and "reduced slightly" means
IMPROVING, not resolved.  Reading such sentences with a bare yes/no keyword test marks the symptom as denied or conflicting.  This
module interprets a course word together with its negation, and a course QUESTION together with the patient's answer.

Tags: improving | persistent | worsening | resolved.   `pattern` (e.g. "worse at night") is kept apart from the course.
All rules are plain regular expressions so they can be tested and extended.
"""
from __future__ import annotations

import re

from .textutil import has_negation

# ---- course words (Kannada + English).  Applied to normalised, lower-cased sentence text.
IMPROVE_RE = re.compile(r"ಕಡಿಮೆ\s*(?:ಆ|ಯಾ|ಯಾಗ)|ಕಮ್ಮಿ\s*ಆ|ಗುಣ\s*ಆ|ಗುಣವಾ|ಇಳಿ(?:ದಿ|ಯಿ)|ಸುಧಾರ|\b(?:improv\w*|better|reduc(?:ed|ing)|less|decreas\w*|subsid\w*|settl\w*|come down|came down|lower)\b")
RESOLVE_RE = re.compile(r"ನಿಲ್ತ|ನಿಲ್ಲುತ್ತ|\bnilth?illa\b|ಹೋಗಿದೆ|ಹೋಗಿದ್ದ(?![ೀೇೆ])|ಹೋಯಿತು|ಹೋಯ್ತು|ನಿಂತಿದೆ|ನಿಂತಿತು|ಮಾಯ|\b(?:gone|disappear\w*|resolved|cleared|vanish\w*|stopped|no longer)\b")
COMPLETE_RE = re.compile(r"ಸಂಪೂರ್ಣ|ಪೂರ್ತಿ|ಪೂರ್ಣ|\b(?:completely|fully|totally|entirely)\b")
SLIGHT_RE = re.compile(r"ಸ್ವಲ್ಪ|ಸ್ವಲ್ಪವೇ|\b(?:slight\w*|a little|somewhat|bit|partly|partially)\b")
WORSEN_RE = re.compile(r"ಜಾಸ್ತಿ|ಹೆಚ್ಚು|ಹೆಚ್ಚಾ|ಹೆಚ್ಚಳ|ಕೆಟ್ಟ|\b(?:worse|worsen\w*|increas\w*|more|aggravat\w*|getting bad|rising|higher)\b")
PERSIST_RE = re.compile(r"ಇನ್ನೂ|ಈಗಲೂ|ಇನ್ನು\b|ಮುಂದುವರಿ|ಮುಂದುವರೆ|\b(?:still|persist\w*|continu\w*|ongoing|keeps?\s+coming|same)\b")
TIMEOFDAY_RE = re.compile(r"ರಾತ್ರಿ|ಸಂಜೆ|ಬೆಳಿಗ್ಗೆ|ಬೆಳಗ್ಗೆ|ಮಧ್ಯಾಹ್ನ|\b(?:night|evening|morning|afternoon|nights)\b")
_TOD_LABEL = [(re.compile(r"ರಾತ್ರಿ|\bnights?\b"), "night"), (re.compile(r"ಸಂಜೆ|\bevening\b"), "evening"),
              (re.compile(r"ಬೆಳಿಗ್ಗೆ|ಬೆಳಗ್ಗೆ|\bmorning\b"), "morning"), (re.compile(r"ಮಧ್ಯಾಹ್ನ|\bafternoon\b"), "afternoon")]
# a symptom whose NAME already contains a reduction word ("appetite reduced") is not a course statement
REDUCTION_SYMPTOMS = {"loss of appetite", "weight loss"}

# ---- yes/no QUESTIONS about the course ("Has the fever completely gone?", "Is the cough less?")
_Q_WH = re.compile(r"ಯಾವಾಗ|ಎಷ್ಟು|ಯಾಕೆ|ಏಕೆ|\b(?:when|how|why|what|which)\b")
_Q_RESOLVE = re.compile(r"ಹೋಗಿದೆಯಾ|ಹೋಗಿದೆಯೇ|ಹೋಯ್ತಾ|ಹೋಯಿತಾ|ನಿಂತಿದೆಯಾ|ನಿಂತಿದೆಯೇ|ಸಂಪೂರ್ಣ\s*ಕಡಿಮೆ|ಪೂರ್ತಿ\s*ಕಡಿಮೆ|ಸಂಪೂರ್ಣ\s*ಗುಣ|ಪೂರ್ತಿ\s*ಗುಣ|\b(?:completely|fully)\s+(?:gone|better|cured|reduced|stopped)|\b(?:gone|disappeared|stopped|resolved|cleared)\b")
_Q_IMPROVE = re.compile(r"ಕಡಿಮೆ\s*(?:ಆ|ಯಾ|ಯಾಗ)\w*\s*(?:ಇದೆ)?\s*(?:ಯಾ|ಆ|\?)|ಕಡಿಮೆ\s*ಆಯ್ತಾ|ಕಮ್ಮಿ\s*ಆ\w*\s*(?:ಯಾ|ಆ)|ಗುಣ\s*ಆ\w*\s*(?:ಯಾ|ಆ)|\b(?:reduced|improved|better|less|come down|subsided|settled|easing|improving)\b")
_Q_WORSEN = re.compile(r"ಜಾಸ್ತಿ\s*ಆ\w*\s*(?:ಯಾ|ಆ)|ಹೆಚ್ಚಾ\w*\s*(?:ಯಾ|ಆ)|\b(?:worse|worsened|increased|more)\b")


def _split(norm: str) -> list[str]:
    return [c for c in re.split(r"[,;]|\bbut\b|\bhowever\b|ಆದರೆ", norm) if c.strip()]


def pattern_of(norm: str) -> str | None:
    """'worse at night' when a worsening word and a time of day occur together."""
    if WORSEN_RE.search(norm) and not has_negation(norm):
        for rx, label in _TOD_LABEL:
            if rx.search(norm):
                return f"worse at {label}"
    return None


def course_tags(clause: str, symptom: str = "") -> list[str]:
    """Course tags stated in one clause.  A negated improvement/resolution means the symptom PERSISTS."""
    if symptom in REDUCTION_SYMPTOMS:
        return []
    neg = has_negation(clause)
    tags: list[str] = []
    complete = bool(COMPLETE_RE.search(clause)) and not SLIGHT_RE.search(clause)
    if IMPROVE_RE.search(clause) or RESOLVE_RE.search(clause):
        if neg:
            tags.append("persistent")                                  # "not reduced", "has not gone"
        elif RESOLVE_RE.search(clause) or complete:
            tags.append("resolved")
        else:
            tags.append("improving")
    if WORSEN_RE.search(clause) and not neg and not TIMEOFDAY_RE.search(clause):
        tags.append("worsening")
    if PERSIST_RE.search(clause) and not neg and "persistent" not in tags and "resolved" not in tags:
        tags.append("persistent")
    return tags


def polarity_override(clause: str, symptom: str = "") -> str | None:
    """Presence implied by a course statement, or None when the sentence is not a course statement.
    'not reduced / has not gone' -> present (it persists);  'completely gone' -> resolved;  'reduced slightly / worse' -> present."""
    tags = course_tags(clause, symptom)
    if "resolved" in tags:
        return "resolved"
    if tags:
        return "present"
    return None


def question_kind(norm: str) -> str | None:
    """improve | resolve | worsen for a yes/no question about how a symptom is going, else None."""
    if _Q_WH.search(norm):
        return None
    if _Q_RESOLVE.search(norm):
        return "resolve"
    if _Q_IMPROVE.search(norm):
        return "improve"
    if _Q_WORSEN.search(norm):
        return "worsen"
    return None


def answer_semantics(kind: str, answer: str | None) -> tuple[str, list[str]]:
    """(presence, tags) implied by a patient's yes/no answer to a course question.
    resolve+no -> present/persistent;  resolve+yes -> resolved;  improve+yes -> present/improving;  improve+no -> present/persistent;
    worsen+yes -> present/worsening;  worsen+no / unclear -> uncertain (the answer does not say whether the symptom is present)."""
    if answer == "no":
        if kind in ("resolve", "improve"):
            return "present", ["persistent"]
        return "uncertain", []
    if answer == "yes":
        return {"resolve": ("resolved", ["resolved"]), "improve": ("present", ["improving"]), "worsen": ("present", ["worsening"])}[kind]
    return "uncertain", []


def summarise(tags: list[str]) -> str:
    order = ["improving", "worsening", "resolved", "persistent"]
    tags = [t for t in order if t in tags]
    if tags == ["improving", "persistent"]:
        return "improving but persistent"
    return ", ".join(tags)


_MOD = "(?:" + SLIGHT_RE.pattern + "|" + COMPLETE_RE.pattern + ")"
_CRS = "(?:" + IMPROVE_RE.pattern + "|" + RESOLVE_RE.pattern + "|" + WORSEN_RE.pattern + ")"
_MODIFIED_COURSE_RE = re.compile(rf"{_MOD}\s*{_CRS}|{_CRS}\s*{_MOD}")


def strip_modifiers(clause: str) -> str:
    """Remove 'slightly reduced' / 'completely gone' style phrases so a degree word that belongs to the COURSE
    ("fever reduced slightly") is never read as the SEVERITY of the symptom ("mild fever")."""
    return _MODIFIED_COURSE_RE.sub(" ", clause)
