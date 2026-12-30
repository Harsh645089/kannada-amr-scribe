# Final project report – Kannada AMR-Aware Medical Voice Scribe

## 1. Problem and scope
ASHA workers document patient conversations by hand; antibiotic details (name, dose, duration, prescriber, stopping) are often missing.
The system converts a full Kannada / code-mixed ASHA–patient conversation into a structured, evidence-linked record and adds an **AMR documentation
review**. It is a documentation aid and education tool only: no diagnosis, prescription, resistance prediction, or dose / stop / change advice.

## 2. System (see ARCHITECTURE.md)
Audio → faster-whisper (Kannada, timestamps, per-segment confidence) → heuristic speaker turns (roles confirmed by user) → conservative cleaning →
rule-based bilingual extraction with verbatim evidence → AMR review + safety guard → 11-section report (English, draft Kannada) → edit / approve →
PDF, JSON, CSV, Markdown, local SQLite. Streamlit UI with 6 pages (Home, Transcript, Extraction, Report, AMR Review, Learning).

## 3. Datasets
See DATASETS.md. Only one real Kannada doctor–patient conversation is publicly available in the candidate dataset; no public set has antibiotic labels.
Evaluation therefore uses synthetic scripted conversations.

## 4. Evaluation (computed by `eval/run_eval.py`; nothing below is estimated)
**Setup.** 21 synthetic transcripts (Kannada, English, code-mixed) hand-labelled by the project author (`data/gold/gold.json`) – not an independent
annotator, and the sample is small. Three tiers, in order of how trustworthy they are:

| Tier | Files | Status |
|---|---|---|
| Development (`dev*`, `test07-12`) | 11 | Extractor was debugged on these → **optimistic** |
| Held-out #1 (`h01-h05`) | 5 | Run once before fixes (first-run numbers below); its failures were then fixed, so the *current* numbers are tuned |
| Held-out #2 (`g01-g05`) | 5 | Written and labelled **after** those fixes, run once before any change → honest numbers; failures found were then fixed |

First-run (honest) results:

| Metric | Held-out #1 (first run) | Held-out #2 (first run) | Held-out #2 (after fixes, tuned) |
|---|---|---|---|
| symptoms present (tp/fp/fn) | 10/0/0 | 6/0/1 | 7/0/0 |
| symptoms denied | 4/0/0 | 4/0/0 | 4/0/0 |
| history present | 1/0/0 | 1/**1**/0 | 1/0/0 |
| history denied | 1/0/1 | 1/0/0 | 1/0/0 |
| antibiotic names | 3/0/0 | 3/0/0 | 3/0/0 |
| antibiotic mentioned (yes/no) | 5/5 | **4/5** | 5/5 |
| allergy status | 4/5 | 5/5 | 5/5 |
| prescribed / self-obtained | 2/3 | 2/3 | 3/3 |
| patient name / age / location | 1/2, 2/3, 0/1 | 2/2, 2/2, 1/1 | 2/2, 2/2, 1/1 |

(Held-out #1 first-run values are from the earlier recorded run; its current post-fix values are in `eval/results_heldout.md`. Raw first-run files
for set #2: `eval/results_heldout2_before_fix.*`. The duration scorer was also corrected during this round – it wrongly compared "Not mentioned"
with a null label – and the correction is applied to every set.)

Hallucinated / wrongly attributed items: 0 in all sets. Guard-rail violations in AMR wording: 0 in all sets.

**Defects found by held-out #2 (all fixed, each now has a regression test in `tests/test_core.py`):**
* **Safety-relevant:** Kannada verb-final negation ("ಆಂಟಿಬಯೋಟಿಕ್ ತಗೊಂಡಿಲ್ಲ" = "did not take an antibiotic") produced an *unnamed antibiotic marked as
  taken*. The built-in negation-error counter did not catch it (it only counts symptom/history polarity), which is a gap in the evaluation itself.
* "I have no prescription" was read as a prescription → false "both prescribed and self-obtained" conflict.
* "The doctor prescribed X" was recorded as a past hospital/clinic visit (an inference, not stated).
* "ನೆಗಡಿ" (cold) missing from the symptom lexicon.

**Earlier held-out #1 misses, now fixed:** English "I am Ramesh" / "I live in Kuppam", Kannada number-word age ("ಐದು ವರ್ಷ"), sulfa allergen.
**Still open:** "My brother had TB. I don't have it." – the patient's own denial (pronoun "it") is not linked to TB; leftover-medicine phrasings
beyond the listed cues; "my son Ravi" name; `BP` with a duration is flagged *Needs verification* rather than *present*.
All remaining failures are omissions or conservative flags, not invented facts. The 21-file fixed-lexicon approach will not generalise to unseen
drug/symptom words without lexicon growth – small-sample numbers must not be presented as general accuracy.

