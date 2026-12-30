# Round 10 – known failures fixed, Kannada robustness, audio path, app hardening, first real ASR numbers

All numbers below come from running the code on 2026-11-18 (Windows 11, Python 3.14, CPU only). Nothing is estimated.

## 1. Results at a glance
| Check | Before round 10 | After round 10 |
|---|---|---|
| Automated tests (`python -m pytest -q`) | 327 (3 failed on this machine: no ffmpeg + 2 timing flakes) | **402 passed** |
| Audit (`python -m audit.audit_pipeline`) | 263/269 on this machine | **299/305** (the 6 failures are the same pre-existing Kannada-PDF text checks, see §6) |
| Dev + held-out evaluation, 21 files | denied-history 4/5, prescribed-by 10/11, name 6/7 | 5/5, 11/11, 7/7 (tuned – see caveat) |
| Held-out #3, 6 **new** files, **first run** | – | prescribed-by **2/5**, allergy **4/6**, frequency **4/5**, age **3/4**; 0 invented facts, 0 negation errors |
| Held-out #3 after its fixes | – | 5/5, 5/6, 5/5, 4/4 |
| Real Kannada speech WER | not measured | measured on 1 real recording: WER 1.00 for tiny/base/small (wrong script or garbled) – see §4 |

**Caveat.** Every set except held-out #3's first run was used to find and fix bugs, so those scores are optimistic. Held-out #3 was
written by the AI assistant (not the extractor's original author, but not an independent human annotator either). The independent
evaluation in `docs/REMAINING_WORK.md` is still needed.

## 2. Known failures fixed (each has regression tests on the original AND a second wording – `tests/test_round10_regressions.py`)
| Failure | Root cause | Fix |
|---|---|---|
| "My son **Ravi**, he is 6" → name Not mentioned | name rules covered only self-introductions | caregiver pattern ("my son/daughter/child X", "ನನ್ನ ಮಗಳ ಹೆಸರು X"), flagged *confirm this person is the patient*; verifier accepts it |
| "My brother had TB. **I don't have it.**" → TB denial missed | "it" not linked to anything | first-person "I don't have it / I also have it / ನನಗೆ ಇಲ್ಲ" right after a relative's single condition → patient's own status, flagged as pronoun-resolved |
| Leftover syrup "**ಅದನ್ನೇ ಕೊಟ್ಟೆ**" (I gave that) → prescribed-by missing | first-person giving of leftover medicine not read as self-administration | leftover + first-person "took / gave / ಕೊಟ್ಟೆ / ತಗೊಂಡೆ" = self-administered; summary "Self-administered leftover medicine – no prescription reported"; the AMR prompt no longer claims "from an earlier illness" unless stated |
| "**since the tablets**" → medicine not identified | no reference resolution | a definite reference ("the tablets") with **exactly one** medicine named earlier in the current episode is linked to it, marked `medicine_inferred` and flagged; with 0 or ≥2 medicines, "one of the tablets", "I don't know which", or a historical mention → still *not identified* |
| "**The doctor did not prescribe it**, I took amoxicillin" → amoxicillin **denied** (safety-relevant) and "prescribed" | the doctor's negation was applied to the medicine; "prescribe" counted as a prescription | negated-prescriber phrases (English, Kannada script, Roman Kannada) are removed before medicine polarity, and recorded as *self-obtained, no current prescription* |
| "tablets **that were at home**" → leftover missed | leftover cues too narrow | "that were at home / we already had at home / left from her brother's illness / ಮನೆಯಲ್ಲಿದ್ದ / maneli idda" |
| (found by held-out #3) "The **dentist** gave me", "**Nobody** prescribed it", "one **each day**", "I am Suresh, **30 years**", "**Not that I know of**" | narrow cue lists | prescriber words (dentist, PHC, clinic, hospital), "nobody/no one prescribed", "one (tablet) each/a/per day", age after a name, uncertain allergy answer |
| (found in a downloaded report) "Azithral **500 tablets**" → amount per dose "500 tablets" and an AMR prompt repeating it | any number before "tablets" was taken as a per-dose count | a per-dose count above 4 (40 for drops) is never an amount; the strength stays Not mentioned because no unit was said |
| (same report) "The doctor did not prescribe anything." as its own sentence → not linked to the medicine | the sentence had no intake word | "prescribe" counts as medicine context, so the earlier sentence of the same turn is read |
| (same report) Reason stopped *Not mentioned* when the reason was the next sentence ("ಎರಡು ದಿನ ತಗೊಂಡು ನಿಲ್ಲಿಸಿದೆ. ಜ್ವರ ಸ್ವಲ್ಪ ಕಡಿಮೆ ಆಯ್ತು.") | only a "so / therefore" link was read | the patient's very next sentence in the same turn that gives a reason category is used, flagged *verify* |
| (same report) Follow-up showed only "bring strips" for "go to the health centre today, take the strip" | the report showed the first kind of a sentence only | every follow-up kind of the sentence is shown ("Bring prescription / medicine strips + Referral") |
| Source summary said "Prescribed by a doctor" when nobody mentioned the source (JSON only) | default text | now "Source not mentioned" |

## 3. Kannada / code-mixed robustness
* **Brand names and spellings** (Kannada script and Latin) for 20 antibiotics, e.g. Azithral/ಅಜಿತ್ರಾಲ್, Mox, Moxclav/Clavam, Zifi/Taxim-O/ಟ್ಯಾಕ್ಸಿಮ್,
  Ciprobid/ಸಿಪ್ರೋ, Zanocin, Cepodem, Ceftum, Phexin, Niftran, Dalacin; new entries roxithromycin, cefadroxil, tinidazole.
  Ambiguous short words (e.g. "metro") are deliberately **not** added; Latin terms match whole words only.
* **Roman-script Kannada** (how code-mixed speech is often typed): symptoms (jvara, kemmu, gantalu novu, hotte novu, bhedi, vaanti…),
  yes/no (haudu / illa), numbers (ondu, eradu, moru…), durations (moru dina, eradu vaara), frequencies (dinakke eradu sala, beligge mattu raatri),
  intake / prescribing / stopping verbs (tagonde, bardu kottru, nilsde), uncertainty (gottilla). A full Roman-Kannada conversation is a regression test.
* The ASR benchmark's medicine matcher now matches whole words and does not count a brand inside a longer name twice.

## 4. Audio path
* **Works without the ffmpeg command**: audio is decoded with PyAV (installed with faster-whisper) to 16 kHz mono.
* **Bug found by running real audio:** with PyAV ≥ 15, faster-whisper's own file loader crashes (`unexpected keyword argument 'metadata_errors'`),
  so *every* transcription failed on this machine. The scribe now passes the decoded samples to the model directly.
* **Long recordings**: duration is checked; > 20 min gives a warning, > 90 min is refused with a clear message.
* **Progress**: the progress bar shows percent, elapsed time and estimated time left.
* **Confidence**: per-recording quality summary (mean confidence, share of low-confidence segments) → `ok / medium / low`; a red banner on Home and
  Transcript pages when low.
* **Wrong-script warning**: if Whisper answers Kannada speech in Latin or Arabic script (seen on real audio, below), the user is told.
* **Speaker roles**: suggestion no longer depends only on "?" (often missing in Whisper's Kannada output); it uses the project's question detector,
  ASHA-typical phrases (greeting, "how many days", advice, referral) and patient-typical phrases.

### First real Kannada ASR measurement
Recording: the one real public Kannada consultation in the project (`data/samples/audio/dpisd_kannada_convo_001.mp3`, 72 s, CC-BY role-play),
reference `data/samples/real_kannada_convo_001.txt`. faster-whisper, int8, CPU, language forced to `kn`. Raw output incl. full hypotheses:
`eval/asr_results_real_dpisd.json`. Command: `python -m eval.asr_benchmark --manifest data/asr_benchmark/manifest.example.json --models tiny base small`.

| Model | Output script | WER | CER | Romanized CER* | Numbers recalled | Real-time factor |
|---|---|---|---|---|---|---|
| tiny | **Latin** ("Namaskara, bani kut kuli, nand doctor mehata…") | 1.00 | 1.00 | **0.20** | 0/2 | 0.14 |
| base | **Arabic/Urdu** script | 1.00 | 1.00 | 1.00 | 0/2 | 0.86 |
| small | Kannada script, mostly garbled, repetition loops | 1.00 | 0.85 | 0.80 | 0/2 | 5.3** |
| medium | not measured – ~1 GB free disk, model is 1.5 GB | – | – | – | – | – |

\* `eval/translit.py`: reference transliterated to Latin, spelling variants merged, character error rate. Diagnostic only.
\** measured while the test suite was running in parallel, so pessimistic.

**What this means.** Off-the-shelf multilingual Whisper up to `small` does **not** produce usable Kannada-script transcripts of real
conversational speech, even with the language forced: the extractor would receive nothing it can read. `tiny` hears the sounds surprisingly
well but writes them in Latin letters. The app now detects wrong-script output and warns the user. **No model is recommended**: the benchmark
needs ≥ 5 recordings and ≥ 2 measured models (`recommend()` refuses otherwise). Next steps, in order: measure `medium`/`large-v3` after freeing
disk; try an Indic fine-tuned Whisper through the existing `backend="transformers"` path; until then treat audio input as a draft that the
ASHA worker re-types or corrects on page 2. Numbers from one 72-second recording are not a general accuracy figure.

## 5. App hardening (verified in a live browser, not only in tests)
* Always-visible **DRAFT / APPROVED** banner on Home results and Report; draft PDFs and Markdown carry "DRAFT - NOT APPROVED"; file names end in
  `_DRAFT` or `_APPROVED`.
* **Delete case** (Saved cases) with an explicit confirmation tick-box.
* Analysis, transcription and saving errors are shown as messages; the page and the transcript are kept.
* **Live browser check** (Streamlit served locally, driven in a real browser): loaded a sample; the DRAFT banner was shown; each download button on
  the Report page returned HTTP 200 with the right type and name – `report_en_DRAFT.pdf` (59 KB, valid `%PDF`), `record_DRAFT.json` (85 KB),
  `report_en_DRAFT.csv` (9 KB), `report_en_DRAFT.md` (7 KB); after entering a reviewer and approving, the banner changed to APPROVED and the
  Markdown download became `report_en_APPROVED.md` with the reviewer's name in it.

## 6. Still open (honest list)
* Real-speech accuracy is measured on **one** recording only; no model choice yet (needs ≥ 5 recordings – `docs/REMAINING_WORK.md`).
* `medium` was not measured: this machine had only ~1 GB free disk.
* No independent evaluation, no native-speaker review of the Kannada report, no user testing.
* Held-out #3 `k04`: "nausea since the tablets" is filed as a *reported reaction* (allergy section status `reaction_reported`) while the label said
  *not mentioned*. This is a definition question (side effect vs. allergy section), left unchanged and counted as a miss.
* Audit: 6 checks extract text from the **Kannada** PDF with `pdftotext`; shaped Kannada glyphs do not map back to text on this Windows build of
  poppler, so these fail here exactly as they did before round 10. The Kannada PDF itself renders; a person should still check it visually.
* Rules remain brittle on unseen wording; every rule added here is a pattern, not understanding.

---

# Round 10b – the "remaining work", done with clearly-labelled AI substitutes (2026-11-21)
The human steps in `REMAINING_WORK.md` cannot be done by software. With the project owner's agreement, each was replaced by the closest
honest substitute. **None of these replaces the human step**; each is labelled as AI-done.

## A. Rule-blind evaluation (substitute for the teammate evaluation)
* 18 new conversations (`data/samples/i01`–`i18`: 5 Kannada script, 5 English, 5 code-mixed, 3 Roman-script Kannada) were written **and labelled**
  by a separate AI agent that was instructed not to open the system's code or data. Extraction code was frozen and the set was run **once**.
* **First run – the honest number** (`eval/results_independent_first_run.md`):

| Metric | First run | After fixing the causes (tuned) |
|---|---|---|
| symptoms present (recall) | 0.65 | 0.98 |
| symptoms denied (F1) | 0.95 | 1.00 |
| history present / denied (F1) | 0.73 / 0.55 | 0.93 / 1.00 |
| antibiotic names (F1) | 0.90 | 1.00 |
| dose / frequency / duration | 6/13, 8/13, 9/13 | 14/14, 14/14, 12/14 |
| prescribed-by | **4/13** | 14/14 |
| patient name / age / village | **1/13, 1/16, 0/9** | 5/13, 16/16, 8/9 |
| allergy status | 15/18 | 16/18 |
| invented / wrongly attributed facts | **3** | 0 |
| negation errors / unsafe AMR wording | 0 / 0 | 0 / 0 |

  The first run shows the real picture: **the rules did not generalise well to wording they had not seen** (brief answers to the ASHA's questions,
  compound Kannada numbers, Roman Kannada, prescriber named in an earlier sentence). The safety properties held (no negation errors, no unsafe
  wording, "Not mentioned" never became "No"), but 3 facts were wrongly attributed (a childhood penicillin reaction and a past Septran rash recorded
  as medicines, a son's pneumonia recorded as the patient's). The "after" column is tuned on this set and is optimistic.
* **Name policy difference:** 8 of the remaining name misses are names the ASHA used to greet the patient ("Gowramma, hegiddira?"). The project's
  own Test Case 1 rule says the patient's name comes only from the patient, so these are left unextracted on purpose.
* **Scorer corrections** (applied to all sets, explained in `eval/run_eval.py`): a dose said as a word ("ಐನೂರು ಎಂಜಿ") counts as 500; "14 days" equals
  "2 weeks"; only medical *conditions* are scored as history (a clinic visit is not a condition).

### Root-cause fixes from this set (each tested on new wordings in `tests/test_round10_regressions.py` §13)
* Name / age / village given as **answers to the ASHA's questions** ("ನಿಮ್ಮ ವಯಸ್ಸು ಎಷ್ಟು?" → "ಇಪ್ಪತ್ತೆಂಟು"); "X ಹತ್ರ Y" (Y near X); "ಹೊಸಹಳ್ಳಿ" kept whole.
* **Compound Kannada numbers** (ಮೂವತ್ನಾಲ್ಕು, ಅರವತ್ತೆರಡು, ಐನೂರು) and Roman ones (aravattaidu, muvattentu).
* **Bug: "ಮಗ" (son) matched inside "ನಿಮಗೆ" (to you)**, so questions to the patient were treated as being about a relative; polite address
  (ಅಕ್ಕ, ಅಮ್ಮ, ಮಗಳೇ) was treated as a family mention. Fixed.
* "ಹತ್ತು ಸಲ ಹೋಗಿದ್ದೀನಿ" (I have gone ten times) was read as "resolved"; "ಕೆಮ್ಮು ನಿಲ್ತಿಲ್ಲ" (cough not stopping) as *denied*; "I feel weak, I can't
  work" as *denied*; Roman negatives (tagondilla) were not negations. All fixed.
* Childhood / last-year reactions in Kannada and Roman Kannada ("ಚಿಕ್ಕವನಿದ್ದಾಗ … ಕೊಟ್ಟಾಗ", "hoda varsha … kottaga") are historical reactions, not medicines.
* Prescriber in a preceding sentence or question ("ಡಾಕ್ಟರ್ ಹತ್ರ ಹೋಗಿದ್ದೆ. … ಕೊಟ್ರು", "What treatment did they give?"); only third-person giving counts.
* Relatives / neighbours handing over tablets = self-obtained; "ಡಾಕ್ಟರ್ ಚೀಟಿ ಏನೂ ಇರಲಿಲ್ಲ" is not a prescription.
* Strength said without a unit ("Azee 500") is kept as "500 (unit not stated)" and flagged; days still to take are not "taken"; equal durations in
  different units are not a conflict; combination brands (Norflox-TZ, Ciplox-TZ) give both antibiotics; "Dengue test?" → "No" does not deny dengue.
* The independent verifier learned the same cues, so its checks stay consistent (it caught 4 real errors in the new texts during this work).

## B. AI review of the Kannada report (substitute for the native-speaker review) – `docs/KANNADA_REVIEW.md`
Wrong labels fixed (ರೆಫರಲ್ was "ಉಲ್ಲೇಖ" = "mention"; ಮೌಲ್ಯ = "worth"; ಹಾದಿ = "path"), and English inside generated cells of the Kannada report went from
187 distinct phrases to ~70 (the rest are names, places and values kept as spoken). Every change is listed for a native speaker to tick or correct.

## C. Silent demo – `docs/demo/demo.gif` (12 captioned frames from a live run) and `docs/DEMO.md` (narration script for the real video)

## D. User-test kit – `docs/USER_TEST_KIT.md` (consent script, 7 tasks, bilingual feedback form, observation log). Not yet run.

## E. Speech recognition on public real Kannada speech
<!--FLEURS-->
**Data:** 15 clips from the Google FLEURS Kannada *dev* split (real people reading sentences; CC-BY 4.0; one clip per sentence, kept in
`data/asr_benchmark/fleurs_kn/`, manifest `data/asr_benchmark/manifest_fleurs_kn.json`). Windows laptop CPU, int8, language forced to `kn`.
Per-model runs: `eval/asr_runs/`; combined table: `python -m eval.asr_combine fleurs` → `eval/asr_results_fleurs_combined.json`.

| Model | Recordings | WER | CER | Romanized CER | Numbers recalled | Real-time factor |
|---|---|---|---|---|---|---|
| base | 15 | 1.80 | 1.10 | 0.73 | 0.07 | 0.81 |
| small | 15 | 1.89 | 1.02 | 0.94 | 0.07 | 5.31 |
| tiny | 15 | 1.38 | 1.17 | 0.27 | 0.00 | 0.21 |
| ukta-app/whisper-kannada-ct2 | 15 | 0.27 | 0.14 | 0.12 | 0.72 | 2.91 |

Recommendation: tiny - lowest-cost model whose WER is not clearly beaten (by >= 2 points) by a larger model, without losing medicine-name recall

(Stock models were run with the old 30-second windows; the Kannada model row is the final pipeline described below. Stock `medium` was started
but stopped after more than an hour on this CPU without finishing: not measured. WER can exceed 1.0 when the output has more words than the
reference, e.g. Latin or Urdu script, or repetition loops.)

**Result 1 – model choice.** The Kannada fine-tuned model (`ukta-app/whisper-kannada-ct2` = int8 conversion of **vasista22/whisper-kannada-small**,
IIT Madras, Apache-2.0) is the only usable one; stock multilingual Whisper returns wrong script or garbled text. With ≥ 5 recordings and ≥ 2
models the benchmark's rule now has enough data, and its verdict is **no recommendation**: the only model with usable accuracy runs at 2.9× real
time, above the 2× limit set for an ASHA workflow. (While checking this, a flaw in the rule was fixed: it used to fall back to the cheapest model,
here `tiny` with WER 1.38; a model with WER above 0.6 is now never recommended.) **The app and the library use the Kannada model by default
anyway**, because every faster option produces unusable text; the speed limit stays open – a faster CPU, a GPU, or a smaller Kannada model
would be needed to meet it.

**Result 2 – chunking.** On the real 72-second conversation the same model, given the usual 30-second windows, wrote correct Kannada but skipped
about two-thirds of the words (41 of 117; WER 0.73, CER 0.62). Turning voice-activity filtering off did not help. Cutting the audio at pauses
into chunks of at most 8 seconds recovered the speech:

| Real conversation (72 s, CC-BY doctor–patient role-play) | WER | CER | Numbers recalled | Real-time factor |
|---|---|---|---|---|
| stock tiny / base / small (30 s windows) | 1.00 | 1.00 / 1.00 / 0.85 | 0 | 0.14 / 0.86 / 5.3 |
| Kannada fine-tuned, 30 s windows | 0.73 | 0.62 | 1 of 2 | 0.88 |
| Kannada fine-tuned, batched pipeline, 8 s chunks | 0.33 | 0.17 | – | 1.4 |
| **Kannada fine-tuned, ≤ 8 s chunks, greedy decoding (default now)** | **0.27** | **0.07** | **2 of 2** | 2.9 |

The default pipeline is now: decode → Silero VAD chunks ≤ 8 s at pauses → greedy decoding per chunk → timestamps from the chunk offsets.
Cost: about 3× the recording length on this laptop CPU (a 5-minute conversation takes about 15 minutes); the app shows progress and time left.

**Caveats.** (1) One real conversation and 15 read sentences are small samples. (2) The vasista22 model's training data includes FLEURS (train
split); the dev clips used here are a different split, but the same domain, so the FLEURS score is likely optimistic. (3) Neither test contains
medicine names, so **medicine-name recall – the number that matters most here – is still unmeasured**. (4) The conversation is a clean role-play,
not a noisy ASHA home visit. The step that still needs people: 5–10 recorded ASHA–patient role-plays about antibiotics
(`data/asr_benchmark/RECORDING_SCRIPT.md`) to measure medicine-name recall with this model.
<!--/FLEURS-->

## Counts after round 10b
476 automated tests passing · audit 389/395 (6 pre-existing Kannada-PDF text-extraction checks) · 45 labelled transcripts in `data/gold/gold.json`.
