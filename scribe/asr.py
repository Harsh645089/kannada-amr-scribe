"""Speech-to-text back-ends.

* ``faster-whisper`` (default): CTranslate2 Whisper, runs on CPU. ``language="kn"`` forces Kannada.
  Model ids: "small" / "medium" / "large-v3" (downloaded from the Hugging Face hub on first use —
  needs internet ONCE), or a local directory of a CTranslate2-converted fine-tuned model.
* ``transformers``: any Hugging Face ASR checkpoint via ``pipeline("automatic-speech-recognition")``
  (e.g. an Indic fine-tuned Whisper). Needs ``pip install transformers torch``.

IMPORTANT (accuracy): published evaluations show off-the-shelf Whisper performs poorly on
real clinical Kannada speech (see docs/DATASETS.md). Treat every transcript as a draft that the
user must review on the Transcript page. Segments with low confidence are flagged.

No medical vocabulary "prompt" is injected by default: biasing the decoder towards drug names
could make it *write drug names that were never spoken*.
"""
from __future__ import annotations

import math
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from .segment import Segment

# Default chosen from measurements on real Kannada speech (docs/ROUND10.md): int8 CTranslate2 conversion of
# vasista22/whisper-kannada-small (IIT Madras, Apache-2.0). Stock multilingual Whisper (tiny/base/small) returned Latin/Urdu script or garbled text.
DEFAULT_MODEL = "ukta-app/whisper-kannada-ct2"

SUPPORTED_EXT = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac", ".wma", ".mp4", ".webm"}
LOW_LOGPROB = -1.0
HIGH_NO_SPEECH = 0.6
HIGH_COMPRESSION = 2.4


class ASRError(RuntimeError):
    pass


@dataclass
class ASRResult:
    segments: list[Segment]
    language: str
    duration: float
    backend: str
    model: str
    warnings: list[str] = field(default_factory=list)
    quality: dict[str, Any] = field(default_factory=dict)

    def info(self) -> dict[str, Any]:
        return {"backend": self.backend, "model": self.model, "language": self.language,
                "duration_s": round(self.duration, 1), "warnings": self.warnings,
                "quality": self.quality or quality_summary(self.segments)}


