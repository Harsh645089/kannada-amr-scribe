"""Dedicated medication extraction component.

Input : the sentence "units" built by ``scribe.extractor`` (speaker, polarity, replies, reaction links).
Output: one record per medicine with the attributes kept SEPARATE:
        name / name confidence, dose, frequency, duration prescribed, duration actually taken,
        missed doses, current status (+ temporal context) and reason for stopping.
Rules (see docs/ARCHITECTURE.md):
  * a medicine named only inside a past reaction ("rash after penicillin years ago") is not a medicine course;
  * a medicine mentioned only as part of a past episode ("antibiotics last year") is *historical*, not current use;
  * a frequency ("once daily") is never a duration, and a missed day is never a duration;
  * when the patient gives different values for the same attribute, ALL of them are kept (status "conflicting").
"""
from __future__ import annotations

import difflib
import re

from . import lexicon as L
from .textutil import normalize, term_regex
from .extractor import (
    ASHA,
    NEEDS_VERIFICATION,
    NOT_MENTIONED,
    PATIENT,
    UNKNOWN,
    Unit,
    _ABX_RX,
    _ABX_TERMS,
    _GENERIC_ABX_RX,
    _GENERIC_MED_RX,
    _OTHER_RX,
    _blank,
    _dedupe_ev,
    _durations,
    _field,
    _first_match,
    _flags,
    _has_med_context,
    _is_allergen_context,
    _polarity,
    _quote,
)
from . import extractor as _x

_NAME_UNSURE_RE = re.compile(r"(?:not sure|do not remember|don't remember|cannot remember|can't remember|do not know|don't know|unsure|forgot)\s+(?:of |about |what )?(?:the |its )?(?:exact )?name"
                             r"|name (?:was|is) (?:something|not clear|unclear)|\bsounded\b|something like|similar to|\bi (?:think|guess|believe) (?:it|that|this)? ?(?:was|is|might)\b|\bmaybe (?:it was|the name)|\bperhaps it was\b|\bit might (?:have )?(?:be|been)\b|\bbut (?:i am|i'm) not sure\b|ಹೆಸರು (?:ನೆನಪಿಲ್ಲ|ಗೊತ್ತಿಲ್ಲ|ಸರಿಯಾಗಿ)|ಅಂತ ಏನೋ")


_HEDGE_BEFORE_RE = re.compile(r"\b(?:maybe|perhaps|possibly|probably)\s+(?:an?\s+|the\s+|it was\s+)?(?:\w+\s+)?$")      # hedge word right before the medicine name


# amount taken per administration ("one tablet", "2 capsules", "half a tablet", "ಒಂದು ಮಾತ್ರೆ"): separate from strength (mg) and from frequency
_AMOUNT_UNITS = r"(?:tablets?|tabs?|capsules?|caps?|pills?|spoons?|teaspoons?|tsp|sachets?|drops?|ಮಾತ್ರೆ(?:ಗಳು)?|ಕ್ಯಾಪ್ಸೂಲ್(?:ಗಳು)?|ಚಮಚ)"
_AMOUNT_RE = re.compile(r"(?<![\w.])((?:a\s+)?half(?:\s+a)?|quarter|\d+(?:\.\d+)?|one|two|three|four|an?|ಒಂದು|ಎರಡು|ಮೂರು|ನಾಲ್ಕು|ಅರ್ಧ)\s+" + _AMOUNT_UNITS + r"(?![\w\u0C80-\u0CFF])")
_MAX_AMOUNT = {"drop": 40}          # per administration; anything else (tablets, capsules, spoons, sachets) at most 4


def _amount_match(text: str):
    """The first PLAUSIBLE amount-per-administration. 'Azithral 500 tablets' names the 500 strength, it is not 500 tablets
    per dose, so a count above the limit is never an amount (the strength stays Not mentioned: no unit was said)."""
    for m in _AMOUNT_RE.finditer(text):
        n = re.match(r"\d+(?:\.\d+)?", m.group(1))
        if n:
            unit = "drop" if re.search(r"drop", m.group(0)) else "other"
            if float(n.group(0)) > _MAX_AMOUNT.get(unit, 4):
                continue
        return m
    return None


_MISSED_RE = re.compile(r"\b(?:miss(?:ed|ing)?|skip(?:ped|ping)?|forgot(?:ten)?(?:\s+to\s+take)?)\s+(?:(?:an?|one|two|three|four|five|\d+)\s+)(?:days?|doses?)\b"
                        r"|(?:ಒಂದು|ಎರಡು|ಮೂರು|\d+)\s*(?:ದಿನ|ಡೋಸ್)\s*(?:ಮರೆತೆ|ಮರೆತು|ಮಿಸ್)")


_MED_QUESTION_RE = re.compile(r"\bhow (?:many|long|often|much)\b|\bdos(?:e|age)\b|strength|tablet|medicine|medication|antibiotic|syrup|capsule|injection|prescri|\bstop|finish|course|\bdays?\b|times|morning|night|\btake\b|taking|taken|\bgave\b|given"
                              r"|ಎಷ್ಟು|ಔಷಧ|ಮಾತ್ರೆ|ಡೋಸ್|ದಿನ|ಸಲ|ಹೆಸರು|ತೆಗೆದುಕೊ|ತಗೊ|ನಿಲ್ಲಿಸ|ಬರೆದು|ಕೊಟ್ಟ"
                              r"|\b(?:tagond|tagol|tagot|tegeduko|maatre|matre|aushadhi|oushadhi|eshtu|dina|sala|nils|nillis|kottru|bardu)\w*")
# ---- where did the tablets come from?  (all plain regexes; each is tested in tests/test_testcase1.py)
_LEFTOVER_RE = re.compile(r"left\s?over|(?:tablets|pills|medicines?|capsules|antibiotics?)\s+(?:were |was )?(?:remaining|still (?:at|in) (?:the )?home|(?:left|kept|lying) (?:at|in) (?:the )?home)|\bremaining (?:\w+ )?(?:tablets|pills|medicine|capsules)|\b(?:spare|extra|old) (?:tablets|pills|capsules|antibiotics?)|(?:from|of) (?:the )?(?:last|previous|earlier|old) (?:time|illness|course|prescription)|(?:kept|stored) at home"
                          r"|\b(?:that|which) (?:were|was|we had|i had|had been|were lying|was lying|were kept|was kept) (?:already )?(?:at|in) (?:the |our |my )?(?:home|house)\b"
                          r"|\b(?:we|i) (?:already )?had (?:at|in) (?:the |our |my )?(?:home|house)\b|\b(?:already|lying) (?:at|in) (?:the |our |my )?(?:home|house)\b"
                          r"|\bfrom (?:the |our |my )?(?:home|house) (?:stock|supply|box)\b|maneli idda|maneyalli idda|ulididda"
                          r"|\b(?:was|were|had) (?:some |a few |\w+ )?(?:\w+ )?left (?:from|after|over from)\b|\bleft (?:from|after) (?:his|her|their|my|our|the|a|an) (?:\w+'s )?(?:\w+ )?(?:illness|course|treatment|prescription|fever|infection|time)\b"
                          r"|ಉಳಿದಿದ್ದ|ಉಳಿದಿರುವ|ಉಳಿದ\s|ಉಳಿದಿ|ಮನೆಯಲ್ಲಿದ್ದ|ಮನೆಯಲ್ಲಿ ಇದ್ದ|ಮನೇಲಿ ಇದ್ದ|ಮನೇಲಿದ್ದ|ಹಳೆಯ ಮಾತ್ರೆ")
