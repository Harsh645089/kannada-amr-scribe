# Privacy, ethics and AI-assistance disclosure

## Data used in this project
* **Synthetic only.** Every conversation in `data/samples/` except one is a synthetic, scripted conversation written by the project team
  or by the AI coding assistant. None describes a real patient.
* **One real public recording.** `data/samples/audio/dpisd_kannada_convo_001.mp3` and its transcript come from a public CC-BY Kannada
  doctor–patient dataset (see `docs/DATASETS.md`). It is a role-played consultation, not a real patient record, and is used only to
  measure speech-recognition accuracy.
* **No real patient data** was collected, stored or processed, and **no user study** with ASHA workers or patients was run.

## Local processing
* Speech recognition (faster-whisper), extraction, the AMR review and report generation all run on the user's own machine.
* The only network access is the one-time download of the Whisper model from the Hugging Face hub. No transcript, audio or report is
  sent to any server, cloud API or language model.
* Saved cases go to `data/cases.db` (SQLite, on the same machine). The app's **Saved cases → Delete case** option removes a case
  permanently. Downloads (PDF / JSON / CSV / Markdown) are files the user controls.

## Safety design
* Not a medical device. The system never diagnoses, prescribes, predicts resistance or advises starting, stopping or changing a
  medicine or dose. `scribe/safety.py` checks every AMR sentence for such wording and the test suite enforces it.
* Missing information stays **Not mentioned**; it is never turned into "No". Every value carries the transcript sentence it came from,
  and a separate verification step demotes unsupported values to **UNVERIFIED**.
* Every report is a **DRAFT** until a named reviewer approves it. The app shows the state on every results page and stamps
  `DRAFT - NOT APPROVED` on draft exports (PDF, Markdown) and `_DRAFT` / `_APPROVED` in download file names.
* Inferred links (for example "a rash since the tablets" linked to the only medicine named earlier) are always flagged for verification.

## Before any real-world use (not done in this project)
1. Written informed consent from patients and ASHA workers for recording and processing.
2. De-identification of any stored transcript; access control and encryption for `cases.db`.
3. Institutional ethics committee approval for a pilot.
4. Clinician review of the AMR education text and the Kannada report wording by a native speaker.
5. A usability study with ASHA workers (see `docs/REMAINING_WORK.md`).

## AI-assistance disclosure
Parts of this project were written with the help of an AI coding assistant (Anthropic's Claude, used through Claude Code).
In round 10 the assistant: fixed the extraction defects listed in `docs/ROUND10.md`, added Kannada / Roman-script / brand-name
vocabulary, improved the audio path and the app, wrote the regression tests in `tests/test_round10_regressions.py`, wrote and labelled
held-out set #3 (`k01`–`k06`), ran the evaluations, the audit and the real-audio ASR measurement, and drafted this documentation.
All numbers in the documents come from running the code; none were estimated. The project team is responsible for reviewing the
code and the claims before submission. If your course requires a specific disclosure format, adapt this section to it.
