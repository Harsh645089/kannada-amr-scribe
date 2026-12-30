"""Rule-based, evidence-grounded medical information extractor.

Principles (see docs/ARCHITECTURE.md):
  * Nothing is output without an evidence quote copied from the transcript.
  * Missing information is "Not mentioned"; unclear/conflicting is "Needs verification".
  * Clinician (ASHA/doctor) questions are NOT patient facts. They only count when the very next
    patient reply starts with a clear yes / no.
  * Negation and uncertainty are kept as explicit statuses (present / denied / uncertain).
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass

from . import course
from . import lexicon as L
from .textutil import (NEEDS_VERIFICATION, NOT_MENTIONED, NO_RE, NUM_RE, YES_RE, DURATION_QUESTION_RE,
                       clause_of, has_negation, has_uncertainty, is_question, normalize, num_value,
                       split_sentences, term_regex)
from .transcript import ASHA, PATIENT, UNKNOWN, Transcript

# ----------------------------------------------------------------------------- compiled regexes
_SYM_RX = {c: [term_regex(t) for t in terms] for c, (_k, terms) in L.SYMPTOMS.items()}
_COND_RX = {c: [term_regex(t) for t in terms] for c, (_k, terms) in L.CONDITIONS.items()}
_ABX_TERMS = L.all_antibiotic_terms()
_ABX_RX = [(term_regex(t), canon) for t, canon in sorted(_ABX_TERMS.items(), key=lambda kv: -len(kv[0]))]
_GENERIC_ABX_RX = [term_regex(t) for t in L.GENERIC_ANTIBIOTIC_TERMS]
_OTHER_RX = {c: [term_regex(t) for t in terms] for c, (_k, terms) in L.OTHER_MEDICINES.items()}
_GENERIC_MED_RX = [term_regex(t) for t in L.GENERIC_MEDICINE_TERMS]
_ALLERGY_RX = [term_regex(t) for t in L.ALLERGY_TERMS]
_HOSP_RX = [term_regex(t) for t in L.HOSPITAL_TERMS]

_UNIT_WORDS = {"ದಿನ": "day", "ವಾರ": "week", "ತಿಂಗಳ": "month", "ವರ್ಷ": "year", "ಗಂಟೆ": "hour",
               "dina": "day", "vaara": "week", "vara": "week", "tingal": "month", "varsha": "year"}     # Roman-script Kannada
_DUR_RE = re.compile(
    rf"(?P<n>{NUM_RE})\s*(?P<u>ದಿನ|ವಾರ|ತಿಂಗಳ|ವರ್ಷ|ಗಂಟೆ|days?|weeks?|months?|years?|hours?|dina(?:dinda|gal[ui])?\b|vaara\b|vara\b|tingal\w*|varsha\b)(?![a-zಀ-೿]*\s*(?:ಬಾರಿ|ಸಲ))"
)
_REL_RE = re.compile(r"(ಕಳೆದ\s*(?:ವಾರ|ತಿಂಗಳು|ವರ್ಷ)|ಹಿಂದಿನ\s*(?:ವಾರ|ತಿಂಗಳು)|ನಿನ್ನೆ|ಮೊನ್ನೆ|ಇವತ್ತು|ಇಂದು ಬೆಳಿಗ್ಗೆ|\blast (?:week|month|year)\b|\byesterday\b|\btoday\b|\bsince (?:morning|yesterday|last \w+)\b|\ba (?:week|month|day) ago\b)")
_FAMILY_RE = re.compile(
    r"((?<![\u0C80-\u0CFF])(?:ಅಪ್ಪ|ಅಮ್ಮ|ಅಣ್ಣ|ಅಕ್ಕ|ತಾಯಿ|ಅಜ್ಜ|ಅಜ್ಜಿ)(?![\u0C80-\u0CFF]*\s*(?:[,.!?]|$))|ತಂದೆ|ತಮ್ಮನ|ತಮ್ಮಂಗೆ|ತಮ್ಮನಿಗೆ|ತಂಗಿ|ಗಂಡ|ಹೆಂಡತಿ|"
    r"(?<![\u0C80-\u0CFF])ಮಗ(?![\u0C80-\u0CFF])|ಮಗನ(?!ೇ)|ಮಗಳ(?!ೇ)|ಮಗು|ಪತ್ನಿ|ಪತಿ|ಭಾವ|"
    r"\b(father|mother|brother|sister|husband|wife|son|daughter|baby|child|grandfather|grandmother|neighbou?r|family)\b)")

_AGE_RES = [
    re.compile(rf"(?:ನನಗೆ|ವಯಸ್ಸು|ವಯಸ್ಸ)\s*[:\-]?\s*(?P<a>{NUM_RE})\s*(?:ವರ್ಷ)?"),
    re.compile(rf"(?P<a>{NUM_RE})\s*ವರ್ಷ(?:ದ(?!ಿಂದ|\s*ಹಿಂದೆ)|ದವ|ದವಳ|ದವನ|ಆಯ್ತು|ಆಗಿದೆ|ವಯಸ್ಸು)"),
    re.compile(rf"ಗೆ\s*(?P<a>{NUM_RE})\s*ವರ್ಷ(?![ಀ-೿])"),
    re.compile(rf"\bage(?:d)?\s*(?:is)?\s*[:\-]?\s*(?P<a>{NUM_RE})\b"),
    re.compile(rf"\b(?P<a>{NUM_RE})\s*(?:years?|yrs?)[ -]old\b"),
    re.compile(rf"\bi(?: am|'m)\s*(?P<a>{NUM_RE})\b(?!\s*(?:days|weeks|months|hours))"),
    re.compile(rf"^\W*(?P<a>{NUM_RE})\s*(?:ವರ್ಷ|years?|varsha)\W*$"),          # a sentence that is only an age: "ಮೂವತ್ನಾಲ್ಕು ವರ್ಷ."
    re.compile(rf"\b(?:she|he) is (?P<a>{NUM_RE})\b(?!\s*(?:days|weeks|months|hours))"),
    re.compile(rf"\bi(?: am|'m)\s+[a-z]+(?:\s+[a-z]+)?\s*,\s*(?P<a>\d{{1,3}})\s*(?:years?|yrs?)\b(?!\s+ago)"),
]
_NAME_TAIL_STOP = {"and", "but", "from", "i", "am", "is", "who", "my", "the", "a", "age", "aged", "years", "year", "old", "living", "staying", "working", "also", "so", "then"}
_NAME_RES = [
    re.compile(r"(?:ನನ್ನ\s*ಹೆಸರು|ಹೆಸರು)\s*[:\-]?\s*(?P<n>[ಀ-೿A-Za-z][ಀ-೿A-Za-z.]*(?:\s+[ಀ-೿A-Za-z.]+)?)"),
    re.compile(r"(?:my name is|name is|i am called|this is)\s+(?P<n>[A-Za-z][A-Za-z.]*(?:\s+[A-Za-z.]+)?)", re.I),
    # "I am Ramesh" - capitalised single word only, and not a state/condition word (see _NAME_STOP)
    re.compile(r"\bI(?: am|'m)\s+(?P<n>[A-Z][a-z]+)\b(?!\s*(?:years?|yrs?|\d))"),
    # a caregiver naming the child / relative who is the patient: "My son Ravi, he is 6" / "my daughter, called Asha"
    re.compile(r"\b(?i:my|our)\s+(?i:son|daughter|child|baby|boy|girl|kid|grandson|granddaughter)\s*,?\s+(?:(?i:named|called|is)\s+)?(?P<n>[A-Z][a-z]+)\b"),
]
_CAREGIVER_NAME_RE = re.compile(r"\b(?:my|our)\s+(?:son|daughter|child|baby|boy|girl|kid|grandson|granddaughter)\b|(?:ನನ್ನ|ನಮ್ಮ)\s*(?:ಮಗನ|ಮಗಳ|ಮಗುವಿನ|ಮೊಮ್ಮಗ)")
_MEDWORD_NEAR_RE = re.compile(r"tablet|medicine|drug|antibiotic|syrup|capsule|doctor|village|hospital|ಮಾತ್ರೆ|ಔಷಧ")
_NAME_STOP = {"fine", "sick", "ill", "well", "ok", "okay", "tired", "weak", "here", "not", "taking", "having", "feeling",
              "pregnant", "diabetic", "sorry", "sure", "afraid", "worried", "better", "good", "fever", "cough"}
# "its name I don't know" / "I do not remember the name" is an unknown-name EXPRESSION, never a person's name, and a name that
# belongs to a medicine / tablet / disease / place is not the patient's name
_UNKNOWN_NAME_RE = re.compile(r"ಗೊತ್ತಿಲ್ಲ|ಗೊತ್ತಿಲ|ನೆನಪಿಲ್ಲ|ನೆನಪಿಲ|ತಿಳಿದಿಲ್ಲ|ತಿಳಿದಿಲ|ಮರೆತ|ಇಲ್ಲ\b|\b(?:unknown|forgot|forgotten|remember|know|sure|not|don't|do not|cannot|can't)\b")
_NAME_OF_OTHER_RE = re.compile(r"ಅದರ|ಇದರ|ಆ\s*ಮಾತ್ರೆ|ಈ\s*ಮಾತ್ರೆ|ಮಾತ್ರೆ|ಔಷಧ|ಔಷಧಿ|ಕಾಯಿಲೆ|ಊರಿನ|ಹಳ್ಳಿ|ಡಾಕ್ಟರ್|ವೈದ್ಯ|\b(?:its|the|that|this|his|her|their|medicine|tablet|tablets|drug|antibiotic|doctor|disease|illness|village|hospital|clinic|medicine's)\b")
_LOC_RES = [
    re.compile(r"(?P<l>[ಀ-೿]+)\s*(?:ಹಳ್ಳಿ|ಗ್ರಾಮ|ಊರು|ಊರಿನ|ತಾಲೂಕು|ಜಿಲ್ಲೆ)(?:ಯಿಂದ|ಯ|ಇಂದ|ನಿಂದ|ಲ್ಲಿ|ದ)?"),
    re.compile(r"(?:ನಾನು|ನಮ್ಮದು)\s*(?P<l>[ಀ-೿]+?)(?:ಯಿಂದ|ಇಂದ|ನಿಂದ|ಲ್ಲಿ|ದವನು|ದವಳು|ಊರಿನವ)"),
    re.compile(r"\b(?i:i(?: am|'m) from|i live in|we live in|from (?:the )?village(?: of)?|village (?:is|called)|from)\s+(?P<l>[A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)?)"),
    re.compile(r"(?P<l>[\u0C80-\u0CFF]{3,})\s*(?:ನಮ್ಮೂರು|ನಮ್ಮ\s*ಊರು)"),                 # "ಬಾಗೂರು ನಮ್ಮೂರು" = Bagur is our village
    re.compile(r"^\W*(?:[A-Z][a-z]+|[\u0C80-\u0CFF]{3,})\s+(?:hatra|ಹತ್ರ|ಹತ್ತಿರ)\s+(?P<l>[A-Z][a-z]{2,}|[\u0C80-\u0CFF]{3,})\W*$"),   # "Hunsur hatra Bilikere."
]
_SEVERITY = [(label, [term_regex(c) for c in cues]) for label, cues in L.SEVERITY_CUES.items()]
# the ASHA asks for name / age / village and the patient answers briefly ("ಶಾರದಾ." / "ಅರವತ್ತೆರಡು." / "Kunigal.")
_NAME_Q_RE = re.compile(r"ಹೆಸರು\s*(?:ಹೇಳಿ|ಏನು|ಏನ್|ಏನಮ್ಮ|ಏನಪ್ಪ|ಹೇಳ್ತೀರಾ)|ಹೆಸರೇನು|\bwhat(?:'s| is) (?:your|her|his|the child's|the baby's) name\b|\byour name\b|\bhesaru\b")
_AGE_Q_RE = re.compile(r"ವಯಸ್ಸು|ವಯಸ್ಸೆಷ್ಟು|ಎಷ್ಟು\s*ವರ್ಷ|\bage\b|\bhow old\b|\bvayass?u\b|\beshtu varsha\b")
_LOC_Q_RE = re.compile(r"ಯಾವ\s*ಊರು|ಊರು\s*ಯಾವುದು|ನಿಮ್ಮೂರು|ಯಾವ\s*ಹಳ್ಳಿ|ಎಲ್ಲಿಂದ\s*ಬಂದ|\bwhere (?:are|do) you (?:from|live|stay)\b|\bwhich village\b|\b(?:nimma )?ooru\b|\bstaying\b.*\bin\b|\blive in\b")
_NAME_LEAD_RE = re.compile(r"^\W*(?:ನನ್ನ\s*ಹೆಸರು|ಹೆಸರು|my name is|i am|i'm|it's|it is|name is)\s*", re.I)
_KIN_WORDS = {"ಅಕ್ಕ", "ಅಮ್ಮ", "ಅಣ್ಣ", "ಅಜ್ಜ", "ಅಜ್ಜಿ", "ತಾಯಿ", "ಮೇಡಂ", "ಸರ್", "ಅಪ್ಪ", "ತಮ್ಮ", "ತಂಗಿ", "ಮಗಳೇ", "ಮಗನೇ", "ನಮಸ್ಕಾರ", "ಹೇಳಿ", "ಸರಿ",
              "amma", "akka", "anna", "ajja", "ajji", "madam", "sir", "hello", "hi", "namaste", "namaskara", "good", "morning", "ok", "okay", "yes", "no", "please", "so", "and", "now"}


def _answer_to(units, q_re):
    """(question unit, answer unit): the first ASHA question matching q_re and the first sentence of the patient's reply."""
    for u in units:
        if u.speaker == ASHA and q_re.search(u.norm):
            a = _next_patient_first_sentence(units, u)
            if a is not None:
                return u, a
    return None


