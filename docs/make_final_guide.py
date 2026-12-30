"""Build docs/FINAL_GUIDE.pdf - a simple guide: what was done, how to run and demo it, and how to make the presentation.

Run from the project root:  python docs/make_final_guide.py
Uses the same page style as docs/make_status_pdf.py. Numbers come from runs of the code (tests, audit, eval/, eval/asr_runs/).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_status_pdf import ACCENT, INK, MUTED, OK, ROOT, WARN, Report  # noqa: E402

OUT = ROOT / "docs" / "FINAL_GUIDE.pdf"
FR = ROOT / "docs" / "demo" / "frames"


def code(pdf, text):
    pdf.set_font("dv", "", 9)
    pdf.set_text_color(*INK)
    pdf.set_fill_color(240, 242, 245)
    pdf.multi_cell(0, 5.2, text, fill=True, padding=3, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)


def shot(pdf, name, caption, w=120):
    p = FR / name
    if not p.exists():
        return
    if pdf.get_y() + w * 0.75 + 12 > pdf.h - 18:
        pdf.add_page()
    x = (pdf.w - w) / 2
    pdf.image(str(p), x=x, w=w)
    pdf.set_font("dv", "", 8.5)
    pdf.set_text_color(*MUTED)
    pdf.multi_cell(0, 5, caption, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)


def build():
    pdf = Report(orientation="P", unit="mm", format="A4")
    pdf.header_title, pdf.header_date = "Final guide", "7 Dec 2026"
    pdf.set_margins(16, 14, 16)
    pdf.set_auto_page_break(True, 16)
    pdf.add_font("dv", "", str(ROOT / "fonts" / "DejaVuSans.ttf"))
    pdf.add_font("dv", "B", str(ROOT / "fonts" / "DejaVuSans-Bold.ttf"))
    pdf.set_title("Kannada AMR Scribe - Final guide")

    # ---------------------------------------------------------------- cover
    pdf.add_page()
    pdf.set_fill_color(*ACCENT)
    pdf.rect(0, 0, pdf.w, 70, "F")
    pdf.set_xy(16, 18)
    pdf.set_font("dv", "B", 22)
    pdf.set_text_color(255, 255, 255)
    pdf.multi_cell(0, 10, "Kannada AMR-Aware\nMedical Voice Scribe", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("dv", "", 11)
    pdf.set_x(16)
    pdf.multi_cell(0, 6, "Final guide  -  what was done, how to run it, and how to make your presentation", new_x="LMARGIN", new_y="NEXT")
    pdf.set_y(80)
    pdf.h2("How to use this guide")
    pdf.table(["If you want to...", "Read"], [
        ["Know what the project is, in one minute", "Part A"],
        ["See everything that was done", "Part B and C"],
        ["Install and run the app", "Part D"],
        ["Give a live demo", "Part E"],
        ["Make the PPT (slide by slide)", "Part F"],
        ["Prepare for questions (viva)", "Part G"],
        ["Know what is still left", "Part H"],
    ], widths=(110, 68))
    pdf.box("Final status", "Software is finished and tested: 476 automated tests pass, the end-to-end audit passes 389 of 395 checks "
            "(the 6 failures are a Kannada-PDF text-copy check on Windows that also failed in the original version). "
            "What remains needs people: real recordings, a human-labelled test, a native Kannada speaker's check, a user test and a "
            "narrated video (Part H).", OK)

    # ---------------------------------------------------------------- A
    pdf.h1("Part A - The project in one minute")
    pdf.p("An ASHA worker talks with a patient. This app turns that conversation into a neat medical record and checks the antibiotic "
          "part for missing information. That matters for antimicrobial resistance (AMR): when bacteria stop responding to antibiotics, "
          "often because of leftover tablets, buying without a prescription, or stopping early.")
    pdf.bullets([
        "Input: a recording or typed text, in Kannada, English, a mix, or Kannada typed in English letters.",
        "Output: an 11-section report in English and Kannada, with the exact sentence behind every value.",
        "AMR review: prompts such as 'strength not recorded' or 'leftover antibiotic used'. Never a diagnosis or dose advice.",
        "Runs fully on the laptop. No internet after a one-time model download. Every report is a draft until a person approves it.",
    ])

    # ---------------------------------------------------------------- B
    pdf.add_page()
    pdf.h1("Part B - Everything that was done")
    pdf.h2("Starting point (what you had)")
    pdf.p("A working Streamlit app with rule-based extraction, an AMR review, reports, 327 tests and several known problems "
          "(listed in your status note): weak spots in names, history and prescriber; three unhandled phrasings; speech accuracy never measured.")
    pdf.h2("What was added and fixed")
    pdf.table(["Area", "What was done", "Where to see it"], [
        ["Known failures", "All six fixed (child's name from a parent, 'I don't have it', leftover given by a parent, 'since the tablets', "
         "'doctor did not prescribe it', 'tablets that were at home')", "docs/ROUND10.md section 2"],
        ["New bugs found", "Dose '500 tablets' misread; 'son' matched inside 'to you'; 'gone ten times' read as cured; past reactions recorded "
         "as medicines; and more - all fixed", "docs/ROUND10.md sections 2 and 10b"],
        ["Kannada robustness", "Kannada typed in English letters; spoken numbers (34, 62, 500); brand names for 29 antibiotics; combination brands",
         "scribe/lexicon.py, textutil.py"],
        ["Speech recognition", "Fixed a crash that broke every transcription on Windows; works without ffmpeg; Kannada fine-tuned model; "
         "short-chunk transcription (word errors 73% -> 27%)", "scribe/asr.py; docs/ROUND10.md section E"],
        ["App", "DRAFT / APPROVED banner and file names; delete a saved case; progress with time left; low-confidence and wrong-script warnings; "
         "clean error messages", "app.py"],
        ["Testing", "Tests grew from 327 to 476; audit updated; downloads checked in a real browser", "tests/, audit/"],
        ["Independent check", "18 new conversations written and labelled by a separate AI that never saw the code; honest first-run results "
         "recorded before any fix", "eval/results_independent_first_run.md"],
        ["Kannada report", "Wrong Kannada labels fixed; English inside the Kannada report cut from 187 phrases to about 70; review sheet for a native speaker",
         "docs/KANNADA_REVIEW.md"],
        ["Documents", "Status report, privacy and ethics note with AI-use disclosure, user-test kit, demo GIF and script, poster, this guide",
         "docs/, PROJECT_STATUS.pdf"],
    ], widths=(30, 100, 48), size=8.4)

    # ---------------------------------------------------------------- C
    pdf.h1("Part C - Final numbers (use these in your slides)")
    pdf.table(["What", "Result", "Meaning"], [
        ["Automated tests", "476 pass", "Every rule and app page is checked automatically"],
        ["Audit", "389 / 395", "The 6 failures: Kannada text cannot be copied back out of the PDF on Windows"],
        ["Negation errors, unsafe AMR sentences", "0 and 0", "In every test set, including the independent one"],
        ["Independent set, first run (honest)", "Prescriber 4/13, age 1/16, 3 wrong facts", "Rules did not generalise to new wording"],
        ["Independent set, after fixes (tuned)", "Prescriber 14/14, age 16/16, 0 wrong facts", "Causes fixed; this score is optimistic"],
        ["All 45 labelled conversations", "Antibiotic names 100%, symptoms found 99%", "Tuned sets: optimistic"],
        ["Speech: real 72 s conversation", "Word error 0.27 (was 0.73)", "Kannada model + short chunks"],
        ["Speech: 15 FLEURS read sentences", "Kannada model 0.27; stock Whisper above 1.0", "Stock Whisper gives wrong script"],
        ["Speed", "About 3x the recording length", "On a laptop CPU, no GPU"],
    ], widths=(50, 62, 66), size=8.6)

    # ---------------------------------------------------------------- D
    pdf.add_page()
    pdf.h1("Part D - How to run the project")
    pdf.h2("On your computer (everything is already installed)")
    code(pdf, "cd C:\\Users\\HP\\Downloads\\kannada-amr-scribe-final\\proj\\kannada-amr-scribe\n"
              "python -m streamlit run app.py")
    pdf.p("The app opens in the browser at http://localhost:8501. Stop it with Ctrl+C in the terminal.")
    pdf.h2("On a new computer")
    pdf.bullets([
        "Install Python 3.10 or newer from python.org (tick 'Add Python to PATH').",
        "Unzip kannada-amr-scribe-final.zip and open a terminal inside the kannada-amr-scribe folder.",
        "Install the libraries once:  pip install -r requirements.txt",
        "Start the app:  python -m streamlit run app.py",
        "The first audio transcription downloads the Kannada speech model once (about 250 MB, needs internet). Text input needs nothing.",
        "Optional: install ffmpeg (winget install ffmpeg). Without it, audio still works through the built-in decoder.",
    ])
    pdf.h2("Check that everything works")
    code(pdf, "python -m pytest -q                 -> expect: 476 passed (about 2 minutes)\n"
              "python -m eval.run_eval             -> accuracy on all labelled conversations (eval/results.md)\n"
              "python -m audit.audit_pipeline      -> end-to-end audit (expect 389 / 395)\n"
              "python -m eval.asr_combine fleurs   -> speech model comparison table")
    pdf.h2("If something goes wrong")
    pdf.table(["Problem", "Fix"], [
        ["'Port 8501 is not available'", "The app is already running in another window. Close it, or use the address it prints (8502)."],
        ["'python' is not recognised", "Reinstall Python and tick 'Add Python to PATH', or use 'py' instead of 'python'."],
        ["Transcription is slow", "Normal: about 3x the recording length on a laptop. Use short recordings for a demo (the 72 s sample takes about 4 min)."],
        ["Could not load the speech model", "The first run needs internet once. After that it works offline."],
        ["Kannada looks broken in the PDF", "Keep the fonts/ folder next to the app; it holds the Kannada font."],
        ["A test fails after you edit code", "Run  python -m pytest -q -x  to stop at the first failure and read its message."],
    ], widths=(56, 122))

    # ---------------------------------------------------------------- E
    pdf.add_page()
    pdf.h1("Part E - Live demo script (about 5 minutes)")
    pdf.table(["Step", "Do", "Say"], [
        ["1", "Home page", "Documentation helper for ASHA workers; runs offline; never gives medical advice."],
        ["2", "Load a sample -> user03_kn_testcase1.txt -> Load sample",
         "A Kannada conversation about leftover antibiotic tablets. One click gives the whole analysis. Note the DRAFT banner."],
        ["3", "Scroll the Extraction tab", "Every value has its quote. Missing facts say 'Not mentioned', never 'No'."],
        ["4", "5 - AMR Review page", "Only documentation prompts: leftover use, stopped early, strength missing."],
        ["5", "Paste transcript tab -> paste the Rekha transcript -> Analyze text",
         "Mixed Kannada and English; brand name Azithral recognised; reason for stopping found and flagged."],
        ["6", "4 - Report -> switch to Kannada -> reviewer name -> tick -> Approve -> download PDF",
         "Banner turns APPROVED; files are named _APPROVED."],
        ["7 (optional)", "Upload audio -> data/samples/audio/dpisd_kannada_convo_001.mp3",
         "Speech recognition runs on the laptop; about 4 minutes, so start it before you begin talking."],
    ], widths=(16, 78, 84), size=8.6)
    pdf.p("Tip: open the app and load the sample before the presentation starts. Have docs/demo/demo.gif ready in case the live demo fails.", 9.5, MUTED)

    # ---------------------------------------------------------------- F
    pdf.add_page()
    pdf.h1("Part F - Making the PPT (12 slides)")
    pdf.p("Each row is one slide: a title, what to write (3-5 short points), and which picture to use. The pictures are in "
          "docs/demo/frames/ (screenshots), docs/demo/demo.gif, and the poster (export it as an image from the poster page).")
    pdf.table(["#", "Title", "What to put on it", "Picture"], [
        ["1", "Kannada AMR-Aware Medical Voice Scribe", "Your names, guide, institute, date; one line: 'Offline documentation helper for ASHA workers'", "Poster header or 01_home.png"],
        ["2", "The problem", "ASHA notes miss antibiotic details; missing details hide AMR risks (leftovers, pharmacy, stopping early)", "Simple icons or a photo you own"],
        ["3", "Goal and scope", "Conversation -> record + AMR review; Kannada/English/mixed; offline; never diagnoses", "-"],
        ["4", "How it works", "The 7-step pipeline (input -> speech -> speakers -> extraction -> verification -> AMR review -> report)", "Pipeline column of the poster"],
        ["5", "Design choices", "Rules instead of an AI model (traceable, cannot invent); quote behind every value; draft until approved", "-"],
        ["6", "Speech recognition", "Stock Whisper fails on Kannada; Kannada model + 8 s chunks: word errors 73% -> 27%", "Speech table from Part C"],
        ["7", "Demo: extraction", "Symptoms with course, history, medicines with source; 'Not mentioned' never 'No'", "03_analysed_draft.png, 05_history_medicines.png"],
        ["8", "Demo: AMR review", "Documentation prompts only; safety check on every sentence", "06_amr_review.png, 07_amr_prompts.png"],
        ["9", "Report and approval", "11 sections, English + Kannada, reviewer approval, PDF/JSON/CSV/Markdown", "09_report_kannada.png, 12_approved_banner.png"],
        ["10", "Testing and results", "476 tests; 0 negation errors; independent first run vs after fixes (be honest)", "Table from Part C"],
        ["11", "Real-world use", "Home-visit workflow; laptop deployment; pilot steps; privacy and consent", "Real-world column of the poster"],
        ["12", "Limitations and future work", "Synthetic data; speech tested on small samples; next: recordings, human test, native review, user test", "-"],
    ], widths=(8, 40, 82, 48), size=8.2)
    pdf.h2("Tips for the slides")
    pdf.bullets([
        "Keep one idea per slide and few words; say the details aloud.",
        "Show the honest first-run numbers next to the improved ones. Examiners trust that more than perfect scores.",
        "Say clearly that the evaluation data is synthetic and that the tool is not a medical device.",
        "If your course asks for it, add an 'AI assistance' line (the wording is in docs/PRIVACY_ETHICS.md).",
        "Put the demo (slides 7-9) in the middle, when the audience is most attentive.",
    ])
    pdf.h2("Screenshots you can use")
    shot(pdf, "03_analysed_draft.png", "03_analysed_draft.png - results appear with the DRAFT banner", 110)
    shot(pdf, "06_amr_review.png", "06_amr_review.png - AMR documentation review", 110)
    shot(pdf, "09_report_kannada.png", "09_report_kannada.png - Kannada report", 110)
    shot(pdf, "12_approved_banner.png", "12_approved_banner.png - approved by a named reviewer", 110)

    # ---------------------------------------------------------------- G
    pdf.add_page()
    pdf.h1("Part G - Questions you may be asked")
    qa = [
        ("Why not use ChatGPT or another AI model for extraction?",
         "Rules are predictable, every decision can be traced to a sentence, and they cannot make up facts. For medical records that "
         "matters more than flexibility. The cost: new wording must be added to the rules."),
        ("How do you know the extraction is correct?",
         "Every value carries its source sentence, a separate checker re-reads each value against that sentence, and 476 automated tests "
         "plus 45 labelled conversations check it. The honest first-run test on 18 new conversations showed real gaps, which were then fixed."),
        ("Why is the first-run independent score low?",
         "Those conversations used wording the rules had never seen. That is exactly why the test was done. The causes were fixed, but a "
         "human-labelled test is still needed for a final number."),
        ("How accurate is the speech recognition?",
         "About 27% word errors on one real Kannada conversation and on 15 read sentences, with the Kannada fine-tuned model. Stock Whisper "
         "fails on Kannada. Medicine names have not been tested yet."),
        ("Does it give medical advice?",
         "No. It only documents and prompts the ASHA worker to record missing information. A safety check blocks diagnosis, prescribing "
         "or dose wording, and a person approves every report."),
        ("What about privacy?",
         "Everything runs on the laptop. Nothing is uploaded. Only synthetic data and one public recording were used. Real use needs consent, "
         "de-identification and ethics approval."),
        ("What happens if information is missing?",
         "It says 'Not mentioned', never 'No'. For example, if allergies were not discussed, it does not claim 'no allergies'."),
        ("Can it run in a village without internet?",
         "Yes, after a one-time 250 MB model download. Transcription takes about 3 times the recording length on a laptop CPU."),
        ("What would you do next?",
         "Record 5-10 ASHA role-plays to measure medicine-name accuracy, get a human-labelled test set, a native Kannada review, and a short "
         "user test with ASHA workers."),
        ("What was the hardest problem?",
         "Kannada speech: the fine-tuned model skipped two-thirds of a real conversation until the audio was cut into short chunks at pauses."),
    ]
    for q, a in qa:
        pdf.set_font("dv", "B", 10)
        pdf.set_text_color(*ACCENT)
        pdf.multi_cell(0, 5.6, "Q: " + q, new_x="LMARGIN", new_y="NEXT")
        pdf.p("A: " + a, 9.8)

    # ---------------------------------------------------------------- H
    pdf.add_page()
    pdf.h1("Part H - What is still left (needs people)")
    pdf.table(["Task", "Who", "Guide"], [
        ["Record 5-10 ASHA-patient role-plays about antibiotics and measure the speech model on them", "Your team + 2 Kannada speakers",
         "data/asr_benchmark/RECORDING_SCRIPT.md"],
        ["Write and label 15-20 new conversations without looking at the code, then run the evaluation once", "A teammate", "docs/REMAINING_WORK.md"],
        ["Check the Kannada report wording", "A native Kannada speaker", "docs/KANNADA_REVIEW.md"],
        ["15-minute test with 1-3 ASHA workers or a clinician", "Your team", "docs/USER_TEST_KIT.md"],
        ["Record the narrated demo video", "Your team", "docs/DEMO.md"],
    ], widths=(88, 44, 46))
    pdf.box("Be honest about these in your presentation", "Say they are planned next steps, not finished work. "
            "The AI substitutes (rule-blind AI test, AI Kannada review, public-speech benchmark) make them faster but do not replace them.", WARN)

    pdf.h1("Where everything is")
    pdf.table(["File / folder", "What it is"], [
        ["PROJECT_STATUS.pdf", "Full status report (10 pages)"],
        ["FINAL_GUIDE.pdf", "This guide"],
        ["kannada-amr-scribe-final.zip", "The whole project, ready to copy to another computer"],
        ["app.py", "The app"],
        ["scribe/", "All the logic (speech, extraction, medicines, checking, AMR review, report, Kannada labels)"],
        ["data/samples/", "59 sample conversations and 1 real public audio file"],
        ["docs/ROUND10.md", "Technical details of all the work in this round"],
        ["docs/demo/", "demo.gif and 12 screenshots (frames/) for slides"],
        ["Poster", "One-slide poster in your Claude artifacts (Kannada AMR Scribe Poster); export it as PDF or image"],
    ], widths=(54, 124))

    pdf.output(str(OUT))
    return OUT


if __name__ == "__main__":
    print(build())