_EARLIER_ILLNESS_RE = re.compile(r"(?:earlier|previous|old|another|different|last|past)\s+(?:illness|disease|infection|problem|fever|time|sickness)|\bfor (?:an? )?(?:earlier|previous|old) \w+|ಹಿಂದಿನ\s*(?:ಕಾಯಿಲೆ|ಬಾರಿ|ಸಲ|ಜ್ವರ)|ಬೇರೆ\s*ಕಾಯಿಲೆ|ಹಿಂದೆ\s*(?:ಬಂದ|ಆಗಿದ್ದ)")
# first-person administration: "I took / I gave (her)" - ಕೊಟ್ಟೆ (I gave), ತಗೊಂಡೆ (I took); Roman "kotte", "tagonde"
_FIRST_PERSON_ADMIN_RE = re.compile(r"\bi (?:took|gave|have given|had given|started|used|have been giving|was giving|am giving)\b|\bwe (?:gave|have given|used|started)\b"
                                    r"|ಕೊಟ್ಟೆ|ಕೊಟ್ಟಿದ್ದೇನೆ|ಕೊಟ್ಟಿದ್ದೀನಿ|ಕೊಟ್ಟೆವು|ತಗೊಂಡೆ|ತೆಗೆದುಕೊಂಡೆ|ಹಾಕಿದೆ|\b(?:kotte|tagonde|tegedukonde)\b")
_SELF_ADMIN_RE = re.compile(r"\b(?:myself|on my own|by myself|own my|without (?:asking|consulting|telling|informing)(?: (?:a |the )?doctor)?)\b|ನಾನೇ|ಸ್ವಂತವಾಗಿ|ಸ್ವಂತ\b|ನನ್ನಷ್ಟಕ್ಕೆ|ಕೇಳದೆ")
# ASHA asks whether the doctor advised these tablets for the CURRENT illness
_CURRENT_RX_Q_RE = re.compile(r"(?:ವೈದ್ಯರು|ಡಾಕ್ಟರ್|ಡಾಕ್ಟ್ರು|\bdoctor\b|\bdr\b)[^.?!]{0,60}(?:ಈಗಿನ|ಈ ಬಾರಿ|ಈ ಸಲ|ಈಗ|ಪ್ರಸ್ತುತ|\bcurrent|\bthis time|\bnow\b|\bthis illness)|(?:ಈಗಿನ|ಈ ಬಾರಿ|ಈ ಸಲ|\bcurrent|\bthis time)[^.?!]{0,60}(?:ವೈದ್ಯರು|ಡಾಕ್ಟರ್|\bdoctor\b|prescri)")
_CURRENT_RX_VERB_RE = re.compile(r"ಹೇಳಿ|ಕೊಟ್ಟ|ಬರೆದ|ಸಲಹೆ|\b(?:said|told|advised|prescribed|gave|suggested|asked)\b|prescri")
_RELATIVE_GAVE_RE = re.compile(r"(?:ಭಾವ|ಅಣ್ಣ|ತಮ್ಮ|ಅಕ್ಕ|ತಂಗಿ|ಮಾವ|ಅತ್ತೆ|ಚಿಕ್ಕಪ್ಪ|ದೊಡ್ಡಪ್ಪ|ನೆರೆಮನೆ|ಪಕ್ಕದ ಮನೆ|ಸಂಬಂಧಿ)\w*[^.?!]{0,40}(?:ಕೊಟ್ರು|ಕೊಟ್ಟರು|ಕೊಟ್ಟ)"
                               r"|\b(?:neighbour|neighbor|relative|brother|sister|cousin|uncle|aunt|friend|brother-in-law)\b[^.?!]{0,40}\bgave\b")
_GAVE_3P_RE = re.compile(r"ತಗೊಳ್ಳಿ\s*ಅಂದ್ರು|ತೆಗೆದುಕೊಳ್ಳಿ\s*ಅಂದ್ರು|ಕೊಟ್ರು|ಕೊಟ್ಟರು|ಕೊಟ್ಟಿದ್ದಾರೆ|ಕೊಟ್ಟಿದ್ರು|ಬರೆದು\s*ಕೊಟ್ರು|ಬರೆದುಕೊಟ್ಟ|\b(?:kottru|kotru|kottidru|kottiddare|bardu kottru)\b"
                         r"|\b(?:they|he|she|doctor|dentist|hospital|clinic)\s+(?:gave|wrote|prescribed|put me on|started)\b|\bthey wrote\b|\bwrote on the paper\b|\bwhat (?:treatment|medicine) did they give\b")
_PRESCRIBER_RE = re.compile(r"ಡಾಕ್ಟರ್|ಡಾಕ್ಟ್ರು|ವೈದ್ಯ|ಆಸ್ಪತ್ರೆ|ಆರೋಗ್ಯ ಕೇಂದ್ರ|ಕ್ಲಿನಿಕ್|\b(?:doctor|dr|dentist|hospital|clinic|phc|chc|aspatre\w*|clinic ge)\b")
_REASON_THEREFORE_RE = re.compile(r"ಆದ್ದರಿಂದ|ಅದಕ್ಕೆ|ಅದಕ್ಕಾಗಿ|ಹಾಗಾಗಿ|ಹಾಗಾಗಿ|ಅದಕ್ಕೇ|\b(?:so|therefore|hence|that is why|that's why)\b")
_REASON_CATEGORY = [(re.compile(r"ಕಡಿಮೆ|ಗುಣ|ಹುಷಾರ|ಸರಿ ಆ|better|improv|reduc|subsid|felt well|recover"), "symptoms improved"),
                    (re.compile(r"side effect|vomit|nausea|rash|itch|ಸೈಡ್ ಎಫೆಕ್ಟ್|ವಾಂತಿ"), "side effect / reaction"),
                    (re.compile(r"ran out|finished the (?:strip|packet)|no more|ಮುಗಿದು"), "ran out"),
                    (re.compile(r"expensive|cost|money|afford|ದುಬಾರಿ|ಹಣ"), "cost"),
                    (re.compile(r"forgot|ಮರೆತ"), "forgot")]
_HIST_MED_RE = re.compile(r"ಚಿಕ್ಕವನಿದ್ದಾಗ|ಚಿಕ್ಕವಳಿದ್ದಾಗ|ಸಣ್ಣವನಿದ್ದಾಗ|ಸಣ್ಣವಳಿದ್ದಾಗ|ಚಿಕ್ಕಂದಿನಲ್ಲಿ|ಹೋದ ವರ್ಷ|\b(?:hoda|kalada) varsha\b|\blast (?:winter|summer)\b|\b(?:years?|decades?)\s+ago\b|\blast\s+year\b|\bas a child\b|\bchildhood\b|\blong (?:time )?ago\b|\bpreviously\b|\bin the past\b"
                          r"|ವರ್ಷ(?:ಗಳ)?\s*ಹಿಂದೆ|ಕಳೆದ\s*ವರ್ಷ|ಹಿಂದಿನ\s*ವರ್ಷ")
_ANAPHORIC_TIME_RE = re.compile(r"\bat that time\b|\bback then\b|\bthat time\b|\bduring that (?:time|episode|illness)\b|ಆ ಸಮಯದಲ್ಲಿ")
_CORRECTION_RE = re.compile(r"\b(?:actually|i mean|i meant|sorry|correction|no wait|rather|let me correct)\b|ಅಲ್ಲ,|ಕ್ಷಮಿಸಿ")
_RESTART_RE = re.compile(r"\b(?:restart|resum|re-start)\w*|\b(?:started|began|took|taking)\s+(?:it\s+)?again\b")


