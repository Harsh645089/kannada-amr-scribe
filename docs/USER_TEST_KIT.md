# User-test kit (15 minutes per person)

For 1–3 ASHA workers, an ANM or a clinician. **Synthetic data only, never a real patient.** Prepared in round 10; the test itself has not
been run (it needs people). Record what you observe in the table at the end and copy the summary into `docs/REPORT.md`.

## Before the session (5 min, facilitator)
1. Laptop with the app running: `python -m streamlit run app.py` (see README). Close other windows.
2. Print this page and the feedback form (or open the form on a phone).
3. Tell the participant: *"We are testing the software, not you. There are no wrong answers. Please think aloud."*
4. Get verbal consent to take notes (no audio/video recording of the participant unless they agree in writing).

## Tasks (10 min) — facilitator reads each task, does not help unless the person is stuck for 1 minute
| # | Task given to the participant | What to watch |
|---|---|---|
| 1 | "Open the sample conversation **user03_kn_testcase1** and analyse it." | Finds *Load a sample*? Understands the DRAFT banner? |
| 2 | "What medicine did the patient take, and where did it come from?" | Reads the Medicines row and the source (leftover, self-taken)? |
| 3 | "Is there anything the app says is missing or needs checking?" | Finds the 🟠 items / AMR prompts? Understands *Not mentioned* ≠ *No*? |
| 4 | "Paste this conversation and analyse it." (give the Rekha transcript from the README test section, or any `k0*` sample) | Copes with the paste box and speaker labels? |
| 5 | "Open the report in Kannada. Is the Kannada clear?" | Note every word they find wrong or unclear (this is also the native-speaker review). |
| 6 | "Correct one value in the report and approve it." | Finds reviewer name + tick box? Understands that editing withdraws approval? |
| 7 | "Download the PDF." | Finds it; file opens; Kannada shows correctly? |

## Feedback form (2 min) — 1 = strongly disagree … 5 = strongly agree
| # | Statement (English) | ಹೇಳಿಕೆ (ಕನ್ನಡ) | 1–5 |
|---|---|---|---|
| Q1 | The app was easy to use. | ಆ್ಯಪ್ ಬಳಸಲು ಸುಲಭವಾಗಿತ್ತು. | |
| Q2 | I understood what "Not mentioned" and "Needs verification" mean. | "ಉಲ್ಲೇಖಿಸಿಲ್ಲ" ಮತ್ತು "ಪರಿಶೀಲನೆ ಅಗತ್ಯ" ಎಂದರೆ ಏನು ಎಂದು ನನಗೆ ಅರ್ಥವಾಯಿತು. | |
| Q3 | The antibiotic information was correct for the conversation. | ಆಂಟಿಬಯೋಟಿಕ್ ಮಾಹಿತಿ ಸಂಭಾಷಣೆಗೆ ಸರಿಯಾಗಿತ್ತು. | |
| Q4 | The AMR prompts were useful and did not sound like medical advice. | AMR ಸೂಚನೆಗಳು ಉಪಯುಕ್ತವಾಗಿದ್ದವು, ವೈದ್ಯಕೀಯ ಸಲಹೆಯಂತೆ ಅನಿಸಲಿಲ್ಲ. | |
| Q5 | The Kannada report was clear and natural. | ಕನ್ನಡ ವರದಿ ಸ್ಪಷ್ಟವಾಗಿ ಮತ್ತು ಸಹಜವಾಗಿತ್ತು. | |
| Q6 | I would trust the report after checking it myself. | ನಾನೇ ಪರಿಶೀಲಿಸಿದ ನಂತರ ಈ ವರದಿಯನ್ನು ನಂಬುತ್ತೇನೆ. | |
| Q7 | This would save me time compared with writing by hand. | ಕೈಯಲ್ಲಿ ಬರೆಯುವುದಕ್ಕಿಂತ ಇದು ಸಮಯ ಉಳಿಸುತ್ತದೆ. | |

Open questions / ಮುಕ್ತ ಪ್ರಶ್ನೆಗಳು:
1. What confused you most? / ನಿಮಗೆ ಹೆಚ್ಚು ಗೊಂದಲ ಉಂಟುಮಾಡಿದ್ದು ಯಾವುದು?
2. Which Kannada words were wrong or unclear? / ಯಾವ ಕನ್ನಡ ಪದಗಳು ತಪ್ಪಾಗಿದ್ದವು ಅಥವಾ ಅರ್ಥವಾಗಲಿಲ್ಲ?
3. What is missing that you would need in the field? / ಕ್ಷೇತ್ರದಲ್ಲಿ ನಿಮಗೆ ಬೇಕಾದ ಆದರೆ ಇಲ್ಲದ ಮಾಹಿತಿ ಯಾವುದು?

## Observation log (facilitator)
| Participant (role, no name) | Task | Completed? (yes / with help / no) | Time | What they said or did |
|---|---|---|---|---|
| P1 | 1 | | | |

## After the sessions
* Count completion per task and the median score per question; list every confusion and every Kannada word flagged.
* Fix what is clearly wrong; anything that needs a design decision goes to `docs/REPORT.md` "Future work".
* Report honestly how many people took part (1–3 people is a pilot, not a validation).
