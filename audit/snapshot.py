"""Fingerprint what the pipeline extracts from every sample, so two versions of the code can be compared.

  python -m audit.snapshot round6            # writes audit/snapshots/round6.json
  python -m audit.snapshot --diff round6 round7
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from scribe import pipeline, transcript

ROOT = Path(__file__).resolve().parent.parent
SNAP = ROOT / "audit" / "snapshots"


def fingerprint(text: str) -> dict:
    r = pipeline.analyze_transcript(transcript.parse_text(text))
    ex = r["extraction"]
    g = lambda f: (f or {}).get("value")
    return {
        "symptoms": {s["name"]: [s["status"], g(s["duration"])] for s in ex["symptoms"]},
        "history": {h["name"]: [h["status"], g(h.get("duration"))] for h in ex["history"]},
        "medications": {m["name"]: [m["status"], g(m.get("frequency")), g(m.get("duration")), g(m.get("dose")),
                                    "name-unconfirmed" if m.get("name_unconfirmed") else "name-as-heard"] for m in ex["medications"]},
        "allergy_status": ex["allergies"]["status"],
        "reactions": [f"{x['kind']}:{x['medicine']}:{'+'.join(x['symptoms'])}" for x in ex["allergies"].get("reactions", [])],
        "advice": sorted(a["kind"] for a in ex["advice"]),
        "amr_prompts": sorted(p["id"] for p in r["amr"]["prompts"] if p["category"] != "info"),
        "verification_items": len(ex["verification"]),
    }


def take(tag: str) -> Path:
    SNAP.mkdir(exist_ok=True)
    out = {p.stem: fingerprint(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "data/samples").glob("*.txt"))}
    path = SNAP / f"{tag}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def diff(a: str, b: str, only: list[str] | None = None) -> list[tuple[str, str, object, object]]:
    A, B = (json.loads((SNAP / f"{t}.json").read_text(encoding="utf-8")) for t in (a, b))
    rows = []
    for name in sorted(set(A) | set(B)):
        if only and name not in only:
            continue
        for key in sorted(set(A.get(name, {})) | set(B.get(name, {}))):
            x, y = A.get(name, {}).get(key), B.get(name, {}).get(key)
            if x != y:
                rows.append((name, key, x, y))
    return rows


if __name__ == "__main__":
    if sys.argv[1] == "--diff":
        for row in diff(sys.argv[2], sys.argv[3]):
            print(" | ".join(str(c) for c in row))
    else:
        print(take(sys.argv[1]))