def _freq_key(v: str):
    """Canonical key so that 'once daily' and 'one time a day' agree but 'once daily' and 'twice a day' conflict."""
    n = v.lower()
    if re.search(r"\b(?:thrice|three times|3 times)\b", n):
        return 3
    if re.search(r"\b(?:four times|4 times)\b", n):
        return 4
    if (re.search(r"\b(?:twice|two times|2 times|eradu|yeradu)\b", n) or ("morning" in n and re.search(r"night|evening", n))
            or re.search(r"bel(?:i|a)gg?e.*(?:raatri|ratri|sanje)", n)):
        return 2
    if re.search(r"\b(?:once|one time|1 time|daily|every day|a day)\b", n):
        return 1
    return re.sub(r"\s+", " ", n)


def _dose_key(v: str):
    return re.sub(r"\s+", "", v.lower())


def _is_historical_unit(u: Unit, units: list) -> bool:
    """A sentence belongs to a past episode when it says so itself, or refers back ('at that time') to a sentence that does."""
    if _HIST_MED_RE.search(u.norm):
        return True
    if _ANAPHORIC_TIME_RE.search(u.norm) and u.i > 0:
        prev = units[u.i - 1] if u.i - 1 < len(units) else None
        return bool(prev and prev.turn == u.turn and _HIST_MED_RE.search(prev.norm))
    return False


def _find_abx(u: Unit):
    """Return list of (canon_or_None, matchobj, fuzzy_flag)."""
    if u.reaction and u.reaction["historical"]:   # "rash after penicillin a few years ago": a past reaction, not a medicine course
        return []
    if _is_allergen_context(u):      # "penicillin allergy" is an allergen, not a medicine the patient took
        return []
    found, spans = [], []
    for combo, canons in L.COMBINATIONS.items():            # "Norflox-TZ" = norfloxacin + tinidazole
        for m in term_regex(combo).finditer(u.norm):
            if any(not (m.end() <= s or m.start() >= e) for s, e in spans):
                continue
            spans.append((m.start(), m.end()))
            found.extend((c, m, False) for c in canons)
    for rx, canon in _ABX_RX:
        for m in rx.finditer(u.norm):
            if any(not (m.end() <= s or m.start() >= e) for s, e in spans):
                continue
            spans.append((m.start(), m.end()))
            found.append((canon, m, False))
    for rx in _GENERIC_ABX_RX:
        for m in rx.finditer(u.norm):
            if any(not (m.end() <= s or m.start() >= e) for s, e in spans):
                continue
            spans.append((m.start(), m.end()))
            found.append((None, m, False))
    # fuzzy: unknown, drug-like tokens close to a known antibiotic spelling -> flagged
    known = list(_ABX_TERMS)
    for tok_m in re.finditer(r"[a-zಀ-೿]{6,}", u.norm):
        if any(not (tok_m.end() <= s or tok_m.start() >= e) for s, e in spans):
            continue
        tok = tok_m.group(0)
        close = difflib.get_close_matches(tok, [k for k in known if (k[0] < "{") == (tok[0] < "{")], n=1, cutoff=0.86)
        if close:
            spans.append((tok_m.start(), tok_m.end()))
            found.append((_ABX_TERMS[close[0]], tok_m, True))
    return sorted(found, key=lambda f: f[1].start())


