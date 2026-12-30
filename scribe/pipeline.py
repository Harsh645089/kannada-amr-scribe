"""High-level API used by the UI, tests and evaluation scripts."""
from __future__ import annotations

from . import amr as amr_mod
from .extractor import extract
from . import schema, verify as verify_mod
from .report import build_report
from .transcript import Transcript, parse_text


def analyze_transcript(tr: Transcript) -> dict:
    extraction = verify_mod.verify(extract(tr), tr)
    review = amr_mod.review(extraction)
    structured = schema.to_structured(extraction, review, tr)
    return {"extraction": extraction, "amr": review, "structured": structured, "structured_errors": schema.validate(structured)}


def analyze_text(raw: str, speaker_mode: str = "auto") -> dict:
    tr = parse_text(raw, speaker_mode)
    out = analyze_transcript(tr)
    out["transcript"] = tr
    return out


def make_reports(result: dict, status: str = "draft", asr_model: str = "") -> dict:
    return {lang: build_report(result["extraction"], result["amr"], lang, status, asr_model) for lang in ("en", "kn")}


def transcribe_audio(path: str, language: str = "kn", backend: str = "faster-whisper",
                     model_size: str = "ukta-app/whisper-kannada-ct2", model=None, progress=None, use_pyannote_token: str = ""):
    """Audio file -> (Transcript, ASRResult). Speaker roles are *suggested* only (user confirms in the UI)."""
    from . import asr, diarize
    from .segment import segments_to_transcript
    kw = {"model": model, "progress": progress} if backend == "faster-whisper" else {}
    res = asr.transcribe(path, language=language, backend=backend, model_size=model_size, **kw)
    segs = res.segments
    if use_pyannote_token:
        segs = diarize.pyannote_turns(path, segs, use_pyannote_token)
    else:
        segs = diarize.heuristic_turns(segs)
    roles = diarize.suggest_roles(segs)
    tr = segments_to_transcript(segs, roles=None, language=language, asr_model=f"{res.backend}:{res.model}")
    tr.notes.extend(res.warnings)
    return tr, res, roles


def apply_roles(tr: Transcript, mapping: dict[str, str]) -> Transcript:
    """Apply a user-confirmed {'Speaker 1': 'ASHA', ...} mapping to an audio transcript."""
    for t in tr.turns:
        if t.display_label in mapping:
            t.speaker, t.speaker_source = mapping[t.display_label], "labelled"
    tr.notes = [n for n in tr.notes if "not confirmed" not in n]
    return tr
