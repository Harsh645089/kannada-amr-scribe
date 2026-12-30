# Remaining work that needs people (cannot be done by code alone)

> **Status (round 10b, 2026-11-21):** each step below now has an AI-done *substitute* (see `docs/ROUND10.md` §10b): a rule-blind AI-labelled
> evaluation, an AI review of the Kannada wording, ASR measured on public FLEURS Kannada read speech, a silent demo GIF and a ready user-test kit.
> The substitutes do **not** replace the human steps; they make them faster. What is still missing is exactly what needs people:
> real ASHA–patient recordings, a human annotator, a native-speaker sign-off, real users, and a narrated video.

Everything that software could do is done (see `docs/ROUND10.md`). These steps need human recordings, human annotators or native
speakers. Each has a concrete "done when".

## 1. Record 5–10 scripted Kannada conversations and pick the Whisper model
The pipeline is ready and was run on the one public real recording (results in `docs/ROUND10.md`). A model **choice** needs at least
5 recordings measured on at least 2 model sizes (`eval/asr_benchmark.py` refuses to recommend otherwise).
1. Follow `data/asr_benchmark/RECORDING_SCRIPT.md`: two people (ASHA / patient), quiet room, phone recorder, 1–3 min each, about antibiotics.
2. Write the exact transcript of what was said (not the script) in a `.txt` per recording.
3. Copy `data/asr_benchmark/manifest.example.json` to `manifest.json` and list each audio + transcript pair.
4. Free about 2 GB of disk (the `medium` model is 1.5 GB), then run:
   `python -m eval.asr_benchmark --manifest data/asr_benchmark/manifest.json --models tiny base small medium`
5. **Done when:** `eval/asr_results.json` has WER and medicine-name recall for each model and a recommendation; copy the table into `docs/REPORT.md`
   and set the default model in `app.py` (`size` selectbox) and `scribe/asr.py`.

## 2. Independent evaluation
1. A teammate who has not read `scribe/` writes 15–20 new conversations (mix of Kannada script, English, code-mixed, Roman-script Kannada).
2. They label them in the `data/gold/gold.json` format (see any `k0*` entry) **before** anyone runs the extractor on them. Use a new prefix, e.g. `i01_...`.
3. Do **not** change any code. Run once: `python -m eval.run_eval i _independent`.
4. **Done when:** `eval/results_independent.md` exists and its numbers are reported next to the development numbers, as they are.

## 3. Native-speaker review of the Kannada report
1. Generate Kannada PDFs for 3 samples (page 4, ಕನ್ನಡ, PDF).
2. A native Kannada speaker marks every wrong or unnatural label. The labels live in `scribe/i18n.py`; AMR Kannada sentences in `scribe/amr.py` (`text_kn`).
3. **Done when:** corrections are applied and the reviewer's name/date is noted in `docs/REPORT.md`.

## 4. User feedback (optional but strong)
Let 1–3 ASHA workers or a clinician use the app on a synthetic case for 15 minutes. Note where they hesitate, what they misread,
and whether the DRAFT/approve flow is clear. Add the notes to `docs/REPORT.md`.

## 5. Demo video
Follow `docs/DEMO.md`.