def extract_medications(units: list[Unit]) -> list[dict]:
    entries: dict[str, dict] = {}
    # pass 1: antibiotics
    abx_units = []
    for u in units:
        if u.mode == "ignored" and u.speaker == ASHA:
            continue
        for canon, m, fuzzy in _find_abx(u):
            abx_units.append((u, canon, m, fuzzy))
    named_unit_ids = {u.i for u, c, *_ in abx_units if c}
    abx_units = [t for t in abx_units if t[1] or t[0].i not in named_unit_ids]       # "an antibiotic, maybe azithromycin": the generic word and the name are one mention
    abx_unit_ids = {u.i for u, *_ in abx_units}
    unnamed_units = _unnamed_med_units(units, abx_unit_ids)      # "the doctor gave me some tablets"
    merged_unnamed: set[int] = set()
    consumed: set[int] = set()
    for idx, (u, canon, m, fuzzy) in enumerate(abx_units):
        key = canon or "(antibiotic - name not mentioned)"
        pol = _polarity(u, m.start())
        near = []
        name_unsure = canon is not None and (bool(_NAME_UNSURE_RE.search(u.norm)) or bool(_HEDGE_BEFORE_RE.search(u.norm[:m.start()])))
        if name_unsure:      # "not sure of the name, it sounded like X": the doubt is about the NAME, not about whether it was taken
            near = [(v, p) for v, p in unnamed_units if abs(v.i - u.i) <= 2 and abs(v.turn - u.turn) <= 1]
            if near and pol == "uncertain":
                pol = "present"
        e = entries.setdefault(key, {
            "name": canon or NOT_MENTIONED, "name_kn": L.ANTIBIOTICS[canon][0] if canon else "ಹೆಸರು ಉಲ್ಲೇಖಿಸಿಲ್ಲ",
            "is_antibiotic": True, "drug_class": L.ANTIBIOTICS[canon][1] if canon else NOT_MENTIONED,
            "named": canon is not None, "polarities": [], "evidence": [], "flags": set(),
            "dose": None, "frequency": None, "duration": None, "prescribed": set(),
            "stopped": [], "current": [], "taken": [], "not_taken": [], "completed": [], "reason": None, "units": [],
        })
        e["units"].append(u.i)
        e["hist_n" if _is_historical_unit(u, units) else "cur_n"] = e.get("hist_n" if _is_historical_unit(u, units) else "cur_n", 0) + 1
        e["fuzzy_only"] = e.get("fuzzy_only", True) and fuzzy
        e["name_unsure_n" if name_unsure else "name_sure_n"] = e.get("name_unsure_n" if name_unsure else "name_sure_n", 0) + 1
        e["name_ev"] = e.get("name_ev") or _quote(u)
        if canon is None:      # "maybe it was an antibiotic": the doubt is about the CLASS, and later merged generic mentions must not hide it
            e["abx_unsure_n" if pol == "uncertain" else "abx_sure_n"] = e.get("abx_unsure_n" if pol == "uncertain" else "abx_sure_n", 0) + 1
        e["polarities"].append(pol)
        e["evidence"].append(_quote(u))
        for v, p in near:    # the sentence that says a medicine was given belongs to this (possibly mis-named) medicine, not to a second entry
            merged_unnamed.add(v.i)
            e["evidence"].append(_quote(v))
            if p == "present":
                e["polarities"].append("present")
            _fill_details(e, v, None)
        for f in _flags(u):
            e["flags"].add(f)
        if fuzzy:
            e["flags"].add(f"spelling uncertain: heard '{m.group(0)}' - verify drug name")
        if pol == "denied":
            continue
        # window of patient units following (and including) the mention
        nxt = abx_units[idx + 1][0].i if idx + 1 < len(abx_units) and abx_units[idx + 1][1] != canon else len(units)
        # the next 10 patient sentences (ASHA questions in between do not use up the window), stopping at the next different antibiotic
        limit = nxt if nxt > u.i else len(units)
        # ASHA's yes/no question that the patient confirmed ("Did you stop after two days?" -> "Yes") is part of the patient's report
        window = [v for v in units[max(u.i - 1, 0):limit] if (v.speaker in (PATIENT, UNKNOWN) or v.i == u.i
                                                            or (v.speaker == ASHA and v.mode == "confirmed" and v.reply is not None and _MED_QUESTION_RE.search(v.norm)))]
        pre = [v for v in window if v.i < u.i]
        post = [v for v in window if v.i >= u.i][:14]
        cut = next((v.i for v in units[u.i + 1:limit] if v.speaker == ASHA and not _MED_QUESTION_RE.search(v.norm)), None)
        post = [v for v in post if cut is None or v.i < cut]       # the clinician moved to another topic: later numbers are not about this medicine
        window = pre + post
        # include earlier sentence of same turn only when it is clearly about intake
        window = [v for v in window if v.i >= u.i or (v.turn == u.turn and _has_med_context(v))]
        # an earlier sentence that names a different medicine belongs to that medicine, not this one
        window = [v for v in window if v.i == u.i or not any(k != (canon or "(antibiotic)") for _p, k in _med_mentions(v))]
        window = [v for v in window if v.i == u.i or not v.reaction]      # a sentence about a reaction is not about the course
        window.sort(key=lambda v: (v.i != u.i, v.i < u.i, abs(v.i - u.i)))   # own sentence first, then following, then preceding
        if _is_historical_unit(u, units):
            window = [v for v in window if v.i == u.i]        # a past episode takes no details from the current consultation
        for v in window:
            linked = v.i == u.i or _has_med_context(v)
            how = None if linked else "from a neighbouring sentence - verify it refers to this antibiotic"
            before = (len(e.get("_dur_all", [])), len(e.get("_vals", {}).get("dose", [])), len(e.get("_vals", {}).get("frequency", [])))
            _fill_details(e, v, how, (canon or "(antibiotic)", m.start()) if v.i == u.i else None,
                          prev=units[v.i - 1] if v.i > 0 and units[v.i - 1].turn == v.turn else None)
            if v.i != u.i and before != (len(e.get("_dur_all", [])), len(e.get("_vals", {}).get("dose", [])), len(e.get("_vals", {}).get("frequency", []))):
                consumed.add(v.i)                              # e.g. "I took one tablet morning and night" belongs to the named antibiotic
    # "I took them for two days and stopped. The fever reduced a little." - the patient's very next sentence (same turn) that gives a
    # reason category (improved / side effect / ran out / cost / forgot) is the reported reason; flagged because the link is by position
    for e in entries.values():
        if not e["stopped"] or e["reason"]:
            continue
        for sev in e["stopped"]:
            su = next((v for v in units if v.turn == sev["turn"] and v.speaker in (PATIENT, UNKNOWN) and v.text in sev["quote"]), None)
            nx = units[su.i + 1] if su is not None and su.i + 1 < len(units) else None
            if nx is not None and nx.turn == su.turn and not nx.question and any(rx.search(nx.norm) for rx, _c in _REASON_CATEGORY):
                e["reason"], e["_reason_ev"], e["_reason_next"] = _quote(nx), [sev, _quote(nx)], True
                e["evidence"].append(_quote(nx))
                break
    # "the tablets" / "the medicine" (no name, no class) right after an antibiotic was discussed refers to THAT antibiotic: one
    # medicine mentioned twice is one record, never an extra "unnamed other medicine"
    live = [e for e in entries.values() if not (e.get("hist_n") and not e.get("cur_n"))]
    if len(live) == 1:
        e = live[0]
        for v, p in unnamed_units:
            if v.i not in merged_unnamed and v.i not in consumed and p != "denied" and any(abs(v.i - j) <= 14 for j in e["units"]):
                merged_unnamed.add(v.i)
                e["evidence"].append(_quote(v))
                if p == "present":
                    e["polarities"].append("present")
                _fill_details(e, v, None)
    none_key = "(antibiotic - name not mentioned)"
    if none_key in entries:      # a generic "antibiotic" mention next to a mis-heard name is the same course
        for k2, e2 in entries.items():
            if k2 != none_key and e2.get("name_unsure_n") and not e2.get("name_sure_n") and any(abs(i - j) <= 3 for i in e2["units"] for j in entries[none_key]["units"]):
                _merge_entries(e2, entries.pop(none_key))
                break
    for e in entries.values():
        if e["prescribed"] or ({"leftover", "self_admin"} & e.get("src", set())):
            continue
        for ui in e["units"]:
            u0 = units[ui]
            q0 = next((v for v in reversed(units[:ui]) if v.speaker == ASHA and v.turn == u0.turn - 1), None)
            if not _GAVE_3P_RE.search(u0.norm) and not (q0 is not None and _GAVE_3P_RE.search(q0.norm)):
                continue                       # "ಏನು medicine ಕೊಟ್ರು?" (what did they give?) -> the answer names what was given
            ctx_units = [v for v in units[max(0, ui - 8):ui] if v.turn >= u0.turn - 3]
            pv = next((v for v in reversed(ctx_units) if _PRESCRIBER_RE.search(v.norm) and not _x.NEG_PRESCRIBER_RE.search(v.norm)
                       and not (v.speaker == ASHA and v.mode == "denied")), None)
            if pv is not None:
                e["prescribed"].add("prescribed")
                e.setdefault("_presc_ev", []).extend([_quote(pv), _quote(u0)])
                e["flags"].add("prescriber taken from the preceding sentence (doctor / clinic / hospital) - verify")
                break
    # "Did the doctor advise these tablets for the CURRENT illness?" -> yes / no
    for v in units:
        if v.speaker == ASHA and v.reply is not None and v.mode in ("confirmed", "denied") and _CURRENT_RX_Q_RE.search(v.norm) and _CURRENT_RX_VERB_RE.search(v.norm):
            near = [e for e in entries.values() if any(abs(v.i - j) <= 12 for j in e["units"])]
            if len(near) == 1:
                _tag(near[0], "current_rx_yes" if v.mode == "confirmed" else "current_rx_no", _quote(v))
    for key, e in entries.items():
        pols = set(e["polarities"])
        stopped, current, not_taken, taken = e["stopped"], e["current"], e["not_taken"], e["taken"]
        if e.get("name_unsure_n") and not e.get("name_sure_n"):
            e["flags"].add("name unconfirmed - patient was not sure of the medicine name")
        if e.get("abx_unsure_n") and not e.get("abx_sure_n"):
            e["flags"].add("patient unsure whether the tablets were an antibiotic")
        flags = sorted(e["flags"])
        conflicts = []
        if stopped and current:
            conflicts.append("reported as both currently taken and stopped")
        if len(e["prescribed"]) > 1 and {"prescribed", "self"} <= {p for p in e["prescribed"]} and not ({"leftover", "earlier_illness"} & e.get("src", set())):
            conflicts.append("both prescribed and self-obtained mentioned")
        durs = {d[0] for d in e["_dur_all"]} if "_dur_all" in e else set()
        if pols == {"denied"}:
            status = "denied"
        elif stopped and current:
            status = "needs_verification"
        elif stopped:
            status = "stopped"
        elif e["completed"] and current:
            status = "needs_verification"
        elif e["completed"]:
            status = "completed"
        elif current:
            status = "current"
        elif not_taken and not taken:
            status = "denied"
        elif "uncertain" in pols and "present" not in pols:
            status = "uncertain"
        elif taken or "present" in pols:
            status = "taken_past_or_unclear"
        else:
            status = "unclear"
        e["temporal_context"] = "historical" if (e.get("hist_n") and not e.get("cur_n")) else "current_episode"
        if e["temporal_context"] == "historical" and status in ("taken_past_or_unclear", "current", "stopped", "completed", "unclear"):
            status = "historical"                  # a past episode is not current medicine use
        e["conflicts"] = conflicts
        e["status"] = status
        e["flags"] = flags
        e["source"] = _source(e)
        e["prescribed_value"] = (e["source"]["summary"] if e["source"]["detailed"] else NOT_MENTIONED if not e["prescribed"] else
                                 "Prescribed / given by doctor or clinic (as reported)" if e["prescribed"] == {"prescribed"} else
                                 "Self-obtained / pharmacy / leftover (as reported)" if e["prescribed"] == {"self"} else
                                 NEEDS_VERIFICATION + " (both prescribed and self-obtained mentioned)")
        e["needs_verification"] = bool(flags or conflicts or status in ("needs_verification", "uncertain", "unclear")) and e["temporal_context"] != "historical"
    abx = [_finalise_med(e) for e in entries.values()]
    for e, rec in zip(entries.values(), abx):
        _mark_unknown_attributes(e, rec, units)

    # pass 2: other medicines
    others: dict[str, dict] = {}
    denied_units = [v for v, p in unnamed_units if p == "denied" and v.i not in merged_unnamed]
    unnamed_units = [(v, p) for v, p in unnamed_units if v.i not in merged_unnamed and v.i not in consumed and p != "denied"]
    for u in units:
        if u.mode == "ignored" or u.question and u.speaker == ASHA:
            continue
        if u.reaction and u.reaction["historical"]:
            continue
        for canon, rxs in _OTHER_RX.items():
            m = _first_match(rxs, u.norm)
            if m:
                pol = _polarity(u, m.start())
                e = others.setdefault(canon, {"name": canon, "name_kn": L.OTHER_MEDICINES[canon][0], "is_antibiotic": False,
                                              "polarities": [], "evidence": [], "flags": set(), "dose": None, "frequency": None, "duration": None})
                e["polarities"].append(pol)
                e["evidence"].append(_quote(u))
                e["flags"].update(_flags(u))
                _fill_simple(e, u, canon, m.start())
    meds = abx
    for e in others.values():
        pols = set(e["polarities"])
        st = "denied" if pols == {"denied"} else "present" if "present" in pols else "uncertain"
        meds.append({"name": e["name"], "name_kn": e["name_kn"], "is_antibiotic": False, "drug_class": NOT_MENTIONED, "status": st,
                     "dose": _field(e["dose"][0], [e["dose"][1]]) if e["dose"] else _field(),
                     "frequency": _field(e["frequency"][0], [e["frequency"][1]]) if e["frequency"] else _field(),
                     "duration": _field(e["duration"][0], [e["duration"][1]]) if e["duration"] else _field(),
                     "prescribed": NOT_MENTIONED, "reason_stopped": NOT_MENTIONED, "conflicts": [], "evidence": e["evidence"],
                     "flags": sorted(e["flags"]), "needs_verification": bool(e["flags"]) or st == "uncertain"})
    if unnamed_units:
        meds.append({"name": NOT_MENTIONED, "name_kn": "ಹೆಸರು ಉಲ್ಲೇಖಿಸಿಲ್ಲ", "is_antibiotic": False, "drug_class": NOT_MENTIONED,
                     "status": "unclear", "dose": _field(), "frequency": _field(), "duration": _field(), "prescribed": NOT_MENTIONED,
                     "reason_stopped": NOT_MENTIONED, "conflicts": [], "evidence": [_quote(u) for u, _ in unnamed_units][:3],
                     "flags": ["medicine mentioned without a name"], "needs_verification": True})
    _x_denied = [_quote(v) for v in denied_units]
    for m in meds:       # every record carries the same separated attributes (non-antibiotics have fewer details)
        named = m["name"] != NOT_MENTIONED
        m.setdefault("name_confidence", "confirmed" if named else "unknown")
        m.setdefault("temporal_context", "current_episode")
        m.setdefault("duration_taken", _field())
        m.setdefault("duration_prescribed", _field())
        m.setdefault("missed_doses", [])
        m.setdefault("restarted_after_gap", False)
        m.setdefault("adherence", [])
    return meds, _x_denied