Test suite: 57 pytest tests, all passing (`python -m pytest -q`).

**Not measured (be explicit in the submission):**
1. **Kannada ASR accuracy.** Hugging Face is unreachable from the build sandbox, so Whisper was never run; the audio path is covered by a stubbed unit test only. Run
   `python -m eval.asr_wer` on the real sample (72 s) and on OpenSLR-126 test utterances to obtain WER/CER on your machine. Published WER of a Kannada fine-tune
   (7.65 on FLEURS read speech) must not be quoted as this system's accuracy; spontaneous clinical speech is expected to be much worse.
2. Kannada report translation quality (labels are a draft; needs a native-speaker review).
3. Usability (no user study done); PDF Kannada rendering was checked visually on one report only.
4. Speaker diarization accuracy (heuristic and pyannote paths both untested on real audio).

## 5. Limitations and future work
Rule-based recall on unseen words; small author-labelled test set; ASR weakness on clinical Kannada (recommend fine-tuned Whisper, larger model, domain
audio); speaker roles must be confirmed; education content needs clinician sign-off; extend lexicons (more antibiotic brand names, allergens, Kannada number words);
independent double annotation on consented role-play recordings; optional LLM extractor constrained by the same evidence-verification schema.

## 6. Ethics and safety
Local processing, synthetic data, draft-until-approved workflow, explicit disclaimers on the AMR page and report footer, guard-rail tests. Real patient data would need
consent, de-identification and institutional ethics approval.