def _qa_quote(q, a) -> dict:
    return {"turn": q.turn, "speaker": f"{q.speaker} / {a.speaker}", "quote": f"{q.text}  \u2192  {a.text}"}


def _vocative_name(units):
    """The ASHA's opening words address the patient by name: "ಪೂಜಾ, ಈ ತಿಂಗಳು ..." / "Gowramma, hegiddira?" / "Siddappa ajja, ..."."""
    for u in units[:4]:
        if u.speaker != ASHA:
            continue
        m = re.match(r"^\s*(?:(?i:ಹೇಳಿ|hello|hi|namaste|namaskara|ನಮಸ್ಕಾರ)\s+)?(?P<n>[A-Z][a-z]{2,}|[\u0C80-\u0CFF]{3,})(?:\s+(?P<k>\S+))?\s*,", u.text)
        if m and m.group("n").lower() not in _KIN_WORDS and m.group("n") not in _KIN_WORDS and not m.group("n").startswith(("ಏನ", "ಯಾಕ", "ಹೇಗ")) \
                and (m.group("k") is None or m.group("k").lower().strip(",") in _KIN_WORDS or m.group("k").strip(",") in _KIN_WORDS):
            return m.group("n"), u
        return None
    return None
# the doctor / clinic did NOT prescribe / give / advise it ("ಡಾಕ್ಟರ್ ಬರೆದುಕೊಟ್ಟಿಲ್ಲ")
NEG_PRESCRIBER_RE = re.compile(
    r"\b(?:the |my |a |any )?(?:doctor|dr\.?|clinic|hospital|nurse)\s+(?:did not|didn't|didnt|never|has not|hasn't|have not|haven't|had not|hadn't|does not|doesn't|would not|wouldn't)\s+"
    r"(?:prescribe|give|gave|advise|recommend|tell|write|suggest)\w*(?:\s+(?:it|them|this|that|these|those|me|him|her|any|anything|the \w+))*"
    r"|\bnot (?:prescribed|given|advised) by (?:the |a |any )?(?:doctor|dr\.?|clinic|hospital)\b"
    r"|\b(?:no (?:doctor|one)|nobody|no-one) (?:prescribed|gave|advised|recommended)\w*(?:\s+(?:it|them|this|that))?"
    r"|(?:ಡಾಕ್ಟರ್|ಡಾಕ್ಟ್ರು|ವೈದ್ಯರು)[^.?!,]{0,30}(?:ಬರೆದುಕೊಟ್ಟಿಲ್ಲ|ಬರೆದು\s*ಕೊಟ್ಟಿಲ್ಲ|ಕೊಟ್ಟಿಲ್ಲ|ಕೊಡಲಿಲ್ಲ|ಹೇಳಿಲ್ಲ|ಹೇಳಲಿಲ್ಲ)"
    r"|\bdoctor\s+(?:kottilla|kodlilla|bardu kottilla|helilla)\b")

# ---- onset offsets: "the fever developed two days later" means it STARTED 2 days after the earlier symptom (not that it lasted 2 days)
_LATER_RE = re.compile(rf"(?P<n>{NUM_RE}|\ban?)\s*(?P<u>days?|weeks?|ದಿನ|ವಾರ)\s*(?:later|after(?:\s+(?:that|it|this|the\s+\w+))?|ನಂತರ|ಆದ\s*ಮೇಲೆ)"
                       r"|(?P<nx>\b(?:the\s+)?(?:next|following)\s+day\b|\bthe day after\b)")
_ONSET_CUE_RE = re.compile(r"develop|start|began|begin|came|appear|notic|got |follow|onset|set in|ಶುರು|ಬಂತು|ಬಂದ|ಆಯ್ತು|ಆಯಿತು|ಕಾಣಿಸ")
_DAYS_PER = {"day": 1, "week": 7, "month": 30, "year": 365}


def _to_days(val):
    m = re.match(r"([\d.]+) (day|week|month|year)s?$", val or "")
    return float(m.group(1)) * _DAYS_PER[m.group(2)] if m else None


def _later_delay(norm):
    """(span, days, text) when a sentence says something started/developed N days later/after; else None."""
    m = _LATER_RE.search(norm)
    if not m or not _ONSET_CUE_RE.search(norm):
        return None
    if m.group("nx"):
        return m.span(), 1.0, "1 day"
    n = 1 if m.group("n").strip() in ("a", "an") else num_value(m.group("n"))
    if n is None:
        return None
    unit = "week" if m.group("u").startswith(("week", "ವಾರ")) else "day"
    return m.span(), float(n) * _DAYS_PER[unit], f"{n} {unit}{'s' if n != 1 else ''}"


