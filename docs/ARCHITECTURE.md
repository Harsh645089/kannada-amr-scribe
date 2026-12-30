# Architecture

```
 audio (wav/mp3/m4a) ──ffmpeg──► 16 kHz mono ──► asr.py (faster-whisper | HF transformers)
                                                   │ segments + timestamps + confidence
 pasted text ───────────────────────────┐          ▼
                                        │   diarize.py  heuristic turns → *suggested* ASHA/Patient (user confirms)
                                        ▼          │
                                   transcript.py  Transcript[Turn]  (original text never modified)
                                        │  clean_text(): fillers / repeats only, negations & numbers protected
                                        ▼
                                   extractor.py   sentence units → lexicon match (lexicon.py: Kannada, English, code-mixed)
                                        │          polarity (negation / uncertainty / question→answer), family-history guard,
                                        │          every value = {value, status, evidence[quote, turn, speaker], flags}
                                        ▼
                      ┌──────────── amr.py ─────────────┐     safety.py checks every generated sentence
                      │ antibiotic detection, details,  │
                      │ missing/conflict prompts, WHO/  │
                      │ NCDC education (documentation   │
                      │ and education ONLY)             │
                      └────────────────┬────────────────┘
                                       ▼
                       report.py  11-section report (en / kn draft) ─► PDF · JSON · CSV · Markdown
                                       ▼
                 app.py (Streamlit, 6 pages)  ⇄  storage.py (SQLite, local)       quiz.py (learning module)
```

## Design decisions
* **Rule-based extraction instead of an LLM.** It is deterministic, runs offline, cannot invent text and every value points to a
  quote. The cost is recall on unseen vocabulary (see REPORT.md). An LLM could be added later *behind* the same evidence/verification
  schema (extract → verify the quote exists in the transcript → else `Needs verification`).
* **Status vocabulary:** `found | present | denied | uncertain | needs_verification | not_mentioned`. Missing is never converted into a negative.
* **Question/answer resolution:** an ASHA question is evidence only through the patient's reply ("ಜ್ವರ ಇದೆಯಾ?" + "ಹೌದು" → fever present; + "ಇಲ್ಲ" → denied).
* **Speaker handling:** Whisper does not separate speakers. Audio gets heuristic turn splitting; roles stay `Unknown` until the user confirms them, so advice and patient statements are never attributed on a guess. Optional pyannote is wired in but untested here.
* **Safety layer:** `safety.py` is a regex guard over all AMR wording (patient-directed start/stop/change instructions, "I recommend", resistance predictions, diagnoses). It runs in the unit tests over every sample.
* **Local-only data:** nothing leaves the machine after the one-time model download.
