# Demo video script (about 4 minutes)

Record the screen with OBS Studio or the Windows Game Bar (Win+G). Use synthetic data only.

**Setup before recording:** `pip install -r requirements.txt`, then `streamlit run app.py`. Open the app in a browser.
Optional: run one transcription beforehand so the Whisper model is already downloaded.

| Time | Show | Say |
|---|---|---|
| 0:00–0:20 | Home page | "This is a documentation assistant for ASHA worker–patient conversations in Kannada, English or code-mixed speech. It runs entirely on this laptop and never gives medical advice." |
| 0:20–1:00 | **Load a sample** → `user03_kn_testcase1.txt` → Load sample | "A Kannada conversation about leftover antibiotic tablets. One click gives the extraction, the AMR review and the report." Point at the yellow **DRAFT - not approved** banner. |
| 1:00–1:40 | Extraction tab | "Every value has its source quote. Missing facts say *Not mentioned*, never *No*. The medicine row keeps the name, strength, frequency and duration separate, and records that the tablets were leftover and self-administered." |
| 1:40–2:10 | AMR review tab | "These are documentation prompts only: leftover use, early stop, missing strength. No diagnosis, no dose advice; a safety check enforces that wording." |
| 2:10–2:40 | Upload audio tab → `data/samples/audio/dpisd_kannada_convo_001.mp3` → Transcribe | Show the progress bar with time left, the confidence banner and the speaker-role confirmation. "Speech recognition is a draft; the ASHA worker confirms who spoke and corrects the text on page 2." |
| 2:40–3:20 | **4 · Report** | Edit one cell, switch to ಕನ್ನಡ, enter a reviewer name, tick the checkbox, **Approve**. "The banner changes to Approved and the exports are now named `_APPROVED`." Download the PDF. |
| 3:20–3:40 | **6 · Learning** | Answer two quiz questions. "A short AMR awareness quiz for ASHA workers." |
| 3:40–4:00 | README / REPORT | "Limitations: Kannada speech accuracy is low off the shelf (measured WER in the report), the evaluation set is small and synthetic, and the Kannada report still needs a native-speaker review." |
