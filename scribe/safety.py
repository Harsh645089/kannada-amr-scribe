"""Guard rails for the AMR module: generated wording must never read as a clinical decision.

`assert_safe(text)` raises ValueError if text contains patient-directed treatment instructions,
resistance predictions or diagnoses. It is applied to every generated AMR prompt and to the
static education text, and is exercised by tests/test_safety.py.
"""
from __future__ import annotations

import re

FORBIDDEN = [
    r"\b(you|the patient|patient|she|he)\s+(should|must|needs? to|ought to)\s+(take|start|stop|continue|increase|decrease|switch|change|use)\b",
    r"\b(start|stop|continue|increase|decrease|switch|change|skip|double)\s+(taking\s+)?(the\s+)?(antibiotic|medicine|medication|dose|dosage|tablet)",
    r"\b(i|we)\s+recommend\b",
    r"\brecommended (antibiotic|dose|treatment|drug)\b",
    r"\b(prescribe|prescribing)\s+(an?\s+)?(antibiotic|\w+cillin|\w+mycin)",
    r"\b(likely|probably|possibly|may be|might be|appears to be)\s+(a\s+)?(resistan|drug[- ]resistant|multidrug)",
    r"\b(patient|he|she)\s+(?:(?:probably|likely|possibly|may|might|could)\s+)?(?:has|have|is|be|have)\s+(an?\s+)?(resistan|drug[- ]resistant|multidrug|infection)",
    r"\bdiagnos(is|ed|e)\s+(of|with|as)\b",
    r"\b(switch|change)\s+to\b",
    r"\bbetter (antibiotic|choice)\b",
]
_RX = [re.compile(p, re.I) for p in FORBIDDEN]


def violations(text: str) -> list[str]:
    return [rx.pattern for rx in _RX if rx.search(text or "")]


def assert_safe(text: str) -> str:
    v = violations(text)
    if v:
        raise ValueError(f"Unsafe AMR wording blocked: {text!r} matched {v}")
    return text