def _unnamed_med_units(units, abx_unit_ids):
    out = []
    for u in units:
        if u.mode == "ignored" or u.question and u.speaker == ASHA:
            continue
        if u.reaction:       # a sentence about a reaction says nothing about how the medicine was taken
            continue
        if u.i not in abx_unit_ids and not any(rx.search(u.norm) for rxs in _OTHER_RX.values() for rx in rxs):
            m = _first_match(_GENERIC_MED_RX, u.norm)
            if m and any(k in u.norm for k in map(normalize, L.INTAKE_VERBS)):
                out.append((u, _polarity(u, m.start())))
    return out


def _merge_entries(a: dict, b: dict):
    a["polarities"] += b["polarities"]
    a["evidence"] += b["evidence"]
    a["flags"] |= b["flags"]
    for k in ("dose", "amount", "frequency", "duration", "reason"):
        a[k] = a.get(k) or b.get(k)
    for k in ("stopped", "current", "taken", "not_taken", "completed"):
        a[k] += b[k]
    a["prescribed"] |= b["prescribed"]
    a.setdefault("_dur_all", []).extend(b.get("_dur_all", []))
    for k in ("missed", "_presc_ev"):
        a.setdefault(k, []).extend(b.get(k, []))
    a["units"] += b["units"]


def _med_mentions(u: Unit) -> list[tuple[int, str]]:
    """(position, key) of every medicine named in a sentence (antibiotics and other medicines)."""
    ms = [(m.start(), canon or "(antibiotic)") for canon, m, _fz in _find_abx(u)]
    for canon, rxs in _OTHER_RX.items():
        m = _first_match(rxs, u.norm)
        if m:
            ms.append((m.start(), canon))
    return sorted(ms)


def _med_slice(u: Unit, key: str, pos: int) -> tuple[str, bool]:
    """The part of a sentence that belongs to one medicine: from its own mention to the next *different* medicine
    (the first medicine also owns the words before it). Returns (text, sentence_has_several_medicines)."""
    ms = _med_mentions(u)
    keys = {k for _p, k in ms}
    if len(keys) < 2:
        return u.norm, False
    begin = 0 if pos == ms[0][0] else pos
    end = min((p for p, k in ms if p > pos and k != key), default=len(u.norm))
    return u.norm[begin:end], True


_PRESC_DUR_CUE = re.compile(r"(prescribed|(?:doctor|dr\.?|clinic|hospital|nurse|pharmacist|he|she)\s+(?:said|told|advised|asked|instructed)|supposed to|instructed|course of|for the next|ಹೇಳಿದ|ಸಲಹೆ|ಬರೆದುಕೊಟ್ಟ)")


def _duration_kind(n: str, pos: int) -> str:
    """'prescribed' when the duration is the length of the course the doctor set, 'remaining' for days still to go, else 'taken'."""
    ctx = re.split(r"\bbut\b|\bhowever\b|,|;|\bthen\b|\bwhile\b|\bwhereas\b", n[:pos])[-1][-50:]
    after = re.split(r"[,;.]", n[pos:])[0][:60]
    if re.search(r"ಇನ್ನೂ\s*$|\b(?:another|more|remaining|left)\s*$", ctx) or re.search(r"^\S+\s+\S+\s+(?:more|left|remaining)\b|ತಗೋಬೇಕು|ತೆಗೆದುಕೊಳ್ಳಬೇಕು|tagobeku", after):
        return "remaining"
    if _PRESC_DUR_CUE.search(ctx) or re.search(r"ತಗೊಳ್ಳಿ|ತೆಗೆದುಕೊಳ್ಳಿ|ತಗೋಳಿ|tagolli|ಅಂದ್ರು|ಅಂದಿದ್ದಾರೆ|ಹೇಳಿದ್ರು|ಹೇಳಿದ್ದಾರೆ", after):
        return "prescribed"
    return "taken"


