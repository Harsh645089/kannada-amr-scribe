"""Rough Kannada-script -> Latin transliteration, used ONLY to score ASR output that came back in Latin letters.

Whisper (tiny) sometimes writes Kannada speech phonetically in Latin script ("Namaskara, nanu doctor ...").
Script-based WER/CER then says 100 % wrong even when the sounds are close. `romanized_cer` compares both texts
after transliterating the reference and flattening spelling differences (long vowels, aspiration, retroflex vs dental).
It is a diagnostic, not a replacement for WER: a Latin-script transcript still cannot be read by the Kannada lexicon directly.
"""
from __future__ import annotations

import re
import unicodedata

_V = {"ಅ": "a", "ಆ": "a", "ಇ": "i", "ಈ": "i", "ಉ": "u", "ಊ": "u", "ಋ": "ru", "ಎ": "e", "ಏ": "e", "ಐ": "ai", "ಒ": "o", "ಓ": "o", "ಔ": "au"}
_M = {"ಾ": "a", "ಿ": "i", "ೀ": "i", "ು": "u", "ೂ": "u", "ೃ": "ru", "ೆ": "e", "ೇ": "e", "ೈ": "ai", "ೊ": "o", "ೋ": "o", "ೌ": "au"}
_C = {"ಕ": "k", "ಖ": "k", "ಗ": "g", "ಘ": "g", "ಙ": "n", "ಚ": "c", "ಛ": "c", "ಜ": "j", "ಝ": "j", "ಞ": "n",
      "ಟ": "t", "ಠ": "t", "ಡ": "d", "ಢ": "d", "ಣ": "n", "ತ": "t", "ಥ": "t", "ದ": "d", "ಧ": "d", "ನ": "n",
      "ಪ": "p", "ಫ": "p", "ಬ": "b", "ಭ": "b", "ಮ": "m", "ಯ": "y", "ರ": "r", "ಲ": "l", "ವ": "v", "ಶ": "s",
      "ಷ": "s", "ಸ": "s", "ಹ": "h", "ಳ": "l", "ೞ": "l", "ಱ": "r"}
_VIRAMA, _ANUSVARA, _VISARGA = "್", "ಂ", "ಃ"


def kn_to_latin(text: str) -> str:
    out, i = [], 0
    t = unicodedata.normalize("NFC", text)
    while i < len(t):
        ch = t[i]
        if ch in _C:
            out.append(_C[ch])
            nxt = t[i + 1] if i + 1 < len(t) else ""
            if nxt in _M:
                out.append(_M[nxt]); i += 1
            elif nxt == _VIRAMA:
                i += 1
            else:
                out.append("a")             # inherent vowel
        elif ch in _V:
            out.append(_V[ch])
        elif ch == _ANUSVARA:
            out.append("m")
        elif ch == _VISARGA:
            out.append("h")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def _flat(text: str) -> str:
    """Lower-case letters only, with common romanisation variants merged (aa->a, th->t, w->v, z->j, double letters ...)."""
    t = kn_to_latin(text).lower()
    t = unicodedata.normalize("NFKD", t)
    t = re.sub(r"[^a-z]", "", t)
    for a, b in (("sh", "s"), ("ch", "c"), ("th", "t"), ("dh", "d"), ("kh", "k"), ("gh", "g"), ("ph", "p"), ("bh", "b"),
                 ("w", "v"), ("z", "j"), ("q", "k"), ("x", "ks"), ("f", "p"), ("ee", "i"), ("oo", "u"), ("aa", "a")):
        t = t.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", t)


def romanized_cer(ref: str, hyp: str) -> float:
    from eval.asr_wer import edit_distance
    r, h = list(_flat(ref)), list(_flat(hyp))
    return edit_distance(r, h) / max(1, len(r))