# ---- reactions to a medicine ("rash after taking penicillin a few years ago") are NOT medicine courses
_AFTER_RE = re.compile(r"\b(?:after|since|following|from|because of|due to)\s+(?:i\s+|she\s+|he\s+)?(?:taking|took|using|used|having|had|starting|started|a dose of|the dose of)?\s*(?P<what>[^,.;?!]*)")
_AFTER_KN_RE = re.compile(r"(?P<what>[^,.;?!]*?)\s*(?:(?:ತಗೊಂಡ|ತೆಗೆದುಕೊಂಡ|ಹಾಕಿದ|ಆದ್)\s*(?:ಮೇಲೆ|ನಂತರ)|ಕೊಟ್ಟಾಗ|ತಗೊಂಡಾಗ|ಹಾಕಿದಾಗ|\b(?:kottaga|tagondaga|haakidaaga)\b)")
_GENERIC_MEDWORD_RE = re.compile(r"\b(?:tablets?|pills?|medicines?|medications?|capsules?|syrup|injections?|drugs?|antibiotics?)\b|ಮಾತ್ರೆ|ಔಷಧ|ಸಿರಪ್|ಇಂಜೆಕ್ಷನ್")
_PAST_TIME_RE = re.compile(r"ಒಂದು ಸಲ[^.?!]*(?:ಆಗಿತ್ತು|ಎದ್ದಿತ್ತು|ಬಂದಿತ್ತು)|\bondu sala\b[^.?!]*\b(?:aagittu|eddittu)\b|ಚಿಕ್ಕವನಿದ್ದಾಗ|ಚಿಕ್ಕವಳಿದ್ದಾಗ|ಚಿಕ್ಕವರಿದ್ದಾಗ|ಸಣ್ಣವನಿದ್ದಾಗ|ಸಣ್ಣವಳಿದ್ದಾಗ|ಚಿಕ್ಕಂದಿನಲ್ಲಿ|ಹೋದ ವರ್ಷ|\b(?:hoda|kalada|hodha) varsha\b|\bchikkavanu?idd?aga\b|\blast (?:winter|summer|monsoon)\b|\bone time\b|(?:(?:a few|few|several|\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+)?(?:years?|months?)\s+ago\b|\blast\s+year\b|\bpreviously\b|\bas a child\b|\bin (?:the )?past\b|\bchildhood\b|ವರ್ಷಗಳ ಹಿಂದೆ|ವರ್ಷದ ಹಿಂದೆ|ಕಳೆದ ವರ್ಷ|ತಿಂಗಳ ಹಿಂದೆ")


# ---- an earlier, separate episode ("I had a cough last year", "last year I took X for a cough") is history, not a current symptom
_PRIOR_RX = re.compile(r"\b(?:last year|years? ago|months? ago|previously|earlier this year)\b|ಕಳೆದ ವರ್ಷ|ಹಿಂದೆ")
_PRIOR_VERB_RX = re.compile(r"\b(?:had|was having|suffered|took|was given|got|went|visited)\b|ಇತ್ತು|ಆಗಿತ್ತು")
_NOW_RX = re.compile(r"\b(?:now|still|currently|today|these days|at present|again)\b|ಈಗ|ಇವತ್ತು")


def _prior_episode(u):
    """The cue that makes this sentence about a past, separate episode (None for a current one)."""
    pm = _PRIOR_RX.search(u.norm)
    if pm and _PRIOR_VERB_RX.search(u.norm) and not _NOW_RX.search(u.norm):
        return pm
    return None


def _blank(rx, s):
    """Replace matches by spaces of the same length (so positions stay valid)."""
    return rx.sub(lambda m: " " * len(m.group(0)), s)


def _drug_in(text):
    for rx, canon in _ABX_RX:
        if rx.search(text):
            return canon
    for canon, rxs in _OTHER_RX.items():
        if any(rx.search(text) for rx in rxs):
            return canon
    return None


def _reaction_link(u):
    """A patient statement that a symptom appeared AFTER a medicine -> {medicine, symptoms, historical, timing}.
    The medicine is only named when the patient named it; whether it caused the symptom is never decided here."""
    if u.mode in ("ignored", "denied"):
        return None
    n = u.norm
    syms = [c for c, rxs in _SYM_RX.items() if _first_match(rxs, n)]
    if not syms and "reaction" not in n:
        return None
    m = _AFTER_RE.search(n) or _AFTER_KN_RE.search(n)
    if not m:
        return None
    if {"improving", "resolved", "persistent"} & set(course.course_tags(n)):
        return None                    # "fever reduced after the tablets" is a course statement, not a new reaction
    what = m.group("what")
    drug = _drug_in(what)
    if not drug and not _GENERIC_MEDWORD_RE.search(what):
        return None
    syms = [c for c in syms if not _first_match(_SYM_RX[c], what)]
    if not syms and "reaction" not in n:
        return None
    first = _first_match(_SYM_RX[syms[0]], n) if syms else None
    pol = _polarity(u, first.start()) if first else "present"
    if pol == "denied":
        return None
    pt = _PAST_TIME_RE.search(n)
    return {"medicine": drug, "symptoms": syms, "historical": bool(pt), "timing": pt.group(0) if pt else None, "polarity": pol}


def _dedupe_ev(evs):
    """Drop repeated quotes, and an answer that is already shown inside a 'question -> answer' quote."""
    seen, out = set(), []
    for x in evs:
        k = (x["turn"], x["quote"])
        if k not in seen:
            seen.add(k)
            out.append(x)
    return [x for x in out if not any(y is not x and "\u2192" in y["quote"] and y["quote"].endswith("\u2192  " + x["quote"]) for y in out)]


def _item_segment(norm, pos):
    start = 0
    for m in _ITEM_SPLIT_RE.finditer(norm, 0, pos):
        start = m.end()
    nxt = _ITEM_SPLIT_RE.search(norm, pos)
    return norm[start:nxt.start() if nxt else len(norm)]


# ----------------------------------------------------------------------------- units
@dataclass
class Unit:
    i: int
    turn: int
    speaker: str
    speaker_source: str
    text: str
    norm: str
    question: bool
    mode: str = "statement"       # statement | confirmed | denied | ignored | question_by_patient
    asr_conf: float | None = None
    reply: "Unit | None" = None   # for an ASHA yes/no question: the patient's answer
    reaction: dict | None = None  # set when the sentence says a symptom appeared after a medicine
    course_q: str | None = None   # improve | resolve | worsen: an ASHA yes/no question about how a symptom is going
    course_ans: str | None = None # the patient's yes / no answer to that question
    course_of: set | None = None  # on the patient's ANSWER to a course question: the symptoms the question was about (read via the question only)


def _quote(u: Unit) -> dict:
    if u.reply is not None:   # show the question together with the patient's answer, so the evidence is what the patient actually said
        return {"turn": u.turn, "speaker": f"{u.speaker} / {u.reply.speaker}", "quote": f"{u.text}  \u2192  {u.reply.text}"}
    return {"turn": u.turn, "speaker": u.speaker, "quote": u.text}


def build_units(tr: Transcript) -> list[Unit]:
    units: list[Unit] = []
    for t in tr.turns:
        for s in split_sentences(t.text):
            n = normalize(s)
            units.append(Unit(len(units), t.idx, t.speaker, t.speaker_source, s, n, is_question(n), asr_conf=t.confidence))
    # resolve how each sentence may be used as evidence about the patient
    for u in units:
        if u.speaker == ASHA:
            u.mode = "ignored"
            if u.question and not has_negation(u.norm):
                reply = _next_patient_first_sentence(units, u)
                ck = course.question_kind(u.norm) if reply is not None else None
                if ck and _syms_in(u.norm):
                    # "Has your fever completely gone?" -> "No": the fever is still present, NOT denied
                    u.mode, u.reply, u.course_q = "course", reply, ck
                    reply.course_of = set(_syms_in(u.norm))     # "No, I still have fever." must not be re-read as 'denied' on its own
                    u.course_ans = "yes" if YES_RE.search(reply.norm) else ("no" if NO_RE.search(reply.norm) else None)
                elif reply is not None:
                    if YES_RE.search(reply.norm):
                        u.mode, u.reply = "confirmed", reply
                    elif NO_RE.search(reply.norm):
                        u.mode, u.reply = "denied", reply
        elif u.question and u.speaker == PATIENT:
            u.mode = "question_by_patient"
        # UNKNOWN speakers stay "statement" but are flagged later
    for u in units:
        u.reaction = _reaction_link(u)
    _resolve_reaction_referents(units)
    return units


_ANAPHOR_MED_RE = re.compile(r"\b(?:the|these|those|that|this|his|her|my)\s+(?:tablets?|pills?|medicines?|medications?|capsules?|syrup|antibiotics?|course)\b|ಆ\s*ಮಾತ್ರೆ|ಈ\s*ಮಾತ್ರೆ|ಆ\s*ಔಷಧ")


_WHICH_UNKNOWN_RE = re.compile(r"\b(?:one|some|any|either|a few) of (?:the|these|those|my)\b|\bwhich (?:one|tablet|medicine)\b|ಯಾವುದೋ|ಯಾವ ಮಾತ್ರೆ")


def _resolve_reaction_referents(units: list[Unit]) -> None:
    """"I took amoxicillin ... I have a rash since the tablets": a definite reference ("the tablets") after exactly ONE medicine
    was named earlier in the current episode points to that medicine. The link is marked as inferred so it is shown for verification;
    with zero or several candidate medicines nothing is guessed and the medicine stays 'not identified'."""
    for u in units:
        r = u.reaction
        if not r or r["medicine"] or r["historical"]:
            continue
        m = _AFTER_RE.search(u.norm) or _AFTER_KN_RE.search(u.norm)
        if not m or not _ANAPHOR_MED_RE.search(m.group("what")):
            continue
        if _WHICH_UNKNOWN_RE.search(u.norm) or has_uncertainty(u.norm):
            continue            # "after ONE OF the tablets, I do not know which": the patient says they cannot tell - never resolve it
        named = set()
        for v in units[:u.i]:
            if v.question and v.speaker == ASHA and v.mode == "ignored":
                continue
            if v.reaction and v.reaction["historical"] or _prior_episode(v) or _PAST_TIME_RE.search(v.norm) or _is_allergen_ctx(v):
                continue
            named |= {canon for rx, canon in _ABX_RX if rx.search(v.norm)}
            named |= {canon for canon, rxs in _OTHER_RX.items() if any(rx.search(v.norm) for rx in rxs)}
        if len(named) == 1:
            r["medicine"] = named.pop()
            r["medicine_inferred"] = True