_BARE_STRENGTH_RE = re.compile(r"[\s-]*(\d{2,4}|ಐನೂರು|ಇನ್ನೂರೈವತ್ತು|ಇನ್ನೂರು|ನೂರು|ಆರುನೂರಿಪ್ಪತ್ತೈದು)(?![\d.])(?!\s*(?:days?|weeks?|months?|years?|times|hours?|rupees|rs|ml|ದಿನ|ವಾರ|ಸಲ|ರೂಪಾಯಿ|ಬಾರಿ))")


def _mention_text(n: str, pos: int) -> str:
    m = re.match(r"[\w\u0C80-\u0CFF-]+", n[pos:])
    return m.group(0) if m else ""


def _fill_simple(e: dict, u: Unit, key: str | None = None, pos: int = 0):
    n = _med_slice(u, key, pos)[0] if key else u.norm
    am = _amount_match(n)
    if am and not e.get("amount"):
        e["amount"] = (am.group(0).strip(), _quote(u), None)
    m = re.search(L.DOSE_RE, n)
    if m:
        e.setdefault("_vals", {}).setdefault("dose", []).append((m.group(0), _quote(u)))
    if m and not e["dose"]:
        e["dose"] = (m.group(0), _quote(u))
    for p in L.FREQ_PATTERNS:
        m = re.search(p, n)
        if m:
            e.setdefault("_vals", {}).setdefault("frequency", []).append((m.group(0), _quote(u)))
        if m and not e["frequency"]:
            e["frequency"] = (m.group(0), _quote(u))
            break
    nd = n
    for p in L.FREQ_PATTERNS + [_MISSED_RE.pattern]:
        nd = re.sub(p, lambda m_: " " * len(m_.group(0)), nd)
    ds = _durations(nd)
    if ds and not e["duration"]:
        e["duration"] = (ds[0][0], _quote(u))


_TOPIC_RX = None


def _about_other_topic(n: str) -> bool:
    """True if a sentence is about a symptom/condition (so a number in it is not an antibiotic detail)."""
    global _TOPIC_RX
    if _TOPIC_RX is None:
        _TOPIC_RX = [term_regex(t) for d in (L.SYMPTOMS, L.CONDITIONS) for _k, v in d.items() for t in v[1]]
    return any(rx.search(n) for rx in _TOPIC_RX)


def _tag(e: dict, tag: str, ev: dict):
    e.setdefault("src", set()).add(tag)
    e.setdefault("_src_ev", []).append(ev)


def _fill_details(e: dict, v: Unit, how: str | None, own: tuple[str, int] | None = None, prev: Unit | None = None):
    n = v.norm
    ev = _quote(v)
    if how and _about_other_topic(n):   # neighbouring sentence about another problem: do not borrow its numbers
        return
    shared = False
    ns = n
    if own is not None:                 # the sentence that names this antibiotic: only the words that belong to it
        ns, shared = _med_slice(v, own[0], own[1])
    am = _amount_match(ns)
    if am and not re.search(r"\bto take\b|\btake (?:a|an|one)\b.{0,12}\bif\b", ns):
        e["amount"] = e.get("amount") or (am.group(0).strip(), ev, how)
    m = re.search(L.DOSE_RE, ns)        # a dose is drug-specific: never borrowed from another drug's part of the sentence
    if m:
        e["dose"] = e["dose"] or (m.group(0), ev, how)
        e.setdefault("_vals", {}).setdefault("dose", []).append((m.group(0), ev))
    elif own is not None and not e["dose"]:
        bm = _BARE_STRENGTH_RE.match(n, own[1] + len(_mention_text(n, own[1])))
        if bm:
            e["dose"] = (f"{bm.group(1)} (unit not stated)", ev, "strength said without a unit (probably mg) - verify on the strip")
    share_note = "shared sentence with another medicine - verify it applies to this one"
    for p in L.FREQ_PATTERNS:
        m = re.search(p, ns) or (re.search(p, n) if shared else None)
        if m:
            e["frequency"] = e["frequency"] or (m.group(0), ev, how or (share_note if not re.search(p, ns) else None))
            e.setdefault("_vals", {}).setdefault("frequency", []).append((m.group(0), ev))
            break
    # durations phrased relatively ("last week") describe the illness, not the course -> only numeric ones
    ds_src, ds_full = ns, n
    for p in L.FREQ_PATTERNS + [_MISSED_RE.pattern]:       # "once a day" is a frequency and "missed one day" is a gap: neither is a duration
        ds_src, ds_full = re.sub(p, lambda m_: " " * len(m_.group(0)), ds_src), re.sub(p, lambda m_: " " * len(m_.group(0)), ds_full)
    ds = [d for d in _durations(ds_src) if re.match(r"[\d.]+ ", d[0])]
    fb = False
    if not ds and shared:
        ds = [d for d in _durations(ds_full) if re.match(r"[\d.]+ ", d[0])]
        fb = bool(ds)
    mm = _MISSED_RE.search(n)
    if mm:
        e.setdefault("missed", []).append((mm.group(0).strip(), ev))
        n = _blank(_MISSED_RE, n)        # "skipped a dose" is a missed dose, not "stopped the medicine"
    if _RESTART_RE.search(n):
        e["restarted"] = ev
    for val, dpos in ds:
        kind = _duration_kind(n, n.find(val.split()[0]) if False else (dpos if not fb else dpos))
        e.setdefault("_dur_all", []).append((val, ev, kind, how or (share_note if fb else None)))
    n_presc = re.sub(r"(?:ಡಾಕ್ಟರ್\s*|doctor\s*)?(ಚೀಟಿ|ಪ್ರಿಸ್ಕ್ರಿಪ್ಶನ್|prescription)\s*(?:ಏನೂ\s*|ಏನು\s*|ಯಾವುದೂ\s*|yenu\s*)?(ಇಲ್ಲದೆ|ಇಲ್ಲದ|ಇರಲಿಲ್ಲ|ಇಲ್ಲ|illa)|without (a )?prescription|\b(?:have|had|has|got)\s+no\s+prescription|\b(?:do not|don't|did not|didn't)\s+have\s+(?:a\s+)?prescription", " ", n)
    if _x.NEG_PRESCRIBER_RE.search(n_presc):          # "the doctor did not prescribe it" is the opposite of a prescription
        n_presc = _blank(_x.NEG_PRESCRIBER_RE, n_presc)
        e["prescribed"].add("self"); e["evidence"].append(ev); e.setdefault("_presc_ev", []).append(ev)
        _tag(e, "current_rx_no", ev)
    if any(c in n_presc for c in map(normalize, L.PRESCRIBED_CUES)) or re.search(L.PRESCRIBED_RE, n_presc):
        e["prescribed"].add("prescribed"); e["evidence"].append(ev); e.setdefault("_presc_ev", []).append(ev)
    if _RELATIVE_GAVE_RE.search(n):
        e["prescribed"].add("self"); e["evidence"].append(ev); e.setdefault("_presc_ev", []).append(ev)
    if any(c in n for c in map(normalize, L.SELF_MED_CUES)):
        e["prescribed"].add("self"); e["evidence"].append(ev); e.setdefault("_presc_ev", []).append(ev)
    if _LEFTOVER_RE.search(n):
        _tag(e, "leftover", ev); e["evidence"].append(ev)
        if _FIRST_PERSON_ADMIN_RE.search(n_presc) and not re.search(L.PRESCRIBED_RE, n_presc):
            _tag(e, "self_admin", ev)        # "the old syrup was at home, I gave her that": leftover given by the patient / caregiver
    if _EARLIER_ILLNESS_RE.search(n):
        _tag(e, "earlier_illness", ev)
    if _SELF_ADMIN_RE.search(n_presc):
        _tag(e, "self_admin", ev)
    if any(c in n for c in map(normalize, L.STOPPED_CUES)):
        e["stopped"].append(ev); e["evidence"].append(ev)
        if re.search(r"\b(?:myself|on my own|by myself|without (?:asking|consulting|telling|informing))\b|ನಾನೇ|ಕೇಳದೆ", n):
            e.setdefault("self_stopped", ev)
        if not e["reason"]:
            if any(c in n for c in map(normalize, L.REASON_CUES)):
                e["reason"] = ev
            elif prev is not None and _REASON_THEREFORE_RE.search(n) and any(rx.search(prev.norm) for rx, _c in _REASON_CATEGORY):
                # "Fever reduced slightly. So I stopped." - the reason is the sentence BEFORE the 'so'; both are kept as evidence
                e["reason"] = _quote(prev)
                e["_reason_ev"] = [_quote(prev), ev]
                e["evidence"].append(_quote(prev))
    elif e["stopped"] and not e["reason"] and any(c in n for c in map(normalize, L.REASON_CUES)):
        e["reason"] = ev
        e["evidence"].append(ev)
    if any(c in n for c in map(normalize, L.COMPLETED_CUES)) and not any(c in n for c in map(normalize, L.STOPPED_CUES)):
        e["completed"].append(ev); e["evidence"].append(ev)
    if any(c in n for c in map(normalize, L.CURRENT_CUES)):
        e["current"].append(ev); e["evidence"].append(ev)
    if any(c in n for c in map(normalize, L.NOT_TAKEN_CUES)):
        e["not_taken"].append(ev); e["evidence"].append(ev)
    elif re.search(r"(took|taken|had\b|ತಗೊಂಡೆ|ತಗೊಂಡಿದ್ದೆ|ತಗೊಂಡಿದ್ದೇನೆ|ತಗೊಂಡ|ತೆಗೆದುಕೊಂಡೆ|ತೆಗೆದುಕೊಂಡಿದ್ದೆ|ತೆಗೆದುಕೊಂಡಿದ್ದೇನೆ)", n):
        e["taken"].append(ev)


