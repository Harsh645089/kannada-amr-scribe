"""Speaker separation.

Whisper-family models do not identify speakers. Practical options implemented here:

1. ``heuristic_turns``  (default, offline): groups ASR segments into turns using pauses and
   question marks and alternates two anonymous speakers ("Speaker 1"/"Speaker 2"). These labels
   are *guesses* (``speaker_inferred=True``); the UI asks the user to map them to ASHA/Patient.
2. ``pyannote_turns``   (optional): real neural diarization with ``pyannote.audio`` (needs
   ``pip install pyannote.audio`` and a Hugging Face token with access to the gated model
   ``pyannote/speaker-diarization-3.1``). NOT exercised in the sandbox this project was built in.
3. ``suggest_roles``: suggests which anonymous speaker is the ASHA worker (the one who asks more
   questions). It is only a suggestion; roles become trusted only after the user confirms.
"""
from __future__ import annotations

import re
from collections import defaultdict
from typing import Optional

from .segment import Segment

ROLE_ASHA, ROLE_PATIENT = "ASHA", "Patient"

_QUESTION_END = re.compile(r"(\?|ಯಾ|ಯೇ|ವಾ|ರಾ|ತಾ|ಆ)\s*[?.]?\s*$")


def _is_q(text: str) -> bool:
    from .textutil import is_question, normalize, split_sentences
    sents = split_sentences(text.strip())
    return bool(sents) and is_question(normalize(sents[-1]))


def heuristic_turns(segments: list[Segment], pause_s: float = 1.0) -> list[Segment]:
    """Assign alternating anonymous speakers to timestamped ASR segments."""
    out: list[Segment] = []
    spk = 0
    prev: Optional[Segment] = None
    for seg in segments:
        new_turn = prev is None
        if prev is not None:
            gap = (seg.start - prev.end) if (seg.start is not None and prev.end is not None) else 0.0
            if gap >= pause_s or _QUESTION_END.search(prev.text.strip()) or _is_q(prev.text):
                new_turn = True
        if new_turn and prev is not None:
            spk = 1 - spk
        s = Segment(**{**seg.to_dict(), "speaker": f"Speaker {spk + 1}", "speaker_inferred": True})
        # merge consecutive segments of the same speaker into one turn
        if out and out[-1].speaker == s.speaker:
            last = out[-1]
            last.text = f"{last.text} {s.text}".strip()
            last.end = s.end if s.end is not None else last.end
            if s.confidence is not None:
                last.confidence = min(last.confidence, s.confidence) if last.confidence is not None else s.confidence
            last.low_confidence = last.low_confidence or s.low_confidence
        else:
            out.append(s)
        prev = seg
    return out


def pyannote_turns(audio_path: str, segments: list[Segment], hf_token: str,
                   num_speakers: int = 2, pipeline=None) -> list[Segment]:
    """Label ASR segments with pyannote speakers (max temporal overlap)."""
    if pipeline is None:
        try:
            from pyannote.audio import Pipeline  # type: ignore
        except ImportError as e:  # pragma: no cover
            raise RuntimeError("pyannote.audio is not installed (pip install pyannote.audio)") from e
        pipeline = Pipeline.from_pretrained("pyannote/speaker-diarization-3.1", use_auth_token=hf_token)
    diar = pipeline(audio_path, num_speakers=num_speakers)
    spans = [(t.start, t.end, lab) for t, _, lab in diar.itertracks(yield_label=True)]
    names: dict[str, str] = {}
    out: list[Segment] = []
    for seg in segments:
        if seg.start is None or seg.end is None:
            out.append(seg)
            continue
        overlap: dict[str, float] = defaultdict(float)
        for a, b, lab in spans:
            ov = min(seg.end, b) - max(seg.start, a)
            if ov > 0:
                overlap[lab] += ov
        lab = max(overlap, key=overlap.get) if overlap else None
        name = names.setdefault(lab, f"Speaker {len(names) + 1}") if lab else "Speaker 1"
        out.append(Segment(**{**seg.to_dict(), "speaker": name, "speaker_inferred": True}))
    merged: list[Segment] = []
    for s in out:
        if merged and merged[-1].speaker == s.speaker:
            merged[-1].text += " " + s.text
            merged[-1].end = s.end
        else:
            merged.append(s)
    return merged


# cues typical of the ASHA worker's side of the conversation (questions, advice, referral), used when Whisper drops '?'
_ASHA_CUE_RE = re.compile(r"ನಮಸ್ಕಾರ|ಏನು ತೊಂದರೆ|ಎಷ್ಟು ದಿನ|ಯಾವಾಗಿನಿಂದ|ಹೆಸರು ಏನು|ತಗೊಳ್ಳಿ|ಕುಡಿಯಿರಿ|ಹೋಗಿ|ಬನ್ನಿ|ತೋರಿಸಿ|ಆಸ್ಪತ್ರೆ|ಆರೋಗ್ಯ ಕೇಂದ್ರ"
                          r"|\b(?:namaskara|do you|did you|have you|are you|how long|how many|any (?:allergy|other)|please|should|visit|come back|health cent(?:re|er))\b", re.I)
_PATIENT_CUE_RE = re.compile(r"ನನಗೆ|ನಾನು|ತಗೊಂಡೆ|ಇದೆ\b|\b(?:i have|i had|i took|i am|my )\b", re.I)


def _asha_score(text: str) -> float:
    from .textutil import is_question, normalize, split_sentences
    sents = split_sentences(text) or [text]
    qs = sum(is_question(normalize(x)) for x in sents)
    return qs + 0.5 * len(_ASHA_CUE_RE.findall(text)) - 0.5 * len(_PATIENT_CUE_RE.findall(text))


def suggest_roles(segments: list[Segment]) -> dict[str, str]:
    """Suggest {speaker: role}. The speaker who asks more questions / gives advice is proposed as ASHA.
    Only a suggestion: roles become trusted after the user confirms them in the UI."""
    q: dict[str, float] = defaultdict(float)
    speakers: list[str] = []
    for s in segments:
        if s.speaker not in speakers:
            speakers.append(s.speaker)
        q[s.speaker] += _asha_score(s.text)
    if len(speakers) < 2:
        return {sp: ROLE_PATIENT for sp in speakers}
    asha = max(speakers, key=lambda sp: (q[sp], -speakers.index(sp)))
    return {sp: (ROLE_ASHA if sp == asha else ROLE_PATIENT) for sp in speakers}