def _is_allergen_ctx(v) -> bool:
    n = v.norm
    return any(normalize(t) in n for t in L.ALLERGY_TERMS) and not any(normalize(k) in n for k in L.INTAKE_VERBS)


def _next_patient_first_sentence(units: list[Unit], u: Unit) -> Unit | None:
    for v in units[u.i + 1:]:
        if v.turn == u.turn:
            continue
        if v.speaker == PATIENT or v.speaker == UNKNOWN:
            return v
        if v.speaker == ASHA:
            return None
        break
    return None


def _flags(u: Unit) -> list[str]:
    f = []
    if u.speaker == UNKNOWN or u.speaker_source in ("unknown",):
        f.append("speaker unknown")
    if u.asr_conf is not None and u.asr_conf < 0.5:
        f.append("low ASR confidence")
    if _FAMILY_RE.search(u.norm):
        f.append("mentions a family member - verify who it refers to")
    if u.mode == "question_by_patient":
        f.append("said as a question")
    return f


def _canon_at(norm: str, pos: int):
    for table in (_SYM_RX, _COND_RX):
        for canon, rxs in table.items():
            if any((m := rx.match(norm, pos)) for rx in rxs):
                return canon
    return None


def _answered(u: Unit, pos: int) -> bool:
    """A reply that names specific terms answers only those: "Do you have diabetes or BP?" -> "No diabetes." says nothing about BP."""
    if u.reply is None:
        return True
    named = {c for table in (_SYM_RX, _COND_RX) for c, rxs in table.items() if _first_match(rxs, u.reply.norm)}
    if not named:
        return True                       # a bare "Yes" / "No" answers every term in the question
    canon = _canon_at(u.norm, pos)
    return canon is None or canon in named


def _reply_term_polarity(u: Unit, pos: int):
    """When the patient's reply names several terms, read each term in its own clause of the reply (None if not applicable)."""
    named = {c for table in (_SYM_RX, _COND_RX) for c, rxs in table.items() if _first_match(rxs, u.reply.norm)}
    canon = _canon_at(u.norm, pos)
    if len(named) < 2 or canon is None or canon not in named:
        return None
    table = _SYM_RX if canon in _SYM_RX else _COND_RX
    m = _first_match(table[canon], u.reply.norm)
    clause = clause_of(u.reply.norm, m.start())
    if has_uncertainty(clause):
        return "uncertain"
    return "denied" if has_negation(clause) else "present"


def _polarity(u: Unit, pos: int, immune: bool = False) -> str:
    """present | denied | uncertain for a term at `pos` inside unit `u`."""
    if u.mode in ("denied", "confirmed") and not _answered(u, pos):
        return "uncertain"
    if u.mode in ("denied", "confirmed") and u.reply is not None:
        own = _reply_term_polarity(u, pos)          # "No diabetes and no thyroid, but BP yes." answers each term separately
        if own:
            return own
    if u.mode == "denied":
        return "denied"
    if u.mode == "confirmed":
        return "present"
    clause = clause_of(u.norm, pos)
    # "The doctor did not prescribe it, I took amoxicillin": the negation belongs to the PRESCRIBER, not to the medicine
    npm = NEG_PRESCRIBER_RE.search(u.norm)
    if npm and not (npm.start() <= pos < npm.end()):
        cs = u.norm.find(clause)
        if cs != -1:
            a, b = max(npm.start(), cs) - cs, min(npm.end(), cs + len(clause)) - cs
            if a < b:
                clause = clause[:a] + " " * (b - a) + clause[b:]
    if has_uncertainty(clause):
        return "uncertain"
    ov = course.polarity_override(clause) if not immune else None
    if ov:                              # "not reduced" / "has not gone" -> present;  "completely gone" -> resolved
        return ov
    neg_clause = _NEG_TERM_RX.sub(lambda m_: " " * len(m_.group(0)), clause)
    if neg_clause.isascii():
        cs = u.norm.find(clause)
        rel = pos - cs if cs != -1 else -1
        cut = neg_clause.find(",", rel) if rel >= 0 else -1
        if cut != -1:
            neg_clause = neg_clause[:cut]
    if not immune and has_negation(neg_clause):
        return "denied"
    if u.mode == "question_by_patient":
        return "uncertain"
    return "present"


_NEG_TERM_RX = re.compile("|".join(sorted({re.escape(normalize(t)) for d in (L.SYMPTOMS, L.CONDITIONS) for _k, (_kn, ts) in d.items()
                                             for t in ts if has_negation(normalize(t))}, key=len, reverse=True)) or r"(?!x)x")


def _first_match(rxs, text: str):
    best = None
    for rx in rxs:
        m = rx.search(text)
        if m and (best is None or m.start() < best.start()):
            best = m
    return best


# ----------------------------------------------------------------------------- field helpers
def _field(value=None, evidence=None, flags=None, status=None):
    if value in (None, "", []):
        return {"value": NOT_MENTIONED, "status": "not_mentioned", "evidence": [], "flags": []}
    return {"value": value, "status": status or ("needs_verification" if flags else "found"),
            "evidence": evidence or [], "flags": flags or []}


def _conflict_field(vals, keyfn, label):
    """Keep every distinct value the patient gave for one attribute instead of silently picking the first.
    vals = [(value, evidence_dict)]; returns None when all values agree."""
    groups: dict = {}
    for v, q in vals:
        groups.setdefault(keyfn(v), []).append((v, q))
    if len(groups) <= 1:
        return None
    alts = [{"value": g[0][0], "evidence": _dedupe_ev([q for _v, q in g])} for g in groups.values()]
    value = " / ".join(a["value"] for a in alts)
    f = _field(value, _dedupe_ev([q for a in alts for q in a["evidence"]]),
               [f"conflicting {label} statements, not resolved: " + "; ".join(f"'{a['value']}'" for a in alts)], status="conflicting")
    f["alternatives"] = alts
    return f


def _durations(norm: str) -> list[tuple[str, int]]:
    out = []
    for m in _DUR_RE.finditer(norm):
        n = num_value(m.group("n"))
        u = m.group("u")
        unit = next((v for k, v in _UNIT_WORDS.items() if u.startswith(k)), u.rstrip("s"))
        if n is None:
            continue
        out.append((f"{n} {unit}{'s' if n != 1 else ''}", m.start()))
    for m in _REL_RE.finditer(norm):
        out.append((m.group(0).strip(), m.start()))
    return sorted(out, key=lambda x: x[1])


_ITEM_SPLIT_RE = re.compile(r",|;|\band\b|ಮತ್ತು|ಮತ್ತೆ")


def _comma_segment(norm: str, pos: int) -> str:
    """The comma-delimited piece of a sentence that contains `pos`."""
    start = norm.rfind(",", 0, pos) + 1
    end = norm.find(",", pos)
    return norm[start:end if end != -1 else len(norm)]


def _severity(norm: str, pos: int) -> str | None:
    # a severity word applies to its own list item only: "cough, sore throat, and mild fever" -> mild belongs to fever
    clause = clause_of(norm, pos)
    clause_start = norm.find(clause) if clause in norm else 0
    start = clause_start
    for m in _ITEM_SPLIT_RE.finditer(norm, clause_start, pos):
        start = m.end()
    nxt = _ITEM_SPLIT_RE.search(norm, max(pos, start))
    clause = course.strip_modifiers(norm[start:nxt.start() if nxt else len(norm)])
    for label, rxs in _SEVERITY:
        m = _first_match(rxs, clause)
        if m:
            raw = m.group(0)
            return raw if raw == label else f"{raw} ({label})"
    return None


def _has_med_context(u: Unit) -> bool:
    n = u.norm
    return (any(rx.search(n) for rx, _c in _ABX_RX) or any(rx.search(n) for rx in _GENERIC_ABX_RX)
            or any(k in n for k in map(normalize, L.INTAKE_VERBS)) or any(k in n for k in map(normalize, L.MED_REFERENTS))
            or any(rx.search(n) for rxs in _OTHER_RX.values() for rx in rxs))


# ----------------------------------------------------------------------------- main
def extract(tr: Transcript) -> dict:
    units = build_units(tr)
    usable = [u for u in units if u.mode != "ignored"]
    result: dict = {
        "patient": _extract_patient(units),
        "symptoms": [], "chief_complaints": None, "history": [], "family_history": [],
        "medications": [], "allergies": {}, "advice": [], "verification": [], "stats": {},
    }
    result["symptoms"] = _extract_symptoms(units)
    result["chief_complaints"] = _chief_complaints(units, result["symptoms"])
    result["history"], result["family_history"] = _extract_history(units)
    from . import medication          # dedicated medication component (imported here to avoid a circular import)
    result["medications"], result["medications_denied"] = medication.extract_medications(units)
    result["allergies"] = _extract_allergies(units)
    result["advice"] = _extract_advice(units)
    result["verification"] = _collect_verification(tr, result)
    result["stats"] = {"turns": len(tr.turns), "sentences": len(units), "usable_sentences": len(usable)}
    return result


