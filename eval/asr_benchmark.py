"""Kannada ASR benchmark: compare faster-whisper model sizes on the SAME recordings.

    python -m eval.asr_benchmark --manifest data/asr_benchmark/manifest.json --models tiny base small medium --out eval/asr_results.json

Manifest (JSON list): [{"audio": "path.mp3", "reference": "path.txt", "tags": ["code-switch", "medicine", "numbers", "dosage"]}, ...]
Needs internet once per model (Hugging Face download) and ffmpeg.  Nothing is estimated: every number printed comes from
transcribing the audio with that model on this machine.  If a model cannot be loaded it is reported as "not measured".

Metrics per recording (reference vs hypothesis, both normalised identically):
  WER, CER                       overall word / character error rate
  medicine_recall                reference medicine names (lexicon, Kannada or Latin script) found in the hypothesis (exact or <=1 edit)
  number_recall                  reference numbers (digits, Kannada digits, English number words) found in the hypothesis (multiset)
  dose_recall                    reference dose / frequency expressions ("500 mg", "twice daily", "ದಿನಕ್ಕೆ ಎರಡು ಬಾರಿ") found in the hypothesis
  english_recall                 Latin-script words of the reference (code-switching) found in the hypothesis
  rtf                            seconds of processing per second of audio (CPU)
Recommendation rule (recommend()): see its docstring.  It refuses to recommend when the evidence is too thin.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import time
from collections import Counter

from eval.asr_wer import cer, edit_distance, norm, wer
from scribe import lexicon as L
from scribe.textutil import NUM_RE, normalize, num_value

MIN_RECORDINGS = 5          # fewer recordings than this -> no recommendation
CLEAR_MARGIN = 0.02         # a bigger model must beat the next-smaller one by >= 2 WER points (absolute) to be preferred
MAX_RTF = 2.0               # slower than 2x real time on the target machine is unusable for an ASHA workflow
MAX_WER = 0.6               # round 10: a model whose output is mostly wrong (WER > 0.6) is never recommended, however cheap


def _med_terms() -> list[str]:
    terms = []
    for v in L.ANTIBIOTICS.values():
        terms += v[2]
    for v in L.OTHER_MEDICINES.values():
        terms += v[1]
    return sorted({normalize(t) for t in terms if len(t) > 3})


MED_TERMS = _med_terms()


def _tokens(text: str) -> list[str]:
    return norm(text)


def _close(a: str, b: str) -> bool:
    return a == b or (len(a) > 4 and edit_distance(list(a), list(b)) <= 1)


def _recall(ref_items: list[str], hyp_tokens: list[str], hyp_text: str, fuzzy=True):
    if not ref_items:
        return None
    hit = 0
    for it in ref_items:
        if " " in it:
            ok = it in hyp_text
        else:
            ok = it in hyp_tokens or (fuzzy and any(_close(it, h) for h in hyp_tokens))
        hit += bool(ok)
    return hit / len(ref_items)


def medicine_mentions(text: str) -> list[str]:
    """Medicine names in the text. Latin terms match whole words; a shorter term inside a longer matched one
    (e.g. brand 'amoxi' inside 'amoxicillin') is not counted twice."""
    from scribe.textutil import term_regex
    n = normalize(text)
    found, spans = [], []
    for t in sorted(MED_TERMS, key=len, reverse=True):
        for m in term_regex(t).finditer(n):
            if any(not (m.end() <= a or m.start() >= b) for a, b in spans):
                continue
            spans.append((m.start(), m.end()))
            found.append(t)
    return found


def numbers(text: str) -> list[float]:
    n = normalize(text)
    out = []
    for tok in re.findall(NUM_RE, n):
        try:
            v = num_value(tok)
        except Exception:
            v = None
        if v is not None:
            out.append(float(v))
    return out


def dose_expressions(text: str) -> list[str]:
    n = normalize(text)
    out = [re.sub(r"\s+", "", m.group(0)) for m in re.finditer(L.DOSE_RE, n)]
    for p in L.FREQ_PATTERNS:
        out += [re.sub(r"\s+", " ", m.group(0)) for m in re.finditer(p, n)]
    return out


def evaluate_pair(ref: str, hyp: str) -> dict:
    """Pure function: all text metrics for one (reference, hypothesis) pair."""
    ht = _tokens(hyp)
    hn = " ".join(ht)
    hnums = Counter(numbers(hyp))
    rnums = Counter(numbers(ref))
    num_recall = (sum(min(c, hnums[k]) for k, c in rnums.items()) / sum(rnums.values())) if rnums else None
    dose = dose_expressions(ref)
    hdose = " ".join(re.sub(r"\s+", "", d) for d in dose_expressions(hyp)) + " " + hn
    dose_hits = [d for d in dose if re.sub(r"\s+", "", d) in hdose.replace(" ", "") or d in hn]
    latin = [w for w in _tokens(ref) if re.fullmatch(r"[a-z]{3,}", w)]
    meds = medicine_mentions(ref)
    return {"wer": wer(ref, hyp), "cer": cer(ref, hyp),
            "medicine_recall": _recall(meds, ht, hn), "n_medicine": len(meds),
            "number_recall": num_recall, "n_numbers": sum(rnums.values()),
            "dose_recall": (len(dose_hits) / len(dose)) if dose else None, "n_dose": len(dose),
            "english_recall": _recall(latin, ht, hn), "n_english": len(latin)}


def _mean(vals):
    vals = [v for v in vals if v is not None]
    return round(statistics.fmean(vals), 4) if vals else None


def _script_of(text: str) -> str:
    """Dominant writing system of a hypothesis (kannada / latin / arabic / other)."""
    counts = {"kannada": len(re.findall(r"[ಀ-೿]", text)), "latin": len(re.findall(r"[A-Za-z]", text)),
              "arabic": len(re.findall(r"[؀-ۿ]", text))}
    best = max(counts, key=counts.get)
    return best if counts[best] else "other"


def run_model(model_size: str, manifest: list[dict], transcribe=None) -> dict:
    """Transcribe every recording with one model size.  `transcribe(audio, model_size) -> (text, audio_seconds)` can be injected (tests)."""
    if transcribe is None:
        from scribe import asr
        mdl = asr.load_faster_whisper(model_size, "auto", "int8")

        def transcribe(audio, size):
            res = asr.transcribe(audio, language="kn", backend="faster-whisper", model_size=size, model=mdl)
            return " ".join(s.text for s in res.segments), res.duration
    rows = []
    for rec in manifest:
        t0 = time.time()
        hyp, dur = transcribe(rec["audio"], model_size)
        el = time.time() - t0
        ref = open(rec["reference"], encoding="utf-8").read() if "reference_text" not in rec else rec["reference_text"]
        m = evaluate_pair(ref, hyp)
        from eval.translit import romanized_cer      # Whisper may answer Kannada speech in Latin or another script: see eval/translit.py
        m["romanized_cer"] = round(romanized_cer(ref, hyp), 4)
        m["hyp_script"] = _script_of(hyp)
        m.update({"audio": rec["audio"], "tags": rec.get("tags", []), "rtf": round(el / dur, 3) if dur else None, "hypothesis": hyp})
        rows.append(m)
    keys = ("wer", "cer", "romanized_cer", "medicine_recall", "number_recall", "dose_recall", "english_recall", "rtf")
    return {"model": model_size, "n": len(rows), "recordings": [r["audio"] for r in rows], "mean": {k: _mean([r[k] for r in rows]) for k in keys}, "rows": rows}


def _cost(model: str, order: list[str]) -> float:
    """Rank by model size. A fine-tuned checkpoint ('.../whisper-kannada-small-ct2') costs about the same as its base size;
    the +0.5 keeps the stock model first when both are equally good."""
    if model in order:
        return order.index(model)
    low = model.lower()
    for i, size in enumerate(order):
        if re.search(rf"(?<![a-z]){re.escape(size)}(?![a-z])", low):
            return i + 0.5
    if "ukta-app/whisper-kannada-ct2" in low:      # documented int8 conversion of vasista22/whisper-kannada-small
        return order.index("small") + 0.5
    return 99


def recommend(results: list[dict]) -> dict:
    """Recommend a model ONLY from measured results.

    Rules (all must hold, otherwise the answer is "no recommendation"):
      1. at least two models were measured, on exactly the same recordings;
      2. at least MIN_RECORDINGS recordings;
      3. candidates are models whose mean real-time factor <= MAX_RTF;
      4. among candidates, take the smallest model; move to a bigger one only if it lowers mean WER by >= CLEAR_MARGIN (absolute)
         AND does not lower medicine_recall (a model that mishears medicine names is not acceptable for this application).
    """
    order = ["tiny", "base", "small", "medium", "large-v2", "large-v3"]
    ok = [r for r in results if r.get("mean", {}).get("wer") is not None]
    if len(ok) < 2:
        return {"recommendation": None, "reason": "fewer than two models were measured"}
    if len({tuple(r["recordings"]) for r in ok}) != 1:
        return {"recommendation": None, "reason": "models were not measured on the same recordings"}
    if ok[0]["n"] < MIN_RECORDINGS:
        return {"recommendation": None, "reason": f"only {ok[0]['n']} recording(s); at least {MIN_RECORDINGS} are required"}
    usable = [r for r in ok if r["mean"]["wer"] <= MAX_WER]
    if not usable:
        return {"recommendation": None, "reason": f"no model reached WER <= {MAX_WER}"}
    cands = sorted([r for r in usable if (r["mean"]["rtf"] is None or r["mean"]["rtf"] <= MAX_RTF)], key=lambda r: _cost(r["model"], order))
    if not cands:
        slow = ", ".join(f"{r['model']} (WER {r['mean']['wer']:.2f}, {r['mean']['rtf']:.1f}x real time)" for r in usable)
        return {"recommendation": None, "reason": f"the only model(s) with usable accuracy are slower than {MAX_RTF}x real time: {slow}"}
    best = cands[0]
    for r in cands[1:]:
        better = best["mean"]["wer"] - r["mean"]["wer"] >= CLEAR_MARGIN
        med_ok = (r["mean"]["medicine_recall"] or 0) >= (best["mean"]["medicine_recall"] or 0)
        if better and med_ok:
            best = r
    return {"recommendation": best["model"], "reason": "lowest-cost model whose WER is not clearly beaten (by >= %.0f points) by a larger model, without losing medicine-name recall" % (CLEAR_MARGIN * 100),
            "measured": {r["model"]: r["mean"] for r in ok}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--models", nargs="+", default=["tiny", "base", "small", "medium"])
    ap.add_argument("--out", default="eval/asr_results.json")
    a = ap.parse_args()
    manifest = json.load(open(a.manifest, encoding="utf-8"))
    results = []
    for m in a.models:
        try:
            results.append(run_model(m, manifest))
            print(m, results[-1]["mean"])
        except Exception as e:   # model download blocked, out of memory ... -> reported, never guessed
            print(f"{m}: NOT MEASURED ({e})")
            results.append({"model": m, "n": 0, "recordings": [], "mean": {"wer": None}, "error": str(e)})
    rec = recommend(results)
    json.dump({"results": results, "recommendation": rec}, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("RECOMMENDATION:", rec["recommendation"], "-", rec["reason"])


if __name__ == "__main__":
    main()
