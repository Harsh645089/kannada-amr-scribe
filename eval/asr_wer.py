"""Measure Kannada ASR word/character error rate (WER/CER) of the chosen Whisper model.

Usage (needs internet once for the model, and ffmpeg):
  python -m eval.asr_wer --audio data/dpisd/audio/kannada/convo_001.mp3 \
         --ref data/dpisd/transcripts/kannada/convo_001.txt --model small
  python -m eval.asr_wer --audio some.wav --ref some.txt --model medium --language kn

Both texts are normalised the same way (NFC, punctuation removed, speaker prefixes dropped) before scoring.
Report the number you actually get; do not quote published figures as your own result.
"""
from __future__ import annotations

import argparse
import re
import unicodedata


def norm(t: str) -> list[str]:
    t = unicodedata.normalize("NFC", t).replace("‌", "").replace("‍", "")
    t = re.sub(r"^\s*(ಆಶಾ|ರೋಗಿ|ASHA|Patient|Doctor|Speaker \d)\s*[:：]", "", t, flags=re.M)
    t = re.sub(r"[^\wಀ-೿\s]", " ", t.lower())
    return t.split()


def edit_distance(a: list, b: list) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def wer(ref: str, hyp: str) -> float:
    r, h = norm(ref), norm(hyp)
    return edit_distance(r, h) / max(1, len(r))


def cer(ref: str, hyp: str) -> float:
    r, h = list("".join(norm(ref))), list("".join(norm(hyp)))
    return edit_distance(r, h) / max(1, len(r))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True); ap.add_argument("--ref", required=True)
    ap.add_argument("--model", default="ukta-app/whisper-kannada-ct2"); ap.add_argument("--language", default="kn")
    a = ap.parse_args()
    from scribe import asr
    res = asr.transcribe(a.audio, language=a.language, model_size=a.model)
    hyp = " ".join(s.text for s in res.segments)
    ref = open(a.ref, encoding="utf-8").read()
    print(f"model={a.model} duration={res.duration:.0f}s WER={wer(ref, hyp):.3f} CER={cer(ref, hyp):.3f}")
    print("\nHYPOTHESIS:\n", hyp)