# ---- patient
def _extract_patient(units: list[Unit]) -> dict:
    pat = [u for u in units if u.speaker in (PATIENT, UNKNOWN, ASHA)]
    out = {}
    # name
    name = None
    for u in pat:
        if u.question or (u.speaker == ASHA and u.mode == "ignored"):
            continue
        for rx in _NAME_RES:
            m = rx.search(u.text)
            if m:
                cand = m.group("n").strip(" .")
                toks = cand.split()
                cut = next((k for k, t in enumerate(toks) if k and t.lower().strip(".,") in _NAME_TAIL_STOP), len(toks))
                cand = " ".join(toks[:cut]).strip(" .,")
                if cand.split()[0].lower() in _NAME_STOP:
                    continue
                if _UNKNOWN_NAME_RE.search(cand):
                    continue                  # "ಹೆಸರು ಗೊತ್ತಿಲ್ಲ" = "(I) don't know the name": not a name
                before = normalize(u.text[max(0, m.start() - 30):m.start()])
                child_intro = bool(re.search(r"\b(?:her|his)\s*$", before)) and not _MEDWORD_NEAR_RE.search(normalize(u.text))
                if not child_intro and (_NAME_OF_OTHER_RE.search(before) or _NAME_OF_OTHER_RE.search(normalize(u.text[m.start():m.start() + 14]))):
                    continue                  # the name of a medicine / doctor / village, not the patient
                # skip clinician self-introductions ("ನಾನು ಡಾಕ್ಟರ್ ...")
                if u.speaker == ASHA and re.search(r"(ಡಾಕ್ಟರ್|ಆಶಾ|doctor|dr\.?|asha|nurse)", u.norm):
                    continue
                name = (cand, u)
                break
        if name:
            break
    if not name:
        qa = _answer_to(units, _NAME_Q_RE)
        if qa:
            q, a = qa
            cand = _NAME_LEAD_RE.sub("", a.text).strip(" .,!")
            toks = cand.split()
            if 1 <= len(toks) <= 3 and not _UNKNOWN_NAME_RE.search(normalize(cand)) and not YES_RE.search(normalize(cand)) \
                    and not NO_RE.search(normalize(cand)) and not re.search(r"\d", cand) and toks[0].lower() not in _NAME_STOP:
                out["name"] = _field(cand, [_qa_quote(q, a)], ["name taken from the answer to the ASHA's question - confirm spelling"])
        # (the ASHA greeting the patient by name is deliberately NOT used: Test Case 1 rule - name only from the patient's own words)
    if "name" in out:
        pass
    elif name:
        nflags = [f for f in _flags(name[1]) if "family member" not in f]
        if _CAREGIVER_NAME_RE.search(name[1].norm):
            nflags.append("name given by a caregiver for a child/relative - confirm this person is the patient")
        else:
            nflags = _flags(name[1])
        out["name"] = _field(name[0], [_quote(name[1])], nflags or None)
    else:
        out["name"] = _field()
    # age
    age = None
    for u in units:
        for rx in _AGE_RES:
            m = rx.search(u.norm)
            if m:
                v = num_value(m.group("a"))
                if v is not None and 0 < v < 120:
                    age = (v, u)
                    break
        if age:
            break
    if not age:
        qa = _answer_to(units, _AGE_Q_RE)
        if qa:
            q, a = qa
            m = re.search(rf"(?<![\w\u0C80-\u0CFF])(?P<a>{NUM_RE})", a.norm)
            v = num_value(m.group("a")) if m else None
            if v is not None and 0 < v < 120:
                age = (v, a, _qa_quote(q, a))
    if age:
        fl = _flags(age[1])
        out["age"] = _field(f"{age[0]} years", [age[2] if len(age) > 2 else _quote(age[1])], fl or None)
    else:
        out["age"] = _field()
    # gender (explicit self-statements only; never inferred from pronouns or pregnancy)
    gender = None
    for u in units:
        if u.speaker == ASHA:
            continue
        gm = re.search(r"\bi(?: am|'m)\s+(?:an?\s+)?(?:[\w-]+\s+){0,4}?(woman|female|lady|man|male)\b", u.norm)
        if gm and not u.question:
            gender = ("Female" if gm.group(1) in ("woman", "female", "lady") else "Male", u); break
        if any(t in u.norm for t in map(normalize, L.FEMALE_SELF)):
            gender = ("Female", u); break
        if any(t in u.norm for t in map(normalize, L.MALE_SELF)):
            gender = ("Male", u); break
    out["gender"] = _field(gender[0], [_quote(gender[1])]) if gender else _field()
    # location
    loc = None
    for u in units:
        if u.speaker == ASHA and not re.search(r"ಊರು|ಹಳ್ಳಿ|village", u.norm):
            continue
        for rx in _LOC_RES:
            m = rx.search(u.text)
            if m and len(m.group("l")) > 2 and not u.question:
                val = m.group("l").strip()
                if rx is _LOC_RES[0] and m.end("l") < len(u.text) and u.text[m.end("l")] != " ":
                    val = re.match(r"[\u0C80-\u0CFF]+", u.text[m.start("l"):]).group(0)      # "ಹೊಸಹಳ್ಳಿ" is one name, not "ಹೊಸ" + village
                loc = (val, u); break
        if loc:
            break
    if not loc:
        qa = _answer_to(units, _LOC_Q_RE)
        if qa:
            q, a = qa
            first = split_sentences(a.text)[0] if a.text else ""
            cand = re.sub(r"^\W*(?:ಹೌದು|haudu|yes)\W+", "", first, flags=re.I)
            cand = cand.split(",")[0] if not re.match(r"^\W*(?:ಹೌದು|haudu|yes)\b", cand, re.I) else cand
            cand = re.sub(r"^.*\s(?:ಹತ್ರ|ಹತ್ತಿರ|hatra|near)\s+", "", cand)                # "ಮಾಗಡಿ ಹತ್ರ ಕುದೂರು" = Kudur, near Magadi
            cand = re.sub(r"^\W*(?i:near|in|at)\s+", "", cand)
            cand = re.sub(r"\s*(?:ನಮ್ಮೂರು|ನಮ್ಮ ಊರು|ನಲ್ಲಿ|ದಲ್ಲಿ)\W*$|^\W*(?:in|from)\s+", "", cand, flags=re.I).strip(" .,")
            if 1 <= len(cand.split()) <= 2 and not re.search(r"\d", cand) and not YES_RE.search(normalize(cand)) and not NO_RE.search(normalize(cand)):
                loc = (cand, a, _qa_quote(q, a))
    out["location"] = _field(loc[0], [loc[2] if len(loc) > 2 else _quote(loc[1])], (_flags(loc[1]) or []) + ["location parsed by pattern - confirm spelling"]) if loc else _field()
    return out


# ---- symptoms
def _new_hit(hits: dict, canon: str, u: Unit, pos: int) -> dict:
    return hits.setdefault(canon, {"name": canon, "name_kn": L.SYMPTOMS[canon][0], "polarities": [], "pol_units": [], "evidence": [],
                                    "durations": [], "severity": None, "flags": set(), "units": [], "first": (u.i, pos),
                                    "course": {}, "pattern": None})