## 7. Round 3 – user-supplied realistic English conversation (`data/samples/user01_en_ravi_amoxicillin_stopped.txt`)
A long, natural conversation written by the project team (not by the extractor's author) exposed bugs that the short synthetic files had not. Found and fixed (regression test `test_user01_full_conversation`):
* Antibiotic details (frequency, "three days", stopped, reason) were missed because ASHA questions in between used up the 7-sentence search window → now the next 10 *patient* sentences.
* "I do not remember taking antibiotics" (last year) was treated as *denied* and triggered a false AMR conflict → now *uncertain* (one info prompt); "do not remember / can't remember" added to the uncertainty cues.
* "mild" was attached to every symptom in "cough, sore throat, and mild fever" → severity now applies to its own list item only.
* "because …" now ends a negation clause (stopped a false fever "denied").
* ASHA questions ("For how many days…?") were listed as advice → questions are never advice.
* Added: patient stopped the antibiotic on their own (documentation prompt, wording-guarded), previous episode ("cough last year"), reduced appetite, fuller frequency quote.
Not yet covered: dose "I don't remember the strength" is correctly *Not mentioned*; the generic "antibiotic" in the ASHA's closing remarks can still trigger a "named vs general mention" verify prompt.
This file was used for debugging, so it is a development sample, not a held-out one.

## 8. Round 4 – markdown-decorated paste (found by the project team's first real use)
Pasting the conversation from a chat window produced `**ASHA Worker:** …` lines; the parser did not recognise those labels, every turn became *Unknown*, and the whole analysis and report were wrong.
Fixed: `strip_markup()` removes bold/italic marks, bullets, numbering and quote marks before label detection (tests: `test_markdown_decorated_labels_are_parsed`, `test_markdown_pasted_full_conversation_matches_plain`).
The Home page now shows a red warning when any turn has an Unknown speaker. Also fixed in this round: referral detection ("contact a qualified healthcare professional" with a negation elsewhere in the sentence),
and evidence for ASHA yes/no questions now shows the question *and* the patient's answer.
Lesson: input-format robustness is a larger risk than extraction rules; test with text pasted from several sources (chat, Word, PDF).

## 9. Audit round 5 - full end-to-end audit (see docs/AUDIT.md)
Every module was re-read and exercised with 33 sample conversations plus an audit harness (`python -m audit.audit_pipeline`, 267 checks) and a live Streamlit session driven by a real browser (Playwright).
Defects found and fixed: per-medicine dose/duration leaking between medicines, prescribed vs. taken duration confused, "completed course" shown as unclear, English "I am a woman" gender and name extraction, patient questions treated as statements,
"only/just/because" not scoping negation, compound number words, report edits lost on navigation, approval possible without a reviewer, approval not recorded in exports, original transcript lost after correction, speaker roles not confirmable on Home,
saved cases not re-openable. Not measured: real Whisper WER on Kannada audio (model download blocked in the build sandbox) and Kannada translation quality.

## 10. Audit round 6 - Sunita Devi report review
A reviewer found ten extraction/AMR errors (onset offsets read as durations, historical reaction shown as a course, uncertain medicine name duplicated, missed day read as duration, missing reactions and follow-up details).
Each was fixed in the extraction rules (not in the PDF), covered by `tests/test_sunita_regressions.py` (36 tests incl. a second transcript), and the dev/held-out evaluation numbers were unchanged.
Limitation: the sample used is a reconstruction from the reported facts, and all wording rules are English/Kannada-pattern based, so unusual phrasing can still be missed.

## 11. Round 10 – known failures fixed, robustness, audio, app hardening, first real ASR numbers (details: ROUND10.md)
* **Fixed (root cause, each with regression tests on two wordings):** the three weak metrics ("My son Ravi" name, "I don't have it" after a
  relative's TB, leftover medicine given by a caregiver) and the three unhandled phrasings ("since the tablets", "The doctor did not prescribe it,
  I took amoxicillin" – which had marked amoxicillin as *denied* – and "tablets that were at home"). The "Still open" items in section 4 are closed,
  except `BP` with a duration.
* **New held-out #3** (`k01`–`k06`, written and labelled before running): first run 0 invented facts and 0 negation errors, but prescribed-by 2/5,
  allergy 4/6, frequency 4/5, age 3/4 (`eval/results_heldout3_first_run.md`). After fixing the causes: 5/5, 5/6, 5/5, 4/4 (one remaining miss is a
  labelling-definition question). The first-run numbers are the honest ones.
* **Robustness:** Kannada-script and Latin brand names for 20 antibiotics; Roman-script Kannada symptoms, numbers, durations, frequencies and verbs.
* **Audio:** works without the ffmpeg command; fixed a crash between faster-whisper and PyAV ≥ 15 that broke every transcription on Windows;
  long-recording limits, progress with time left, low-confidence banner, better speaker-role suggestion.
* **App:** DRAFT/APPROVED banner and file names, delete-case, clean error messages; all downloads checked in a live browser.
* **Real Kannada ASR (first measurement, 1 recording):** tiny answers in Latin script (romanized CER 0.20), base in Urdu script, small garbled (CER 0.85); WER 1.00 for all three. No model recommended; see ROUND10.md §4.
* **Tests:** 476 passing. **Audit:** 299/305 (6 pre-existing Kannada-PDF text-extraction checks fail on Windows poppler).
* **Still needs people:** 5–10 real recordings for the model choice, an independent evaluation, a native-speaker review, user feedback, the demo
  video – step-by-step in REMAINING_WORK.md.

## 12. Round 10b – AI substitutes for the human steps (details: ROUND10.md §10b)
* **Rule-blind evaluation** (18 transcripts written and labelled by a separate AI agent that never saw the code; code frozen, run once):
  first run symptoms-present recall 0.65, prescribed-by 4/13, name / age / village 1/13, 1/16, 0/9, **3 wrongly attributed facts**, 0 negation
  errors, 0 unsafe wording. This is the most honest generalisation number in the project. After fixing the causes (tuned): 0.98, 14/14,
  5/13 · 16/16 · 8/9, 0 wrong facts. Name misses left are ASHA greetings, excluded by the Test Case 1 rule.
* **Bug found:** "ಮಗ" (son) matched inside "ನಿಮಗೆ" (to you), making questions to the patient look like questions about a relative.
* **Kannada report** reviewed by AI (wrong labels such as ಉಲ್ಲೇಖ for "referral" fixed; English leakage cut from 187 to ~70 phrases); needs native sign-off (KANNADA_REVIEW.md).
* **Speech recognition:** stock Whisper unusable for Kannada; the Kannada fine-tuned model (vasista22 small, int8) with ≤ 8 s chunks: WER 0.27 / CER 0.07 on the real conversation (was 0.73 with 30 s windows), WER 0.27 on 15 FLEURS sentences; now the default. It runs at ~3× real time, so the benchmark rule gives no formal recommendation (speed limit 2×). Medicine-name recall still unmeasured.
* **Demo GIF** and **user-test kit** (ROUND10.md §10b C–D).
* Still human-only: real recordings, human annotation, native-speaker sign-off, user testing, narrated video.