def convert_to_wav(path: str, out_dir: Optional[str] = None) -> str:
    """Convert any supported audio to 16 kHz mono WAV with ffmpeg (returns new path)."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXT:
        raise ASRError(f"Unsupported audio format '{ext}'. Use one of: {', '.join(sorted(SUPPORTED_EXT))}")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise ASRError("Audio file is missing or empty.")
    ffmpeg = shutil.which("ffmpeg")
    out_dir = out_dir or tempfile.mkdtemp(prefix="scribe_audio_")
    out = os.path.join(out_dir, os.path.splitext(os.path.basename(path))[0] + "_16k.wav")
    if not ffmpeg:
        return _convert_with_pyav(path, out)
    proc = subprocess.run([ffmpeg, "-y", "-i", path, "-ar", "16000", "-ac", "1", "-vn", out],
                          capture_output=True, text=True)
    if proc.returncode != 0 or not os.path.exists(out):
        raise ASRError(f"ffmpeg could not decode the audio: {proc.stderr[-300:]}")
    return out


def _convert_with_pyav(path: str, out: str) -> str:
    """Fallback when the ffmpeg command is not installed: decode with PyAV (bundled with faster-whisper)."""
    try:
        import wave
        import av
    except ImportError as e:
        raise ASRError("ffmpeg is not installed and the PyAV fallback is unavailable. Install ffmpeg "
                       "(e.g. `winget install ffmpeg` / `sudo apt install ffmpeg` / `brew install ffmpeg`).") from e
    try:
        resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
        with av.open(path) as container, wave.open(out, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
            stream = next((st for st in container.streams if st.type == "audio"), None)
            if stream is None:
                raise ASRError("The file contains no audio track.")
            for frame in container.decode(stream):
                for rf in resampler.resample(frame):
                    w.writeframes(bytes(rf.planes[0])[: rf.samples * 2])
            for rf in resampler.resample(None):          # flush
                w.writeframes(bytes(rf.planes[0])[: rf.samples * 2])
    except ASRError:
        raise
    except Exception as e:
        raise ASRError(f"Could not decode the audio file (is it a valid recording?): {e}") from e
    return out


def dominant_script(text: str) -> str:
    """kannada / latin / arabic / other - which writing system most letters of an ASR transcript use."""
    import re
    counts = {"kannada": len(re.findall(r"[ಀ-೿]", text)), "latin": len(re.findall(r"[A-Za-z]", text)),
              "arabic": len(re.findall(r"[؀-ۿ]", text))}
    best = max(counts, key=counts.get)
    return best if counts[best] else "other"


def _is_real_whisper(model) -> bool:
    try:
        from faster_whisper import WhisperModel
        return isinstance(model, WhisperModel)
    except ImportError:
        return False


def _speech_chunks(audio, max_s: float) -> list[tuple[int, int]]:
    """Speech regions (sample offsets) cut at pauses, each at most max_s seconds (Silero VAD shipped with faster-whisper)."""
    try:
        from faster_whisper.vad import VadOptions, get_speech_timestamps
        ts = get_speech_timestamps(audio, VadOptions(min_silence_duration_ms=300, max_speech_duration_s=max_s, speech_pad_ms=200))
        return [(t["start"], t["end"]) for t in ts if t["end"] - t["start"] > 1600]
    except Exception:
        return []


def _wav_array(wav_path: str):
    """Read our 16 kHz mono 16-bit WAV into float32 samples. faster-whisper accepts an array directly, which avoids its own
    PyAV-based loader (that loader breaks with PyAV >= 15: "unexpected keyword argument 'metadata_errors'")."""
    import wave
    import numpy as np
    with wave.open(wav_path, "rb") as w:
        if w.getframerate() != 16000 or w.getsampwidth() != 2 or w.getnchannels() != 1:
            return wav_path                      # not ours: let faster-whisper decode it
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
    return pcm.astype(np.float32) / 32768.0


def audio_duration(wav_path: str) -> float:
    """Length in seconds of a 16 kHz WAV written by convert_to_wav (0.0 if unreadable)."""
    try:
        import wave
        with wave.open(wav_path, "rb") as w:
            return w.getnframes() / float(w.getframerate() or 1)
    except Exception:
        return 0.0


LONG_AUDIO_S = 20 * 60        # longer recordings are allowed but get a warning (time + drift in speaker turns)
MAX_AUDIO_S = 90 * 60         # hard limit to avoid hour-long hangs on a laptop CPU


def quality_summary(segments: list[Segment]) -> dict[str, Any]:
    """Overall ASR confidence: mean segment confidence (exp(avg_logprob)) and share of low-confidence segments."""
    confs = [s.confidence for s in segments if s.confidence is not None]
    low = sum(bool(s.low_confidence) for s in segments)
    ratio = (low / len(segments)) if segments else 0.0
    mean = (sum(confs) / len(confs)) if confs else None
    level = "unknown" if mean is None else ("low" if (mean < 0.45 or ratio > 0.3) else "medium" if (mean < 0.6 or ratio > 0.1) else "ok")
    return {"mean_confidence": round(mean, 3) if mean is not None else None, "low_confidence_segments": low,
            "segments": len(segments), "low_ratio": round(ratio, 3), "level": level}


def load_faster_whisper(model_size: str = DEFAULT_MODEL, device: str = "auto", compute_type: str = "int8"):
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise ASRError("faster-whisper is not installed: pip install faster-whisper") from e
    try:
        return WhisperModel(model_size, device=device, compute_type=compute_type, cpu_threads=max(1, (os.cpu_count() or 4)))
    except Exception as e:  # network / disk / bad model id
        raise ASRError(
            f"Could not load Whisper model '{model_size}'. The first run needs internet to download it "
            f"(or pass a local model directory). Details: {e}") from e


def _segment_from_fw(seg: Any) -> Segment:
    avg_lp = getattr(seg, "avg_logprob", None)
    conf = math.exp(avg_lp) if avg_lp is not None else None
    low = bool(
        (avg_lp is not None and avg_lp < LOW_LOGPROB)
        or getattr(seg, "no_speech_prob", 0.0) > HIGH_NO_SPEECH
        or getattr(seg, "compression_ratio", 0.0) > HIGH_COMPRESSION
    )
    return Segment(text=seg.text.strip(), start=float(seg.start), end=float(seg.end),
                   confidence=conf, low_confidence=low, speaker="Speaker 1", speaker_inferred=True)


def transcribe_faster_whisper(audio_path: str, language: Optional[str] = "kn", model_size: str = DEFAULT_MODEL,
                              device: str = "auto", compute_type: str = "int8", beam_size: int = 5,
                              model: Any = None, progress: Optional[Callable[[float], None]] = None,
                              chunk_s: Optional[float] = 8.0) -> ASRResult:
    wav = convert_to_wav(audio_path)
    dur = audio_duration(wav)
    if dur > MAX_AUDIO_S:
        shutil.rmtree(os.path.dirname(wav), ignore_errors=True)
        raise ASRError(f"The recording is {dur / 60:.0f} minutes long; the limit is {MAX_AUDIO_S // 60} minutes. "
                       "Split it into one file per conversation.")
    try:
        model = model or load_faster_whisper(model_size, device, compute_type)
        lang = None if language in (None, "auto") else language
        audio = _wav_array(wav)
        chunks = _speech_chunks(audio, chunk_s) if (chunk_s and _is_real_whisper(model) and not isinstance(audio, str)) else None
        segments: list[Segment] = []
        if chunks:
            # Short chunks cut at pauses: the Kannada fine-tuned model skipped about 2/3 of the words of a real 72 s conversation when
            # given 30 s windows (WER 0.73), and recovered them with <= 8 s chunks (WER 0.28) - see docs/ROUND10.md.
            total = len(audio) / 16000.0
            info = None
            for a0, a1 in chunks:
                # greedy decoding per short chunk was both faster and more accurate than beam 5 here (CER 0.07 vs 0.09, 2.5x vs 5.8x real time)
                seg_iter, info = model.transcribe(audio[a0:a1], language=lang, task="transcribe", beam_size=1, vad_filter=False,
                                                  condition_on_previous_text=False, initial_prompt=None, without_timestamps=True)
                off = a0 / 16000.0
                for seg in seg_iter:
                    if seg.text.strip():
                        sg = _segment_from_fw(seg)
                        sg.start, sg.end = round(sg.start + off, 2), round(sg.end + off, 2)
                        segments.append(sg)
                if progress and total:
                    progress(min(0.999, a1 / 16000.0 / total))
            info = type("Info", (), {"duration": total, "language": getattr(info, "language", lang or "auto")})()
        else:
            seg_iter, info = model.transcribe(
                audio, language=lang, task="transcribe", beam_size=beam_size, vad_filter=True,
                condition_on_previous_text=False,   # reduces repetition/hallucination loops
                initial_prompt=None,
            )
            for seg in seg_iter:
                if seg.text.strip():
                    segments.append(_segment_from_fw(seg))
                if progress and getattr(info, "duration", 0):
                    progress(min(1.0, seg.end / info.duration))
    except ASRError:
        raise
    except Exception as e:
        raise ASRError(f"Transcription failed: {e}") from e
    finally:
        shutil.rmtree(os.path.dirname(wav), ignore_errors=True)
    warnings = []
    if not segments:
        warnings.append("No speech was detected. Check the recording or try a different file.")
    q = quality_summary(segments)
    if q["low_confidence_segments"]:
        warnings.append(f"{q['low_confidence_segments']} of {len(segments)} segments have low ASR confidence — verify against the audio.")
    if q["level"] == "low":
        warnings.append("Overall transcription confidence is LOW. Medicine names, numbers and negations may be wrong: "
                        "listen to the recording and correct the transcript on page 2 before using the report.")
    script = dominant_script(" ".join(s.text for s in segments))
    if language == "kn" and segments and script not in ("kannada", "other"):
        warnings.append(f"Whisper '{model_size}' returned the Kannada speech in {script.title()} script, not Kannada script. "
                        "Measured on real Kannada audio, off-the-shelf tiny/base/small models do this or produce garbled text "
                        "(docs/ROUND10.md). Re-type the transcript on page 2, or use an Indic fine-tuned model (backend='transformers').")
    if dur > LONG_AUDIO_S:
        warnings.append(f"Long recording ({dur / 60:.0f} min): speaker turns are more likely to drift - check the speaker column.")
    if progress:
        progress(1.0)
    res = ASRResult(segments, getattr(info, "language", language or "auto"), float(getattr(info, "duration", 0.0) or dur),
                    "faster-whisper", str(model_size), warnings)
    res.quality = q
    return res


def transcribe_transformers(audio_path: str, model_id: str, language: str = "kannada", device: int = -1) -> ASRResult:
    try:
        from transformers import pipeline  # type: ignore
    except ImportError as e:
        raise ASRError("transformers/torch not installed: pip install transformers torch") from e
    wav = convert_to_wav(audio_path)
    try:
        asr = pipeline("automatic-speech-recognition", model=model_id, device=device, chunk_length_s=30)
        out = asr(wav, return_timestamps=True, generate_kwargs={"language": language, "task": "transcribe"})
    except Exception as e:
        raise ASRError(f"Transformers ASR failed for '{model_id}': {e}") from e
    finally:
        shutil.rmtree(os.path.dirname(wav), ignore_errors=True)
    segs = []
    for ch in out.get("chunks") or [{"text": out.get("text", ""), "timestamp": (None, None)}]:
        a, b = ch.get("timestamp") or (None, None)
        if ch["text"].strip():
            segs.append(Segment(text=ch["text"].strip(), start=a, end=b, speaker="Speaker 1", speaker_inferred=True))
    return ASRResult(segs, language, float(segs[-1].end or 0) if segs else 0.0, "transformers", model_id)


def transcribe(audio_path: str, language: str = "kn", backend: str = "faster-whisper",
               model_size: str = DEFAULT_MODEL, **kw) -> ASRResult:
    if backend == "faster-whisper":
        return transcribe_faster_whisper(audio_path, language, model_size, **kw)
    if backend == "transformers":
        return transcribe_transformers(audio_path, model_size, {"kn": "kannada", "en": "english"}.get(language, language))
    raise ASRError(f"Unknown ASR backend '{backend}'")
