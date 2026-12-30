# Round 7 - structured extraction, evidence verification, AMR rules, ASR benchmark

Pipeline: `transcript -> extract (extractor.py + medication.py) -> verify (verify.py) -> amr.review (amr.py) -> schema.to_structured (schema.py) -> report`.

## Components changed
| Component | Change |
|---|---|
| `scribe/medication.py` (new) | Dedicated medication extraction: name + name confidence (confirmed / suspected / unknown), dose, frequency, duration prescribed vs taken, missed doses, restart, status (current / historical / stopped / completed / denied / uncertain), reason stopped. Conflicting dose / frequency / duration are kept with `alternatives`, never merged. |
| `scribe/extractor.py` | Prior-episode detection (`_prior_episode`): "last year I took X for a cough" becomes history, not a current symptom or course. Onset offsets ("fever started two days later") are derived and flagged, never reported as a duration. Reactions after a medicine are split into current vs historical and are never confirmed allergies. |
| `scribe/verify.py` (new) | Separate stage. Re-checks every field against the cited sentence: quote exists in the cited turn, cited speaker is the turn's speaker, exact value (name / number+unit / frequency / dose) is in the quote, clause-level polarity, past/present context. Verdicts: verified / derived / unsupported / contradictory. Unsupported or contradictory fields are demoted to status `unverified`, flagged, listed in section 11 and shown as `UNVERIFIED` in the report. |
| `scribe/schema.py` (new) | JSON Schema (draft 2020-12) + three invariants (I1 present/absent/uncertain needs evidence; I2 not_mentioned/unknown has null value and no evidence; I3 an unverified field is never present/absent). Status vocabulary: present, absent, unknown, uncertain, not_mentioned. Included in the JSON export (`structured`, `structured_errors`). |
| `scribe/amr.py` | Rule registry `RULES` + `rule_of()`; every prompt carries its `rule`. Historical antibiotic mentions get one info prompt and no current-course prompts. Dose / frequency conflict prompts. |
| `scribe/textutil.py` | "without a prescription / without asking the doctor" is no longer read as a negation of the medicine. |
| `eval/asr_benchmark.py` (new) | Same-recordings comparison of model sizes: WER, CER, medicine-name recall, number recall, dose/frequency recall, English-word (code-switch) recall, real-time factor. `recommend()` refuses to recommend unless >= 2 models were measured on the same >= 5 recordings. |

## AMR scope (unchanged by design)
Documentation review only: missing information, uncertainty, reported changes, educational prompts. No resistance diagnosis, no prescribing, no dose/stop/change advice. `tests/test_amr_rules.py` checks that all 31 rules are documented, that each one fires on a small transcript, and that no prompt text contains diagnosis or recommendation phrasing.

## Kannada ASR - what was and was not measured
Measured: nothing on real audio. Hugging Face (model download) is blocked in the build sandbox, so no faster-whisper model could be loaded and **no WER number and no model recommendation exist yet**. What exists and is tested: the benchmark harness (metrics and recommendation rule, with an injected transcriber), a recording script (`data/asr_benchmark/RECORDING_SCRIPT.md`), a manifest example, and the transcription path with a stub model (text passed through unchanged, original transcript kept, manual correction re-analysed).
Run on your machine: `python -m eval.asr_benchmark --manifest data/asr_benchmark/manifest.json --models tiny base small medium`.
The current default (`small`, int8, beam 5, VAD on, `condition_on_previous_text=False`) stays until that run says otherwise.

## Known limitations
* "since the tablets" after a named medicine in an earlier sentence stays "medicine not identified" (conservative; no anaphora guess).
* Rule-based extraction: unusual phrasings can be missed; they appear as Not mentioned / Needs verification, not as invented values.
* The verifier checks that the quote supports the value; it cannot tell whether the transcript itself (ASR) is right.

## Addendum - "Test Case 1" corrections (Kannada transcript with leftover antibiotic tablets)
Checked against the original transcript (`data/samples/user03_kn_testcase1.txt`, unmodified) with `tests/test_testcase1_regressions.py` (part A = that file vs the expected results; part B/C/D = the same bugs on other wordings, so they are rules, not answers).
* Metadata header (`Language:`, `Patient: Lakshmi, 32 years`, `ASHA Worker: ASHA-01`, title) is never speech: no name/age/advice/investigation comes from it.
* Patient name only from a real self-introduction; "ಅದರ ಹೆಸರು ಗೊತ್ತಿಲ್ಲ" (its name I do not know) is never a person's name.
* Symptom course is read together with the question (`scribe/course.py`): "Has the fever completely gone? -> No" = still present (persistent), "reduced slightly" = improving, "worse at night" = a pattern. Statuses present / denied / resolved / uncertain / conflicting stay distinct.
* One antibiotic row for the leftover tablets; generic "tablets/medicines" mentions and ASHA questions create no extra medicine.
* Source kept as separate facts: leftover, self-administered, previously prescribed (earlier illness), current prescription.
* "Patient does not know" (name, mg strength) is recorded as **Unknown** with the sentence as evidence; "never discussed" stays **Not mentioned**. The verifier checks both.
* AMR: leftover use, missing prescription verification, early stop, persistent symptoms after antibiotic use, missing strength (documentation prompts only).
Verified: 27/27 of the expected results on the original transcript, 284 tests, audit 277/277.

## Round 9 addendum - Meena demo review

Root-cause fixes (no transcript-specific code): entity-boundary name trimming; per-term polarity when a reply names several conditions
("No diabetes and no thyroid, but BP yes"); evidence of a reply that did not address a condition is no longer attached to it;
"No other allergy" after a historical reaction is `reaction_reported` + `other_allergies_denied` (not a contradiction, no confirmed allergy);
generic "antibiotic" and a hedged name ("maybe azithromycin", "I think it was ...") are one record with `name_confidence: suspected`;
new `amount_per_administration` separate from `strength`; AMR prompts consolidated per medicine (one self-medication prompt, one
historical-reaction verification prompt) and each carries a `topic` (missing / uncertain / contradiction / historical_reaction / self_medication ...).
Tests: `tests/test_meena_regressions.py` (38). Before/after PDFs: `outputs/round9/`. The "before" state is a reconstruction from the earlier session output; no PDF of it was saved.