def _extract_symptoms(units: list[Unit]) -> list[dict]:
    hits: dict[str, dict] = {}
    unit_syms: dict[int, list[str]] = {}
    for u in units:
        if u.mode == "ignored":
            continue
        if u.reaction and u.reaction["historical"]:
            continue            # an old reaction ("rash after penicillin years ago") is not a current symptom
        if _prior_episode(u):
            continue            # an earlier episode is recorded in the history section, not as a current symptom
        if u.mode == "course":
            # ASHA asked how a symptom is going; the patient's yes/no answer is read TOGETHER with the question
            presence, tags = course.answer_semantics(u.course_q, u.course_ans)
            if u.course_ans is None and u.reply is not None:      # answered in words, e.g. "a little less"
                tags = course.course_tags(u.reply.norm)
                presence = course.polarity_override(u.reply.norm) or "uncertain"
            for canon in _syms_in(u.norm):
                h = _new_hit(hits, canon, u, 0)
                h["polarities"].append(presence)
                h["pol_units"].append((u.i, presence))
                h["evidence"].append(_quote(u))
                h["units"].append(u.i)
                unit_syms.setdefault(u.i, []).append(canon)
                for t in tags:
                    h["course"].setdefault(t, _quote(u))
                if presence == "uncertain" and not tags:
                    h["flags"].add("answer to a course question did not say whether the symptom is present")
            continue
        later = _later_delay(u.norm)
        target = None
        if later:
            cands = [(min(mm.start() for rx in rxs for mm in rx.finditer(u.norm)), c) for c, rxs in _SYM_RX.items() if any(rx.search(u.norm) for rx in rxs)]
            before = [x for x in cands if x[0] < later[0][0]]
            target = (max(before) if before else min(cands))[1] if cands else None
        for canon, rxs in _SYM_RX.items():
            all_m = sorted({m.start(): m for rx in rxs for m in rx.finditer(u.norm)}.values(), key=lambda x: x.start())
            if not all_m:
                continue
            if u.course_of and canon in u.course_of:
                continue            # already interpreted together with the ASHA's question
            m = all_m[0]
            immune = canon in L.NEGATION_IMMUNE_TERMS
            pols_here = []
            for mm in all_m:     # "had fever yesterday but now I do not have fever" -> both statements are kept
                pp = _polarity(u, mm.start(), immune)
                if u.mode == "question_by_patient" and pp == "present":
                    pp = "uncertain"     # a symptom named only inside the patient's own question is not a reported symptom
                pols_here.append(pp)
            pol = "present" if "present" in pols_here else pols_here[0]
            h = _new_hit(hits, canon, u, m.start())
            h["polarities"].extend(pols_here)
            h["pol_units"].extend((u.i, pp) for pp in pols_here)
            ctags = course.course_tags(clause_of(u.norm, m.start()), canon)
            for t in ctags:
                h["course"].setdefault(t, _quote(u))
            pat = course.pattern_of(clause_of(u.norm, m.start()))
            if pat and not h["pattern"]:
                h["pattern"] = (pat, _quote(u))
            h["evidence"].append(_quote(u))
            h["units"].append(u.i)
            for f in _flags(u):
                h["flags"].add(f)
            unit_syms.setdefault(u.i, []).append(canon)
            if pol == "present":
                sev = _severity(u.norm, m.start())
                if sev and not h["severity"]:
                    h["severity"] = (sev, _quote(u))
                if u.reaction and canon in u.reaction["symptoms"] and "assoc" not in h:
                    h["assoc"] = (u.reaction, u)
                if not _has_med_context(u):
                    ds = _durations(u.norm)
                    if later:
                        ds = [d for d in ds if not (later[0][0] <= d[1] < later[0][1])]
                    if canon == target and later:
                        h.setdefault("derived", (later, u))
                    elif ds:
                        h["durations"].append((ds[0][0], u, "same sentence"))
                    elif u.reply is not None and not _has_med_context(u.reply):
                        rds = _durations(u.reply.norm)       # "Any fever?" -> "Yes, since two days."
                        if rds:
                            h["durations"].append((rds[0][0], u.reply, "patient's reply"))
    # attach durations from neighbouring sentences (same turn, or reply to a duration question)
    for u in units:
        if u.i in unit_syms or u.mode == "ignored" or _has_med_context(u) or _later_delay(u.norm):
            continue
        ds = _durations(u.norm)
        if not ds:
            continue
        targets: list[str] = []
        prev_same_turn = [v for v in units[:u.i] if v.turn == u.turn and v.i in unit_syms]
        if prev_same_turn:
            targets = unit_syms[prev_same_turn[-1].i]
            how = "adjacent sentence"
        elif u.i > 0:
            prev = units[u.i - 1]
            if prev.speaker == ASHA and DURATION_QUESTION_RE.search(prev.norm):
                targets = [c for c in _syms_in(prev.norm)] or _recent_syms(units, unit_syms, u.i)
                how = "reply to duration question"
        for c in targets:
            if c in hits:
                hits[c]["durations"].append((ds[0][0], u, how))
    for canon, h in hits.items():           # onset offsets -> derived duration
        d = h.get("derived")
        if not d:
            continue
        (span, delay_days, delay_txt), du = d
        matched = du.norm[span[0]:span[1] + 25]
        refs = [(hh["first"], c2) for c2, hh in hits.items() if c2 != canon and hh["durations"] and _to_days(hh["durations"][0][0]) and hh["first"] < (du.i, 10 ** 6)]
        named = [r for r in refs if any(rx.search(matched) for rx in _SYM_RX[r[1]])]
        ref = (max(named) if named else max(refs))[1] if refs else None
        if ref:
            rdur, rdu, _how = hits[ref]["durations"][0]
            rem = _to_days(rdur) - delay_days
            evs = _dedupe_ev([_quote(du), _quote(rdu)])
            if rem > 0:
                h["derived_field"] = _field(f"about {int(rem)} day{'s' if int(rem) != 1 else ''}", evs,
                                            [f"derived, not stated directly: started {delay_txt} after {ref} ({rdur}) - approximate, please verify"])
            else:
                h["derived_field"] = _field(f"started {delay_txt} after {ref}; total duration not stated", evs, ["duration could not be derived - verify"])
        else:
            h["derived_field"] = _field(f"started {delay_txt} after an earlier symptom; total duration not stated", [_quote(du)], ["duration could not be derived - verify"])
    out = []
    for canon, h in hits.items():
        pols = set(h["polarities"])
        flags = sorted(h["flags"])
        if h.get("assoc"):
            r, ru = h["assoc"]
            who = (f"taking {r['medicine']}" + (" (inferred from 'the tablets')" if r.get("medicine_inferred") else "")) if r["medicine"] else "one of the recently taken medicines (which one is not identified)"
            flags.append(f"onset reported after {who} - cause not established, verify with a healthcare professional")
        resolved_now = False
        if "resolved" in pols and "denied" not in pols:
            last = max(h["pol_units"])[1]
            if last == "resolved":
                status, resolved_now = "resolved", True       # reported present earlier, now reported gone: a course, not a conflict
            else:
                status, flags = "needs_verification", flags + ["conflicting statements (reported gone, then present again)"]
        elif "present" in pols and "denied" in pols:
            status, flags = "needs_verification", flags + ["conflicting statements (present and denied)"]
        elif pols == {"denied"}:
            status = "denied"
        elif "present" in pols:
            status = "present"
        else:
            status = "uncertain"
            flags.append("patient unsure / tentative wording")
        if resolved_now:
            h["course"].setdefault("resolved", h["evidence"][-1])
        order = [t for t in ("improving", "worsening", "resolved", "persistent") if t in h["course"]]
        if status in ("present", "resolved") and (order or h["pattern"]):
            cev = _dedupe_ev([h["course"][t] for t in order] + ([h["pattern"][1]] if h["pattern"] else []))
            cfield = _field(course.summarise(order) or "pattern only", cev)
        else:
            cfield, order = _field(), []
        cfield["tags"] = order
        cfield["pattern"] = h["pattern"][0] if (h["pattern"] and status in ("present", "resolved")) else None
        dur = h["durations"][0] if h["durations"] else None
        ev = h["evidence"][:]
        if dur and dur[1].text not in [e["quote"] for e in ev] and not h.get("derived_field"):
            ev.append(_quote(dur[1]))
        dfield = _field(dur[0], [_quote(dur[1])], None) if (dur and status != "denied") else _field()
        if h.get("derived_field") and status != "denied":
            dfield = h["derived_field"]
            flags = flags + dfield["flags"]
            ev = _dedupe_ev(ev + dfield["evidence"])
        out.append({
            "name": canon, "name_kn": h["name_kn"], "status": status,
            "duration": dfield, "course": cfield,
            "severity": _field(h["severity"][0], [h["severity"][1]]) if (h["severity"] and status == "present") else _field(),
            "medicine_association": ({"medicine": h["assoc"][0]["medicine"] or "not identified", "evidence": _quote(h["assoc"][1])} if h.get("assoc") else None),
            "evidence": _dedupe_ev(ev), "flags": flags,
            "needs_verification": status in ("needs_verification", "uncertain") or bool(flags),
        })
    return out


def _syms_in(norm: str) -> list[str]:
    return [c for c, rxs in _SYM_RX.items() if _first_match(rxs, norm)]


def _recent_syms(units, unit_syms, i):
    for v in reversed(units[:i]):
        if v.i in unit_syms:
            return unit_syms[v.i]
    return []


def _chief_complaints(units: list[Unit], symptoms: list[dict]) -> dict:
    present = {s["name"]: s for s in symptoms if s["status"] == "present"}
    if not present:
        return _field()
    for u in units:
        if u.speaker in (PATIENT, UNKNOWN) and u.mode != "ignored":
            names = [c for c in _syms_in(u.norm) if c in present]
            if names:
                evid = [e for e in present[names[0]]["evidence"] if e["turn"] == u.turn][:1] or [_quote(u)]
                turn_names = []
                for v in units:
                    if v.turn == u.turn and v.mode != "ignored":
                        for c in _syms_in(v.norm):
                            if c in present and c not in turn_names:
                                turn_names.append(c)
                return _field(", ".join(turn_names), evid)
    return _field(", ".join(present), [present[next(iter(present))]["evidence"][0]], ["first patient turn with symptoms not found; listing all present symptoms"])


# ---- history
_SELF_DENY_IT_RE = re.compile(r"\b(?:i|me)\s+(?:do not|don't|dont|did not|didn't|never|have not|haven't)\s+(?:have|had|get|got|suffer\w*)\s+(?:it|that|this|the same)\b"
                              r"|\bi(?: am|'m) not (?:having|affected)\b|\bnot me\b|ನನಗೆ\s*(?:ಅದು\s*|ಆ\s*ಕಾಯಿಲೆ\s*)?ಇಲ್ಲ")
_SELF_HAVE_IT_RE = re.compile(r"\bi (?:also |too )?(?:have|had|got) (?:it|that|the same)(?: too| also)?\b|\bme too\b|ನನಗೂ\s*(?:ಅದು\s*)?(?:ಇದೆ|ಇತ್ತು)")


def _about_relative(units, u) -> bool:
    """'And your son, what did he have?' -> 'He had pneumonia.': a third-person answer to a question about a relative."""
    if u.speaker == ASHA or not re.search(r"^\W*(?:he|she|they)\b|\b(?:his|her)\b|ಅವನಿಗೆ|ಅವಳಿಗೆ|ಅವರಿಗೆ", u.norm) or re.search(r"\b(?:i|my|me)\b|ನನಗೆ|ನಾನು", u.norm):
        return False
    q = next((v for v in reversed(units[:u.i]) if v.speaker == ASHA), None)
    return bool(q and q.turn >= u.turn - 1 and _FAMILY_RE.search(q.norm))


