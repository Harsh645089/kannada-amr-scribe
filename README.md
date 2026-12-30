# Kannada AMR-Aware Medical Voice Scribe

Documentation assistant for **ASHA worker–patient conversations** (IIIT Delhi project). It turns a conversation
(Kannada / English / code-mixed; audio or text) into a structured, **evidence-linked** record and adds an
**AMR (antimicrobial resistance) documentation review**.

> **Not a medical device.** It never diagnoses, prescribes, predicts resistance, or suggests starting/stopping/changing a
> medicine or dose. The AMR page only shows *documentation prompts* and *general education*. Every output is a draft that
> a person must review and approve.

## What it does
| Step | Implementation | Needs internet? |
|---|---|---|
| Audio upload (WAV/MP3/M4A/FLAC/OGG, up to 90 min) | `ffmpeg` → 16 kHz mono, or PyAV when ffmpeg is not installed | no |
| Kannada speech-to-text + timestamps | `faster-whisper`, default **Kannada fine-tuned small** (`ukta-app/whisper-kannada-ct2`, int8 of vasista22/whisper-kannada-small – chosen by measurement, see `docs/ROUND10.md`); stock `small`/`medium`/`large-v3` optional | **once**, to download the model |
| Speakers | offline pause/question/phrase heuristic → *suggested* ASHA/Patient roles the user confirms; optional `pyannote.audio` | pyannote: token + download |
| Cleaning | removes fillers/immediate repeats only; negations and numbers protected; original always kept | no |
| Extraction | rule-based lexicons for Kannada script, English, code-mixed and Roman-script Kannada, incl. common Indian antibiotic brand names; every value carries a verbatim quote | no |
| Missing / unclear | `Not mentioned` / `Needs verification`; absence is never turned into "no" | no |
| AMR review | antibiotic names, dose/frequency/duration, prescribed-vs-self, stopped/current conflicts, prompts, WHO/NCDC-based education; every sentence passes `scribe/safety.py` | no |
| Report | 11 sections, English + draft Kannada; edit in-app; DRAFT until a named reviewer approves; PDF / JSON / CSV / Markdown (file names end in `_DRAFT` / `_APPROVED`); local SQLite save and delete | no |
| Learning module | 12-question quiz, explanations, score, badges | no |

No API key, paid service, or cloud LLM is used. Extraction is deliberately rule-based (deterministic, auditable, cannot
invent text). Trade-off: it only recognises what the lexicons cover (see *Limitations*).

## Install & run
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# ffmpeg is recommended for audio (winget install ffmpeg | sudo apt install ffmpeg | brew install ffmpeg);
# without it, audio is decoded with PyAV, which faster-whisper installs
streamlit run app.py
```
Open the app → **1 · Home** → upload audio / paste text / load a sample → the full analysis (extraction, AMR review, report, downloads) appears on the same page; pages 2–6 are for editing and detail.
First audio run downloads the speech model (Kannada fine-tuned small ≈ 0.25 GB; stock medium ≈ 1.5 GB) – internet needed only then.
A CPU laptop needs about 3x the recording length with the default model (it transcribes in short chunks, which measured far more accurate on real conversation). Google Colab works too (`!pip install -r requirements.txt` then run the pipeline functions or `streamlit` via a tunnel).

Kannada in PDFs: `fonts/NotoSansKannada-*.ttf` (OFL) + `uharfbuzz` are used for shaping. To use another font set `KANNADA_FONT=/path/to/font.ttf`.

## Tests and evaluation
```bash
python -m pytest -q                 # 476 tests: safety guard, negation, no-invention, exports, audio path, every app page
python -m eval.run_eval             # extraction / AMR metrics vs data/gold/gold.json  -> eval/results.md
python -m eval.run_eval k _heldout3  # one subset by file prefix (k = held-out #3, i = rule-blind independent set)
python -m audit.audit_pipeline      # end-to-end audit (395 checks)
bash scripts/get_dpisd.sh           # (optional) fetch the CC-BY Kannada doctor-patient sample
python -m eval.asr_wer --audio data/samples/audio/dpisd_kannada_convo_001.mp3 \
       --ref data/samples/real_kannada_convo_001.txt --model small     # real Kannada WER/CER on YOUR machine
```
**Honest status of the results** is in `docs/REPORT.md` and `docs/ROUND10.md` (what was measured, what was not, and why).
Measure Whisper sizes on your own recordings: `python -m eval.asr_benchmark --manifest data/asr_benchmark/manifest.json --models tiny base small medium`.

## Project layout
```
app.py                    Streamlit UI (6 pages)
scribe/                   transcript.py  cleaning, speaker turns      asr.py  Whisper back-ends
                          diarize.py     speaker heuristics/pyannote  extractor.py  evidence-linked extraction
                          lexicon.py     bilingual medical lexicons   amr.py  AMR documentation review
                          safety.py      wording guard-rails          report.py  report + PDF/JSON/CSV
                          i18n.py        Kannada labels (draft)       quiz.py  learning module
                          pipeline.py    high-level API               storage.py  local SQLite
data/samples/             synthetic demo conversations + one real CC-BY audio/transcript
data/gold/gold.json       hand-written reference labels
eval/  tests/  docs/  fonts/  scripts/
```
**Start here:** `docs/FINAL_GUIDE.pdf` (what was done, how to run and demo it, how to make the presentation) and `docs/PROJECT_STATUS.pdf` (full status report). Slide screenshots: `docs/demo/frames/`.

Docs: `docs/ARCHITECTURE.md`, `docs/ROUND7.md` (verification, schema, AMR rules, ASR benchmark), `docs/ROUND10.md` (latest fixes and real ASR numbers),
`docs/DATASETS.md`, `docs/REPORT.md`, `docs/PRIVACY_ETHICS.md` (privacy, ethics, AI-assistance disclosure), `docs/REMAINING_WORK.md` (steps that need people), `docs/DEMO.md` (demo video script) and `docs/demo/demo.gif`, `docs/KANNADA_REVIEW.md` (Kannada wording to confirm), `docs/USER_TEST_KIT.md` (15-minute user test).

## Privacy
Everything runs on the local machine; nothing is uploaded after the one-time model download. Saved cases go to
`data/cases.db` (git-ignored) and can be deleted from the app. Use only consented / de-identified / synthetic data. The sample conversations here
are synthetic; the one real recording is a public CC-BY role-play. Details and the AI-assistance disclosure: `docs/PRIVACY_ETHICS.md`.

## Limitations (read before demoing)
* **Whisper on clinical Kannada is weak off the shelf** – always review the transcript (page 2). Low-confidence turns are flagged.
* **Speech recognition (measured, `docs/ROUND10.md`):** stock Whisper is not usable for Kannada (Latin/Urdu script or garbled). The default Kannada fine-tuned model, transcribing in ≤ 8 s chunks, reached WER 0.27 / CER 0.07 on one real 72 s conversation and WER 0.27 on 15 FLEURS read sentences, at about 3× the recording length on a laptop CPU. Medicine-name recall is still unmeasured (needs recorded ASHA role-plays); always review the transcript on page 2.
* Speaker labels from audio are guesses until the user confirms them.
* Rule-based extraction misses unknown drug/symptom words and unusual phrasings; the Kannada report translation is a draft needing native-speaker review.
* The evaluation sets are small and synthetic. On 18 transcripts written and labelled by a rule-blind AI agent, the **first run** found prescribed-by 4/13, patient age 1/16 and 3 wrongly attributed facts (`eval/results_independent_first_run.md`); those causes are fixed, but no human-labelled independent test exists yet. Open items: `docs/ROUND10.md`.