def _source(e: dict) -> dict:
    """Where the tablets came from, kept as separate facts: previously prescribed / leftover / self-administered / current prescription."""
    src, pres = e.get("src", set()), e["prescribed"]
    leftover, earlier = "leftover" in src, "earlier_illness" in src
    prev_presc = "prescribed" in pres
    self_adm = "self_admin" in src or "self" in pres
    cur = "no" if "current_rx_no" in src else "yes" if "current_rx_yes" in src else "not_reported"
    detailed = bool({"leftover", "earlier_illness", "current_rx_no", "current_rx_yes"} & src)
    if leftover:
        typ = "leftover_self_administered" if self_adm else "leftover"
    elif "self" in pres and not prev_presc:
        typ = "self_obtained"
    elif prev_presc:
        typ = "prescribed"
    else:
        typ = "not_mentioned"
    base = "Leftover tablets" if leftover else ("Self-obtained" if typ == "self_obtained" else "Prescribed by a doctor" if prev_presc else "Source not mentioned")
    if prev_presc and leftover:
        base += " from an earlier prescription" + (" (earlier illness)" if earlier else "")
    elif earlier:
        base += " (earlier illness)"
    if self_adm and leftover and not prev_presc:
        base = "Self-administered leftover medicine" + (" (earlier illness)" if earlier else "") + " - no prescription reported"
    elif self_adm and (leftover or typ == "self_obtained"):
        base += ", self-administered"
    tail = {"no": "; no current prescription (patient said the doctor did not advise these tablets for the current illness)",
            "yes": "; doctor advised these tablets for the current illness (as reported)",
            "not_reported": "; current prescription: not reported"}[cur]
    return {"type": typ, "previously_prescribed": prev_presc, "prescribed_for": "earlier illness" if earlier else None, "leftover": leftover,
            "self_administered": self_adm, "current_prescription": cur, "detailed": detailed,
            "summary": base + tail + " (patient-reported)", "evidence": _dedupe_ev(e.get("_src_ev", []) + e.get("_presc_ev", []))}


def _canon_freq(value: str) -> str:
    """Kannada / numeric frequency text -> plain English ('ದಿನಕ್ಕೆ ಎರಡು ಬಾರಿ' -> 'twice daily'); English text is left as spoken."""
    rm = re.search(r"\b(ondu|eradu|yeradu|mooru|moru|naalku|nalku|\d)\s+(?:sala|saari|baari|bari|hottu|time)\b", value.lower())
    if rm and not re.search(r"\b(?:times?|daily|a day)\b", value.lower()):     # Roman-script Kannada ("dinakke eradu sala")
        k = {"ondu": 1, "eradu": 2, "yeradu": 2, "mooru": 3, "moru": 3, "naalku": 4, "nalku": 4}.get(rm.group(1)) or int(rm.group(1))
        return {1: "once daily", 2: "twice daily", 3: "three times daily", 4: "four times daily"}.get(k, value)
    if re.search(r"\bbel(?:i|a)gg?e\s+(?:mattu|haagu|and)\s+(?:raatri|ratri|raatre|sanje)\b", value.lower()):
        return "twice daily (morning and night)"
    if value.isascii() and not re.fullmatch(r"[0-3]\s*-\s*[0-3]\s*-\s*[0-3](?:\s*-\s*[0-3])?", value):
        return value
    n = value
    if re.search(r"ಎರಡು\s*(?:ಬಾರಿ|ಸಲ|ಟೈಮ್)|\b2\s*-?\s*times|\b[01]\s*-\s*[01]\s*-\s*[01]$", n) and not re.search(r"ಮೂರು|ಒಂದು\s*(?:ಬಾರಿ|ಸಲ)", n):
        pass
    k = None
    if re.search(r"ಮೂರು\s*(?:ಬಾರಿ|ಸಲ|ಟೈಮ್)|\b3\s*times", n):
        k = "three times daily"
    elif re.search(r"ನಾಲ್ಕು\s*(?:ಬಾರಿ|ಸಲ|ಟೈಮ್)|\b4\s*times", n):
        k = "four times daily"
    elif re.search(r"ಎರಡು\s*(?:ಬಾರಿ|ಸಲ|ಟೈಮ್)|\b2\s*times", n):
        k = "twice daily"
    elif re.search(r"ಒಂದು\s*(?:ಬಾರಿ|ಸಲ|ಟೈಮ್)|ದಿನಕ್ಕೆ\s*ಒಂದು|\b1\s*time", n):
        k = "once daily"
    else:
        m = re.fullmatch(r"([0-3])\s*-\s*([0-3])\s*-\s*([0-3])(?:\s*-\s*([0-3]))?", n)
        if m:
            tot = sum(int(x) for x in m.groups() if x)
            k = {1: "once daily", 2: "twice daily", 3: "three times daily", 4: "four times daily"}.get(tot)
            if k:
                return f"{k} ({n})"
    return k or value