def _extract_history(units: list[Unit]):
    cond: dict[str, dict] = {}
    family: dict[str, dict] = {}
    for u in units:
        if u.mode == "ignored":
            continue
        for canon, rxs in _COND_RX.items():
            m = _first_match(rxs, u.norm)
            if not m:
                continue
            if u.speaker == ASHA and re.match(r"\s*(?:test|ಟೆಸ್ಟ್|ಪರೀಕ್ಷೆ)", u.norm[m.end():]):
                continue        # "Dengue test ಮಾಡಿಸಿದ್ರಾ? -> ಇಲ್ಲ" denies the TEST, not the disease
            pol = _polarity(u, m.start())
            is_family = bool(_FAMILY_RE.search(u.norm)) or _about_relative(units, u)
            past = any(p in u.norm for p in map(normalize, L.PAST_CUES))
            bucket = family if is_family else cond
            e = bucket.setdefault(canon, {"name": canon, "name_kn": L.CONDITIONS[canon][0], "polarities": [], "evidence": [],
                                           "timing": "past" if past else "", "flags": set(), "duration": None})
            e["polarities"].append(pol)
            e["evidence"].append(_quote(u))
            e.setdefault("ev_pol", []).append(pol)
            if pol == "present" and not is_family and not e["duration"]:
                seg = _item_segment(u.norm, m.start())          # a duration counts only if it sits in this condition's own part of the sentence
                ds = [d for d in _durations(seg) if re.match(r"[\d.]+ ", d[0])]
                if ds:
                    e["duration"] = (ds[0][0], u, bool(re.search(r"\bago\b|ಹಿಂದೆ", seg)))
            if past:
                e["timing"] = "past"
            for f in _flags(u):
                e["flags"].add(f)
    # "My brother had TB. I don't have it." - the pronoun points back to the condition named for the relative in the sentence
    # just before (same speaker turn). Only an explicit first-person statement about "it/that" counts; nothing is guessed otherwise.
    for u in units:
        if u.mode == "ignored" or u.question or u.i == 0 or any(_first_match(rxs, u.norm) for rxs in _COND_RX.values()):
            continue
        prev = units[u.i - 1]
        if prev.turn != u.turn or not _FAMILY_RE.search(prev.norm):
            continue
        conds = [c for c, rxs in _COND_RX.items() if _first_match(rxs, prev.norm)]
        if len(conds) != 1:
            continue
        pol = "denied" if _SELF_DENY_IT_RE.search(u.norm) else "present" if _SELF_HAVE_IT_RE.search(u.norm) else None
        if not pol:
            continue
        e = cond.setdefault(conds[0], {"name": conds[0], "name_kn": L.CONDITIONS[conds[0]][0], "polarities": [], "evidence": [],
                                       "timing": "", "flags": set(), "duration": None})
        e["polarities"].append(pol)
        e["evidence"].append({"turn": u.turn, "speaker": u.speaker, "quote": f"{prev.text} {u.text}"})
        e.setdefault("ev_pol", []).append(pol)
        e["flags"].add("'it' refers to the condition named for a relative in the previous sentence - verify")
    def finish(d, fam):
        out = []
        for e in d.values():
            pols = set(e["polarities"])
            flags = sorted(e["flags"])
            if "present" in pols and "denied" in pols:
                st, flags = "needs_verification", flags + ["conflicting statements"]
            elif pols == {"denied"}:
                st = "denied"
            elif "present" in pols:
                st = "present"
            else:
                st = "uncertain"
            if fam:
                flags = [f for f in flags if "family member" not in f] + ["relative's condition - not the patient's"]
            if st in ("present", "denied"):      # a reply that did not address this condition ("No diabetes." to "diabetes or BP?") is not evidence for it
                keep = [q for q, p in zip(e["evidence"], e["ev_pol"]) if p == st]
                e["evidence"] = keep or e["evidence"]
            dur = e.get("duration")
            timing = (f"{dur[0]} ago" if dur[2] else f"for {dur[0]}") if (dur and st == "present") else (e["timing"] or NOT_MENTIONED)
            out.append({"name": e["name"], "name_kn": e["name_kn"], "status": st, "timing": timing,
                        "duration": _field(dur[0], [_quote(dur[1])]) if (dur and st == "present") else _field(),
                        "evidence": _dedupe_ev(e["evidence"]), "flags": flags, "needs_verification": st in ("needs_verification", "uncertain") or (bool(flags) and not fam)})
        return out
    history = finish(cond, False)
    # hospital / clinic visits (patient statements in the past tense)
    seen = set()
    for u in units:
        if u.mode in ("ignored", "question_by_patient") or u.question:
            continue
        if any(rx.search(u.norm) for rx in _HOSP_RX) and any(p in u.norm for p in map(normalize, L.PAST_CUES)):
            if u.text in seen:
                continue
            seen.add(u.text)
            m = _first_match(_HOSP_RX, u.norm)
            neg = has_negation(clause_of(u.norm, m.start()))
            history.append({"name": "hospital/clinic visit" + (" (denied)" if neg else ""), "name_kn": "ಆಸ್ಪತ್ರೆ/ಕ್ಲಿನಿಕ್ ಭೇಟಿ", "status": "denied" if neg else "present",
                            "timing": "past", "duration": _field(), "evidence": [_quote(u)], "flags": _flags(u), "needs_verification": bool(_flags(u))})
    # earlier episodes of the same kind of symptom ("I had a cough last year")
    prior_rx = re.compile(r"\b(?:last year|years? ago|months? ago|previously|earlier this year)\b|ಕಳೆದ ವರ್ಷ|ಹಿಂದೆ")
    for u in units:
        if u.speaker == ASHA or u.mode == "ignored" or u.question or u.mode == "question_by_patient" or u.reaction:
            continue
        pm = _prior_episode(u)
        if not pm:
            continue
        for sym in _syms_in(u.norm):
            sm = _first_match(_SYM_RX[sym], u.norm)
            if has_negation(clause_of(u.norm, sm.start())):
                continue
            history.append({"name": f"previous episode: {sym}", "name_kn": f"ಹಿಂದಿನ ತೊಂದರೆ: {sym}", "status": "present",
                            "timing": pm.group(0), "duration": _field(), "evidence": [_quote(u)], "flags": _flags(u), "needs_verification": bool(_flags(u))})
    return history, finish(family, True)


# ---- medications
def _is_allergen_context(u: Unit) -> bool:
    n = u.norm
    return (any(normalize(t) in n for t in L.ALLERGY_TERMS)
            and not any(normalize(k) in n for k in L.INTAKE_VERBS))




























# ---- allergies
_ALLERGEN_RX = {**{c: [term_regex(t) for t in terms] for c, (_k, _c, terms) in L.ANTIBIOTICS.items()},
                **{c: [term_regex(t) for t in terms] for c, (_k, terms) in L.OTHER_MEDICINES.items()},
                "egg": [term_regex("egg"), term_regex("ಮೊಟ್ಟೆ")], "milk": [term_regex("milk"), term_regex("ಹಾಲು")],
                "peanut": [term_regex("peanut"), term_regex("ಕಡಲೆಕಾಯಿ")], "dust": [term_regex("dust"), term_regex("ಧೂಳು")],
                "penicillin": [term_regex("penicillin"), term_regex("ಪೆನಿಸಿಲಿನ್")],
                "sulfa drugs": [term_regex("sulfa"), term_regex("sulpha"), term_regex("ಸಲ್ಫಾ")]}


_OTHER_ALLERGY_RE = re.compile(r"\b(?:no|not any|nothing)\s+(?:other|else|more)\b|\bnot (?:allergic )?to anything else\b|\bno\b.{0,20}\bother\b|ಬೇರೆ ಯಾವುದೇ?\s*(?:ಅಲರ್ಜಿ|ಔಷಧ)?\s*ಇಲ್ಲ|ಬೇರೆ.{0,15}ಇಲ್ಲ")


