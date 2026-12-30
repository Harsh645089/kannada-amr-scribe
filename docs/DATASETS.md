# Datasets and models – what was actually verified (10 Nov 2026)

| Resource | Verified facts | Use in this project |
|---|---|---|
| **Doctor–Patient Indic Speech Dataset** (github.com/bala-ceg/doctor-patient-indic-speech-dataset) | Cloned successfully. Licence **CC BY 4.0** (per README; no LICENSE file in the repo). 9 languages incl. Kannada, but the repo holds **only 1 Kannada conversation** (`convo_001.mp3`, 72.6 s, mono 44.1 kHz, 1.1 MB) with a Kannada transcript and an English transcript. Doctor/patient dialogue about fatigue and headache; **no speaker labels, no timestamps, no antibiotics.** | Real-audio smoke test and a WER sample only. Far too small for evaluation or training. Included under `data/samples/audio/` with attribution. |
| **IISc-MILE Kannada ASR corpus** (openslr.org/126) | Page confirms ~350 h read speech, 915 speakers, 16 kHz wav + UTF-8 transcripts, **CC BY 2.0**; train 22 GB, test 6.1 GB. **Not downloaded** (blocked in the build sandbox, and 6 GB is heavy). Read speech, not medical conversation. | Optional: score Whisper WER on a few hundred test utterances (`eval/asr_wer.py`) to get a *general* Kannada baseline. |
| **WHO GLASS / AMR dashboard** | Used as the reference for education wording (WHO news release 29 Apr 2025; NCDC "what can the community do for AMR containment"). Page text is cited in `scribe/amr.py` EDUCATION[].source. | Education content only; wording must be reviewed by a clinician before real use. |
| **Whisper Kannada models** | `vasista22/whisper-kannada-medium` (Apache-2.0) fine-tuned on IISc-MILE, ULCA, Shrutilipi, FLEURS; model card reports **WER 7.65 on FLEURS kn test** (read speech). Not downloaded here (Hugging Face blocked). | Recommended upgrade path: convert to CTranslate2 or use `backend="transformers"`. |
| Clinical ASR audit (arXiv 2512.10967) | Abstract: some ASR systems do well on Indian English but fail on code-mixed / vernacular clinical speech. No Kannada-specific numbers were retrievable. | Justifies the "always review the transcript" design. |

**Gap:** no public dataset provides Kannada ASHA–patient conversations *with antibiotic labels*. Strategy used: (1) synthetic scripted
conversations covering the AMR cases (`data/samples`, hand-labelled in `data/gold/gold.json`), (2) the one real Kannada clinic
conversation for ASR smoke testing, (3) recommended next step – record consented, de-identified role-played conversations with
native Kannada speakers and have them transcribed and labelled by two annotators.
