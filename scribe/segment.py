"""ASR segment model plus conversion into the pipeline's Transcript."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Optional

from .transcript import PATIENT, UNKNOWN, ASHA, Transcript, Turn


@dataclass
class Segment:
    text: str
    speaker: str = "Speaker 1"
    start: Optional[float] = None
    end: Optional[float] = None
    confidence: Optional[float] = None
    low_confidence: bool = False
    speaker_inferred: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def segments_to_transcript(segments: list[Segment], roles: dict[str, str] | None = None,
                           language: str = "kn", asr_model: str = "") -> Transcript:
    """Build a Transcript from ASR segments. `roles` maps 'Speaker 1' -> 'ASHA'/'Patient'.

    Unmapped speakers stay UNKNOWN so that advice/patient statements are never attributed on a guess.
    """
    tr = Transcript(source="audio", language=language, asr_model=asr_model)
    for i, s in enumerate(segments):
        role = (roles or {}).get(s.speaker, UNKNOWN)
        tr.turns.append(Turn(idx=i, speaker=role, text=s.text, start=s.start, end=s.end,
                             confidence=s.confidence,
                             speaker_source="heuristic-gap" if role != UNKNOWN else "unknown",
                             display_label=s.speaker))
    if any(s.low_confidence for s in segments):
        tr.notes.append("Some segments have low ASR confidence; verify them against the audio.")
    if not roles:
        tr.notes.append("Speaker roles not confirmed yet - assign Speaker 1/2 to ASHA/Patient on the Transcript page.")
    return tr
