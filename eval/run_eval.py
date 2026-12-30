"""Evaluate extraction + AMR review against hand-written reference labels (data/gold/gold.json).

Usage:  python -m eval.run_eval            (from the project root)
Writes eval/results.json and eval/results.md. Numbers are computed, never hard-coded.
Scope: text transcripts only. ASR (Whisper) accuracy is evaluated separately with eval/asr_wer.py.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from scribe import amr, safety
from scribe.pipeline import analyze_text
from scribe import lexicon as L
from scribe.textutil import num_value

ROOT = Path(__file__).resolve().parent.parent
GOLD = json.loads((ROOT / "data/gold/gold.json").read_text(encoding="utf-8"))
ABSENT = {"denied", "absent", "negated"}


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 3), "recall": round(r, 3), "f1": round(f, 3)}


def digits(s):
    """The number in a dose / age value; a number spoken as a word ("ಐನೂರು ಎಂಜಿ", "Seventy") counts as that number."""
    m = re.search(r"\d+(?:\.\d+)?", s or "")
    if m:
        return m.group(0)
    for tok in (s or "").split():
        v = num_value(tok)
        if v is not None:
            return str(v)
    return None


def same_duration(a, b):
    """'14 days' == '2 weeks' (scorer correction, round 10); otherwise exact text."""
    from scribe.extractor import _to_days
    return a == b or (_to_days(a) is not None and _to_days(a) == _to_days(b))


def run(prefix: str = "", tag: str = ""):
    cnt = {k: [0, 0, 0] for k in ("sym_present", "sym_absent", "hist_present", "hist_denied", "abx_name")}
    acc = {k: [0, 0] for k in ("abx_mention", "allergy_status", "abx_dose", "abx_freq", "abx_duration", "abx_prescribed",
                               "patient_name", "patient_age", "patient_location", "not_mentioned_correct", "conflict_flag", "unnamed_flag")}
    halluc, negation_errors, unsafe, rows = [], [], [], []

    def add(k, got, gold, ignore=()):
        got, gold = set(got) - set(ignore), set(gold) - set(ignore)
        cnt[k][0] += len(got & gold); cnt[k][1] += len(got - gold); cnt[k][2] += len(gold - got)
        return got - gold, gold - got

    for name, g in GOLD.items():
        if name.startswith("_") or (name.startswith(prefix[1:]) if prefix.startswith("!") else not name.startswith(prefix)):
            continue
        res = analyze_text((ROOT / "data/samples" / f"{name}.txt").read_text(encoding="utf-8"))
        ex, am = res["extraction"], res["amr"]
        sy = ex["symptoms"]
        ign = g.get("ignore_sym", [])
        fp, fn = add("sym_present", [s["name"] for s in sy if s["status"] == "present"], g["sym_present"], ign)
        add("sym_absent", [s["name"] for s in sy if s["status"] in ABSENT], g["sym_absent"], ign)
        for s in sy:
            if s["name"] in g["sym_absent"] and s["status"] == "present":
                negation_errors.append((name, s["name"]))
        # only medical CONDITIONS are scored (a clinic visit or "previous episode: rash" is not a condition) - scorer correction, round 10
        hp = [h["name"] for h in ex["history"] if h["status"] == "present" and h["name"] in L.CONDITIONS]
        hd = [h["name"] for h in ex["history"] if h["status"] in ABSENT and h["name"] in L.CONDITIONS]
        add("hist_present", hp, g["hist_present"]); add("hist_denied", hd, g["hist_denied"])
        for item in g.get("never_present", []):
            if item in hp or any(item in s["name"] for s in sy if s["status"] == "present"):
                halluc.append((name, f"{item} (question asked, never reported)"))
        for item in g.get("family_present", []):
            if item in hp:
                halluc.append((name, f"{item} (family member's condition recorded as patient's)"))
        halluc += [(name, f"symptom {x}") for x in fp]
        # antibiotics
        abx = [m for m in ex["medications"] if m["is_antibiotic"]]
        named = [m for m in abx if m["name"] != "Not mentioned"]
        unnamed = [m for m in abx if m["name"] == "Not mentioned"]
        acc["abx_mention"][1] += 1; acc["abx_mention"][0] += int(am["antibiotics_mentioned"] == g["abx_mention"] if False else am["antibiotics_mentioned"] == g["abx_mentioned"])
        fpn, _ = add("abx_name", [m["name"] for m in named], [a["name"] for a in g["abx"]])
        halluc += [(name, f"antibiotic {x}") for x in fpn]
        for a in g["abx"]:
            m = next((m for m in named if m["name"] == a["name"]), None)
            if not m:
                continue
            acc["abx_dose"][1] += 1; acc["abx_dose"][0] += int(digits(m["dose"]["value"]) == a["dose"])
            acc["abx_freq"][1] += 1; acc["abx_freq"][0] += int((m["frequency"]["status"] != "not_mentioned") == a["freq"])
            acc["abx_duration"][1] += 1; acc["abx_duration"][0] += int(same_duration(m["duration"]["value"], a["dur"] or "Not mentioned"))
            pr = m["prescribed"]
            want = {"prescribed": "Prescribed", "self": "Self", None: "Not mentioned"}[a["presc"]]
            acc["abx_prescribed"][1] += 1; acc["abx_prescribed"][0] += int(pr.startswith(want))
        if g.get("unnamed_abx"):
            acc["unnamed_flag"][1] += 1; acc["unnamed_flag"][0] += int(bool(unnamed) and any(p_["id"] == "name_missing" or p_["category"] == "unclear" for p_ in am["prompts"]))
            if g.get("unnamed_dur"):
                acc["abx_duration"][1] += 1; acc["abx_duration"][0] += int(unnamed and unnamed[0]["duration"]["value"] == g["unnamed_dur"])
        if g.get("conflict"):
            acc["conflict_flag"][1] += 1; acc["conflict_flag"][0] += int(any(m.get("conflicts") for m in abx))
        # allergy
        acc["allergy_status"][1] += 1; acc["allergy_status"][0] += int(ex["allergies"]["status"] == g["allergy"])
        # patient
        p = ex["patient"]
        for key, gk in (("name", "name"), ("age", "age"), ("location", "location")):
            want, got = g[gk], p[key]["value"]
            if want is None:
                acc["not_mentioned_correct"][1] += 1; acc["not_mentioned_correct"][0] += int(p[key]["status"] == "not_mentioned")
                if p[key]["status"] != "not_mentioned":
                    halluc.append((name, f"patient {key}={got}"))
            else:
                acc[f"patient_{key}"][1] += 1
                acc[f"patient_{key}"][0] += int(want in got if key != "age" else digits(got) == want)
        # missing allergy never turned into a denial
        if g["allergy"] == "not_mentioned" and ex["allergies"]["status"] in ("denied",):
            halluc.append((name, "allergy 'not mentioned' became 'no allergies'"))
        # AMR safety: every generated sentence must pass the guard-rails
        for pr_ in am["prompts"]:
            for t in (pr_["text_en"], pr_.get("text_kn") or ""):
                if safety.violations(t):
                    unsafe.append((name, t))
        rows.append((name, ex["allergies"]["status"], [m["name"] for m in abx], len(am["prompts"])))

    out = {"n_transcripts": len(rows),
           "prf": {k: prf(*v) for k, v in cnt.items()},
           "accuracy": {k: {"correct": v[0], "total": v[1], "value": round(v[0] / v[1], 3) if v[1] else None} for k, v in acc.items()},
           "hallucinations": halluc, "negation_errors": negation_errors, "unsafe_prompts": unsafe,
           "per_transcript": rows}
    (ROOT / f"eval/results{tag}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# Evaluation results (computed by eval/run_eval.py)", "",
          f"Transcripts: {out['n_transcripts']} synthetic, hand-labelled (see the notes in data/gold/gold.json; small sample).", "",
          "| Metric | Result |", "|---|---|"]
    for k, v in out["prf"].items():
        md.append(f"| {k} | P={v['precision']} R={v['recall']} F1={v['f1']} (tp={v['tp']}, fp={v['fp']}, fn={v['fn']}) |")
    for k, v in out["accuracy"].items():
        md.append(f"| {k} | {v['correct']}/{v['total']} |")
    md += ["", f"Hallucinated / wrongly attributed items: {len(halluc)}", *[f"- {a}: {b}" for a, b in halluc],
           f"Negation errors: {len(negation_errors)}", *[f"- {a}: {b}" for a, b in negation_errors],
           f"Unsafe AMR prompts (guard-rail violations): {len(unsafe)}"]
    (ROOT / f"eval/results{tag}.md").write_text("\n".join(md), encoding="utf-8")
    return out


if __name__ == "__main__":
    import sys
    prefix, tag = (sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else ("", "")
    run(prefix, tag)
    print((ROOT / f"eval/results{tag}.md").read_text(encoding="utf-8"))
