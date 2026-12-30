"""Combine per-model benchmark runs (eval/asr_runs/<set>_<model>.json) into one table + the benchmark's own recommendation rule.

Usage:  python -m eval.asr_combine fleurs        -> eval/asr_results_fleurs_kn.json and a Markdown table on stdout
Each model is run separately (python -m eval.asr_benchmark ... --models <one> --out eval/asr_runs/<set>_<model>.json) so that a
long run that is interrupted does not lose the models already measured.
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

from eval.asr_benchmark import recommend

ROOT = Path(__file__).resolve().parent.parent


def main(prefix: str):
    results = []
    for f in sorted(glob.glob(str(ROOT / "eval" / "asr_runs" / f"{prefix}_*.json"))):
        d = json.load(open(f, encoding="utf-8"))
        results += [r for r in d["results"] if r.get("mean", {}).get("wer") is not None]
    rec = recommend(results)
    out = ROOT / "eval" / f"asr_results_{prefix}_combined.json"
    json.dump({"results": results, "recommendation": rec}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("| Model | Recordings | WER | CER | Romanized CER | Numbers recalled | Real-time factor |")
    print("|---|---|---|---|---|---|---|")
    for r in results:
        m = r["mean"]
        f = lambda v: "-" if v is None else f"{v:.2f}"
        print(f"| {r['model']} | {r['n']} | {f(m.get('wer'))} | {f(m.get('cer'))} | {f(m.get('romanized_cer'))} | {f(m.get('number_recall'))} | {f(m.get('rtf'))} |")
    print(f"\nRecommendation: {rec['recommendation']} - {rec['reason']}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "fleurs")