# ---- "the patient was asked and does not know" is different from "never discussed"
_UNKNOWN_RE = re.compile(r"ಗೊತ್ತಿಲ್ಲ|ಗೊತ್ತಿಲ|ನೆನಪಿಲ್ಲ|ನೆನಪಿಲ|ತಿಳಿದಿಲ್ಲ|ತಿಳಿದಿಲ|ಮರೆತ|\b(?:do not|don't|dont|doesn't|does not|did not|didn't|cannot|can't) (?:know|remember|recall)\b|\bnot sure\b|\bno idea\b|\bforgot(?:ten)?\b|\bunknown\b")
_STRENGTH_WORD_RE = re.compile(r"\bmgs?\b|\bmcg\b|ಎಂಜಿ|ಮಿಲಿಗ್ರಾಂ|\bstrength\b|\bdosage?\b|ಡೋಸ್|ಡೋಸೇಜ್|ಸ್ಟ್ರೆಂತ್")
_NAME_WORD_RE = re.compile(r"ಹೆಸರು|\bname\b")
_OWN_NAME_RE = re.compile(r"ನನ್ನ\s*ಹೆಸರು|\bmy name\b")


def _mark_unknown_attributes(e: dict, rec: dict, units) -> None:
    """Patient statements such as 'I do not know its name' / 'I do not know how many mg' are recorded as Unknown, with the sentence as evidence.
    Only patient statements about the medicine's own turn neighbourhood count; the value is never guessed."""
    if not e.get("units"):
        return
    lo = min(units[i].turn for i in e["units"]) - 1
    hi = max(units[i].turn for i in e["units"]) + 3
    for u in units:
        if u.speaker != PATIENT or u.question or not (lo <= u.turn <= hi):
            continue
        n = u.norm
        if not _UNKNOWN_RE.search(n) or has_negation_of_unknown(n):
            continue
        if rec["dose"]["status"] == "not_mentioned" and _STRENGTH_WORD_RE.search(n):
            rec["dose"] = {"value": "Unknown (patient does not know)", "status": "unknown", "evidence": [_quote(u)], "flags": []}
        if not rec.get("named") and _NAME_WORD_RE.search(n) and not _OWN_NAME_RE.search(n) and "name_unknown_evidence" not in rec:
            rec["name_unknown_evidence"] = [_quote(u)]


def has_negation_of_unknown(n: str) -> bool:
    return False


def _finalise_med(e: dict) -> dict:
    def pack(t):
        if not t:
            return _field()
        flags = [t[2]] if len(t) > 2 and t[2] else None
        return _field(t[0], [t[1]], flags)
    reason = _field(e["reason"]["quote"], e.get("_reason_ev") or [e["reason"]],
                    ["reason taken from the sentence right after the stop - verify it is the reason"] if e.get("_reason_next") else None) if e["reason"] else (
        _field() if e["status"] in ("stopped", "needs_verification") else {"value": "Not applicable", "status": "not_applicable", "evidence": [], "flags": []})
    if reason["status"] in ("found", "needs_verification") and reason["value"]:
        reason["category"] = next((cat for rx, cat in _REASON_CATEGORY if rx.search(normalize(reason["value"]))), None)
    ev = _dedupe_ev(e["evidence"])
    dall = e.get("_dur_all", [])
    dall = [d for d in dall if d[2] != "remaining"]
    taken = [d for d in dall if d[2] == "taken"]
    presc = [d for d in dall if d[2] == "prescribed"]
    chosen = taken[0] if taken else presc[0] if presc else None
    dur = (chosen[0], chosen[1], chosen[3]) if chosen else e["duration"]
    basis = "taken" if taken else "prescribed" if presc else None
    presc_dur = _field(presc[0][0], [presc[0][1]]) if (taken and presc) else _field()
    tk = sorted({_x._to_days(d[0]) or d[0]: d[0] for d in taken}.values()); pr = sorted({_x._to_days(d[0]) or d[0]: d[0] for d in presc}.values())
    dvals = tk if len(tk) > 1 else pr if len(pr) > 1 else (tk or pr)
    dur_field = pack(dur)
    vals = e.get("_vals", {})
    dose_f, freq_f = pack(e["dose"]), pack(e["frequency"])
    if freq_f["status"] != "not_mentioned" and freq_f["value"]:
        canon_f = _canon_freq(freq_f["value"])
        if canon_f != freq_f["value"]:
            freq_f["original"], freq_f["value"] = freq_f["value"], canon_f
    for fld, key, kf, label in ((dose_f, "dose", _dose_key, "dose"), (freq_f, "frequency", _freq_key, "frequency")):
        cf = _x._conflict_field(vals.get(key, []), kf, label)
        if cf:
            fld.clear(); fld.update(cf)
    taken_conf = _x._conflict_field([(d[0], d[1]) for d in taken], lambda v: _x._to_days(v) or v, "duration")
    presc_conf = _x._conflict_field([(d[0], d[1]) for d in presc], lambda v: _x._to_days(v) or v, "prescribed-duration")
    if taken_conf:
        if any(_CORRECTION_RE.search(a["evidence"][0]["quote"].lower()) for a in taken_conf["alternatives"][1:]):
            taken_conf["flags"].append("a later statement looks like a self-correction - both values are kept")
        dur_field.clear(); dur_field.update(taken_conf)
    elif presc_conf and not taken:
        dur_field.clear(); dur_field.update(presc_conf)
    if presc_conf and taken:
        presc_dur = presc_conf
    if e.get("missed") and dur_field["status"] != "not_mentioned":
        dur_field["flags"] = dur_field["flags"] + ["patient also reported a missed day - the total number of days actually taken is unclear"]
        dur_field["status"] = "needs_verification"
    adherence = []
    if e.get("missed") or e.get("restarted"):
        miss = "; ".join(f"'{t}'" for t, _ in e.get("missed", []))
        note = ("Missed dose/day as reported: " + miss if miss else "") + (("; " if miss else "") + "patient reported restarting" if e.get("restarted") else "")
        adherence.append({"note": note, "evidence": (e["missed"][0][1] if e.get("missed") else e["restarted"])})
    return {"name": e["name"], "name_kn": e["name_kn"], "is_antibiotic": True, "drug_class": e["drug_class"], "named": e["named"],
            "class_uncertain": bool(e.get("abx_unsure_n") and not e.get("abx_sure_n")),
            "name_unconfirmed": bool(e.get("name_unsure_n") and not e.get("name_sure_n")), "name_evidence": [e["name_ev"]] if e.get("name_ev") else [],
            "prescribed_evidence": _dedupe_ev(e.get("_presc_ev", [])), "adherence": adherence,
            "status": e["status"], "dose": dose_f, "amount": pack(e.get("amount")), "frequency": freq_f, "duration": dur_field,
            "temporal_context": e.get("temporal_context", "current_episode"),
            "name_confidence": ("suspected" if (e.get("name_unsure_n") and not e.get("name_sure_n")) or e.get("fuzzy_only") else "confirmed") if e["named"] else "unknown",
            "duration_taken": (_field(taken[0][0], [taken[0][1]]) if len({_x._to_days(d[0]) or d[0] for d in taken}) == 1 else (taken_conf or _field())),
            "duration_prescribed": (_field(presc[0][0], [presc[0][1]]) if len({_x._to_days(d[0]) or d[0] for d in presc}) == 1 else (presc_conf or _field())),
            "missed_doses": [{"text": t, "evidence": q} for t, q in e.get("missed", [])], "restarted_after_gap": bool(e.get("restarted")),
            "duration_basis": basis, "prescribed_duration": presc_dur,
            "prescribed": e["prescribed_value"], "source": e["source"], "reason_stopped": reason, "conflicts": e["conflicts"], "evidence": ev,
            "flags": e["flags"], "needs_verification": e["needs_verification"],
            "stopped_by_patient": e.get("self_stopped"),
            "duration_values": dvals}
