# Audit table (what was checked, found, changed, and re-tested)

Legend: **Full** = implemented and tested; **Partial** = works with a stated limit. Test column = what was actually run
(`pytest` 113 tests, `audit/audit_pipeline.py` 272 checks, `eval/run_eval.py` 3 sets, live browser session). Nothing below is claimed without one of these.

| # | Requirement | Status | Issue found | Changes made | Test result |
|---|---|---|---|---|---|
| 1 | Input: audio upload, pasted text, samples | Full (text) / Partial (audio) | Markdown-pasted labels (`**ASHA Worker:**`) made every speaker Unknown; title line before first label was mis-read | `strip_markup`, ignore pre-label heading with a note | Paste of the user's Ravi conversation and markdown text OK in browser; unit tests pass |
| 2 | Transcription (faster-whisper) | Partial | Real model cannot download in the build sandbox, so **real Kannada WER is unmeasured**. Clean error shown when model is missing | Stub-model test of the ASR path; `eval/asr_wer.py` to run on your laptop | Stub path passes; real WER: NOT TESTED |
| 3 | Speaker identification | Full (labelled) / Partial (audio heuristic) | Audio roles are only guesses; no way to confirm them on Home | Role picker on Home and Transcript pages; unknown-speaker warning | AppTest + browser pass; heuristic accuracy not measured |
| 4 | Transcript cleaning keeps original | Full | Original lost after human correction and not exported | `original_turns` snapshot, saved in JSON/case, restored on load | `test_transcript_original_preserved_in_dict_roundtrip` pass |
| 5 | Extraction: patient info | Full | English "I am a woman" gender, "I am X" name missed; ASHA lines counted as patient | Regex + speaker filtering | audit + eval pass |
| 6 | Extraction: symptoms, duration, severity | Full | Several symptoms per sentence; patient questions read as statements | Collect all matches; question -> "uncertain" | dev/held-out F1 1.0 (author-labelled, small) |
| 7 | Negation / absence | Full | "only/just/because", verb-final Kannada "-ಿಲ್ಲ" mis-scoped | CONTRAST/NEGATION updates | 0 negation errors on 21 transcripts + audit negation suite |
| 8 | Unknown / not-sure allergies | Full | Allergy "not sure" must not become "no allergies" | Verified; missing != negative kept | audit allergy cases pass |
| 9 | Medications: dose, frequency, duration | Full | Dose/duration leaked between medicines; prescribed vs taken duration confused | Per-medicine sentence slicing, duration kinds | audit M-series pass |
| 10 | Patient stopped medication / completed course | Full | "completed" was shown as unclear | New status `completed`, `stopped_by_patient` | Ravi sample: amoxicillin = stopped, AMR prompt asks to document as reported |
| 11 | Conflicting information | Full | Conflicts within the same duration kind not flagged | `duration_values` conflict prompt | audit conflict cases pass |
| 12 | Evidence linking | Full | ASHA yes/no question + answer lacked context | Quote shown as "question -> answer"; every quote verbatim | audit checks every quote is a substring of transcript |
| 13 | Never invent / "Not mentioned" / "Needs verification" | Full | none after fixes | - | 0 hallucinated items (eval + audit) |
| 14 | Structured report, 11 sections, EN + draft KN | Full / Partial (KN) | Report edits lost when navigating pages; Home report not editable | Edits persisted in session state, merged into every export, "Discard edits" | AppTest + browser pass; **Kannada wording unreviewed by a native speaker** |
| 15 | Human approval | Full | Approve button worked with no reviewer; approval not in exports; edits kept approval | Reviewer name + confirmation required; edits/re-analysis revoke approval; approval shown in PDF/MD/CSV/JSON | 3 new tests + browser (button disabled until both filled) pass |
| 16 | Export PDF / JSON / CSV / Markdown | Full | Approval and original transcript missing | Added | Exports built and content-checked in pytest (PDF header `%PDF`, reviewer in MD/CSV). Browser download capture failed in the sandbox, so click-to-download was NOT verified live |
| 17 | AMR review (documentation only) | Full | Missing prompts for self-stopped, generic+named, allergy overlap | Added prompts; guard-rail regex on every prompt | 0 unsafe prompts across 272 checks + eval |
| 18 | AMR safety (no diagnosis/prescribing/resistance prediction/dose advice) | Full | none | `assert_safe` plus audit ban on "resistan" in prompts | Pass |
| 19 | Navigation (6 pages) and state | Full | Stale state after new analysis; saved cases could not be reopened | Reset edits/approval on re-analysis; "Open saved case" | All 6 pages visited in browser with no exceptions |
| 20 | Quiz / learning | Full | none | - | Page loads; AppTest pass |
| 21 | Dataset investigation, evaluation, docs | Full / Partial | Eval labels are author-written and small | Documented honestly in README/REPORT | Eval reruns: 0 hallucination, 0 negation error |

## Not verified (please do on your laptop)
1. Real Whisper transcription of Kannada audio (`python -m eval.asr_wer`).
2. Clicking the download buttons in your browser (export builders are tested; the browser click was not).
3. Native-speaker review of the Kannada report wording.


## Round 6 - Sunita Devi findings (reconstructed transcript `data/samples/user02_en_sunita_reconstructed.txt`)
The original Sunita file was not available, so the sample was rebuilt from the reported facts. All fixes are general rules; a second, differently worded
transcript (Lakshmi Bai, in `tests/test_sunita_regressions.py`) is tested with the same rules. Verify against your original transcript when you have it.

| # | Bug | Root cause | Fix (general) | Test |
|---|---|---|---|---|
| 1 | Fever = "2 days" | "N days later" read as a duration | Onset-offset parser: duration = earlier symptom duration - offset, flagged "derived" | `test_cough_seven_days_fever_about_five`, variants |
| 2 | Diabetes duration missing | History had no duration field | Per-condition duration from its own clause | `test_diabetes_three_years`, `test_history_durations_are_per_condition` |
| 3 | Penicillin shown as antibiotic course | "after taking X" not understood | Reaction detector; drug in a past reaction is excluded from courses | `test_penicillin_not_a_current_antibiotic` |
| 4 | Two azithromycin entries | Name doubt treated as intake doubt; "some tablets" made a 2nd entry | Name-uncertainty cues; generic mention merged; `name_unconfirmed` | `test_one_azithromycin_entry_marked_unconfirmed` |
| 5 | False 1 day vs 2 days conflict | "missed one day" counted as duration | Frequency and missed-dose phrases masked before duration parsing; adherence note | `test_once_daily_is_frequency_not_duration` |
| 6 | Rash mixed with historical rash | Same symptom pool | Historical reaction sentences skipped; current rash links to "medicine not identified" | `test_current_rash_separate_and_cause_not_assumed` |
| 7 | Allergy "Not mentioned" | Reactions were not captured | `reactions` list, status `reaction_reported`, never auto-confirmed | `test_reactions_recorded_separately_and_not_confirmed` |
| 8 | Follow-up "Not mentioned" | Only referral cues known | Advice kinds `bring_documents`, `emergency` (+ urgency/condition) | `test_followup_details_extracted` |
| 9 | False AMR flags | Consequence of 3-5 | Penicillin/duration-conflict prompts gone; added name-unconfirmed, adherence, unidentified-reaction prompts | `test_amr_prompts_only_documentation_completeness` |
| 10 | Weak evidence | Severity used first quote; duplicate Q/A quotes; pooled evidence | Severity keeps its own quote; per-field name/prescribed evidence; dedupe | `test_every_quote_is_verbatim_from_transcript`, `test_evidence_supports_the_value` |