def _extract_allergies(units: list[Unit]) -> dict:
    reported, denied, unclear, other_denied = [], [], [], []
    for u in units:
        if u.mode == "ignored":
            # allergy question answered with a hedge ("not sure", "maybe a rash once"): never read as "no allergy"
            if u.speaker == ASHA and u.question and _first_match(_ALLERGY_RX, u.norm):
                reply = _next_patient_first_sentence(units, u)
                if reply is not None and has_uncertainty(reply.norm) and not YES_RE.search(reply.norm):
                    unclear.append({"evidence": _quote(reply), "reason": "tentative answer to allergy question"})
            continue
        m = _first_match(_ALLERGY_RX, u.norm)
        if not m:
            continue
        pol = _polarity(u, m.start())
        allergens = [c for c, rxs in _ALLERGEN_RX.items() if _first_match(rxs, u.norm)]
        ev = _quote(u)
        if pol == "denied":
            denied.append(ev)
            if _OTHER_ALLERGY_RE.search(u.norm):
                other_denied.append(ev)       # "No other allergy": denies everything EXCEPT what was already reported
        elif pol == "present" and allergens:
            reported.append({"allergen": ", ".join(allergens), "evidence": ev, "flags": _flags(u)})
        else:
            unclear.append({"evidence": ev, "reason": "allergy mentioned but the allergen/answer could not be determined"
                            if pol == "present" else "tentative wording"})
    reactions, seen_r = [], set()
    reported_units = {r["evidence"]["quote"] for r in reported}
    for u in units:
        r = u.reaction
        if not r or _quote(u)["quote"] in reported_units:
            continue
        key = (r["historical"], r["medicine"], tuple(r["symptoms"]))
        if key in seen_r:
            continue
        seen_r.add(key)
        reactions.append({"kind": "historical" if r["historical"] else "current", "medicine": r["medicine"] or "not identified",
                          "symptoms": r["symptoms"] or ["reaction"], "timing": r["timing"] or ("recent" if not r["historical"] else NOT_MENTIONED),
                          "status": "needs_verification", "evidence": _quote(u),
                          "flags": _flags(u) + (["medicine inferred from 'the tablets' referring to the only medicine named earlier - verify"] if r.get("medicine_inferred") else []),
                          "medicine_inferred": bool(r.get("medicine_inferred")),
                          "note": "patient-reported reaction after a medicine; not a confirmed allergy and the cause is not established - verify with a healthcare professional"})
    general_denied = [d for d in denied if d not in other_denied]      # "I have no allergy" (everything) vs "no OTHER allergy" (everything except what was reported)
    if reported and general_denied:
        status = "needs_verification"          # a real contradiction: allergy reported AND "no allergies"
    elif reported:
        status = "reported"
    elif denied and not unclear:
        status = "denied"
    elif unclear or denied:
        status = "needs_verification"
    else:
        status = "not_mentioned"
    if reactions and status == "not_mentioned":
        status = "reaction_reported"
    elif reactions and status == "denied":
        # a reaction was reported: "no other allergy" is consistent with it; a blanket "no allergy" is not
        status = "reaction_reported" if other_denied and not general_denied else "needs_verification"
    value = {"not_mentioned": NOT_MENTIONED,
             "reaction_reported": ("Reaction(s) reported - not a confirmed allergy; other allergies denied by the patient" if other_denied
                                   else "Reaction(s) reported - not a confirmed allergy; no explicit allergy answer"),
             "reported": "; ".join(r["allergen"] for r in reported),
             "denied": "Patient stated no allergies",
             "needs_verification": NEEDS_VERIFICATION}[status]
    return {"status": status, "value": value, "reported": reported, "denied_evidence": denied, "unclear": unclear, "reactions": reactions,
            "other_allergies_denied": bool(other_denied) and not general_denied, "other_denied_evidence": other_denied,
            "confirmed_allergy": ("reported_by_patient" if reported else "denied" if status == "denied" else "not_established" if reactions else "not_mentioned"),
            "evidence": _dedupe_ev([r["evidence"] for r in reported] + denied + [x["evidence"] for x in unclear] + [x["evidence"] for x in reactions])}


# ---- advice / referral / follow-up / investigations
_META_LINE_RE = re.compile(r"\btest case\b|^\s*language\s*:|^\s*(?:asha worker\s*[-–]\s*)?patient conversation\b", re.I)
_CHITCHAT_RE = re.compile(r"\blet me\b|\bi(?:'ll| will| am going to)\b|\bthank|ನಮಸ್ಕಾರ|ಧನ್ಯವಾದ|ಹೇಗಿದ್ದೀರ")
_DONT_RE = re.compile(r"ಬೇಡಿ|ಬೇಡ\b|\bdo not\b|\bdon't\b|\bavoid\b|\bnever\b")
_MEDWORD_RE = re.compile(r"ಮಾತ್ರೆ|ಔಷಧ|ಔಷಧಿ|antibiotic|ಆಂಟಿಬಯೋಟಿಕ್|\b(?:tablets?|medicines?|medication|pills?|capsules?)\b")


_CONNECTIVE_RE = re.compile(r"\W*(?:ಆದ್ದರಿಂದ|ಹಾಗಾಗಿ|ಅದಕ್ಕೆ|ಅದಕ್ಕಾಗಿ|so\b|therefore|hence|that is why|because of this)")


def _extract_advice(units: list[Unit]) -> list[dict]:
    out, seen = [], set()
    adv_norm = [normalize(c) for c in L.ADVICE_CUES]
    for u in units:
        if u.speaker == PATIENT:
            continue
        if _META_LINE_RE.search(u.text):
            continue            # a title / metadata line is not something the ASHA said
        if u.question and "?" in u.text:
            continue  # a question is not advice
        flags = []
        if u.speaker == UNKNOWN:
            flags.append("speaker unknown - cannot confirm this was advice from the ASHA/clinician")
        n = u.norm
        kinds = []
        if re.search(L.FOLLOWUP_RE, n):
            kinds.append("follow_up")
        ref_m = next((m for m in (term_regex(c).search(n) for c in L.REFERRAL_CUES if c != "doctor") if m), None)
        # negation is checked only in the clause holding the referral cue ("...stopped it without consulting the doctor, I recommend you contact a professional")
        if ref_m and any(a in n for a in map(normalize, L.REFERRAL_ACTION)) and not has_negation(_comma_segment(n, ref_m.start())):
            kinds.append("referral")
        if re.search(L.EMERGENCY_RE, n):
            kinds.insert(0, "emergency")
        if re.search(L.BRING_RE, n):
            kinds.append("bring_documents")
        n_inv = re.sub(r"test case\s*\d*", " ", n)
        if any(c in n_inv for c in map(normalize, L.INVESTIGATION_CUES)) and not _CHITCHAT_RE.search(n):
            kinds.append("investigation")
        first_person_only = bool(re.search(r"\b(?:i|my|me|we|our)\b", n)) and not re.search(r"\byou(?:r)?\b|\bplease\b", n)
        if _DONT_RE.search(n) and _MEDWORD_RE.search(n) and any(c in n for c in adv_norm) and not first_person_only:
            kinds.append("caution")          # "do not take the leftover antibiotic tablets on your own"
        if not kinds and _CHITCHAT_RE.search(n) and not re.search(r"ನೀವು|\byou\b", n):
            continue            # greetings / thanks / "let me ..." are conversation, not advice
        if not kinds and first_person_only and u.speaker == UNKNOWN:
            continue            # first-person narration with no speaker label ("I took some tablet from the shop") is not advice
        if not kinds and any(c in n for c in adv_norm) and not (u.question and "?" in u.text and u.speaker == ASHA and not any(c in n for c in ("ಮಾಡಿ", "should"))):
            kinds.append("advice")
        elif "advice" not in kinds and any(c in n for c in adv_norm) and not kinds:
            kinds.append("advice")
        if not kinds:
            continue
        if u.speaker == ASHA and u.mode in ("confirmed", "denied"):
            continue  # a patient-history question, not advice
        key = (u.turn, u.text)
        if key in seen:
            continue
        seen.add(key)
        text, ev = u.text, [_quote(u)]
        if _CONNECTIVE_RE.match(n) and u.i > 0 and units[u.i - 1].turn == u.turn and units[u.i - 1].speaker == u.speaker:
            prev = units[u.i - 1]          # "Therefore it must be checked properly." only makes sense with the sentence before it
            text = f"{prev.text} {u.text}"
            ev = [{"turn": u.turn, "speaker": u.speaker, "quote": text}]
        if "bring_documents" in kinds:
            kinds.remove("bring_documents")
            kinds.insert(1 if "emergency" in kinds else 0, "bring_documents")
        cond = re.match(r"\s*(?:if|when|in case)\s+(.+?),", n) or re.search(r"\b(?:if|in case|when)\s+(.+?)\s*[.!]*$", n)
        out.append({"kind": kinds[0], "kinds": kinds, "text": text, "speaker": u.speaker, "evidence": ev, "flags": flags,
                    "urgency": "prompt" if re.search(L.URGENT_RE, n) else None, "condition": cond.group(1) if (cond and "emergency" in kinds) else None,
                    "needs_verification": bool(flags) and u.speaker != ASHA})
    return out


# ---- verification list
def _collect_verification(tr: Transcript, r: dict) -> list[dict]:
    items = []
    for note in tr.notes:
        items.append({"field": "Transcript", "reason": note, "evidence": []})
    def add(field, reason, ev):
        items.append({"field": field, "reason": reason, "evidence": ev[:2]})
    for k, f in r["patient"].items():
        if f["status"] == "needs_verification":
            add(f"Patient {k}", "; ".join(f["flags"]), f["evidence"])
    for s in r["symptoms"]:
        if s["needs_verification"]:
            add(f"Symptom: {s['name']}", "; ".join(s["flags"]) or s["status"], s["evidence"])
    for h in r["history"]:
        if h["needs_verification"]:
            add(f"History: {h['name']}", "; ".join(h["flags"]) or h["status"], h["evidence"])
    for m in r["medications"]:
        if m["needs_verification"]:
            add(f"Medicine: {m['name']}", "; ".join(m["flags"] + m["conflicts"]) or m["status"], m["evidence"])
        for k in ("dose", "frequency", "duration"):
            if m[k]["status"] == "needs_verification":
                add(f"Medicine: {m['name']} - {k}", "; ".join(m[k]["flags"]), m[k]["evidence"])
    for x in r["allergies"].get("reactions", []):
        add(f"Reaction ({x['kind']}): {x['medicine']} - {', '.join(x['symptoms'])}", x["note"], [x["evidence"]])
    if r["allergies"]["status"] == "needs_verification":
        add("Allergies", "allergy statement unclear or conflicting", r["allergies"]["evidence"])
    for a in r["advice"]:
        if a["needs_verification"]:
            add("Advice", "; ".join(a["flags"]), a["evidence"])
    return items
