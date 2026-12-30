"""Build docs/PROJECT_STATUS.pdf - a plain-language status report of the whole project.

Run from the project root:  python docs/make_status_pdf.py
All numbers below were copied from files produced by running the code (eval/results*.md, eval/asr_runs/, pytest, audit) on 2026-11-21.
"""
from __future__ import annotations

from pathlib import Path

from fpdf import FPDF
from fpdf.fonts import FontFace

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "PROJECT_STATUS.pdf"

INK = (30, 34, 40)
MUTED = (95, 102, 112)
ACCENT = (22, 92, 125)
SOFT = (232, 240, 245)
OK = (24, 120, 70)
WARN = (170, 95, 10)
BAD = (175, 40, 40)


class Report(FPDF):
    header_title = "Project status report"
    header_date = "23 Nov 2026"

    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("dv", "", 8)
        self.set_text_color(*MUTED)
        self.cell(0, 6, f"Kannada AMR-Aware Medical Voice Scribe  -  {self.header_title}", align="L")
        self.cell(0, 6, self.header_date, align="R", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(210, 215, 220)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(4)

    def footer(self):
        self.set_y(-12)
        self.set_font("dv", "", 8)
        self.set_text_color(*MUTED)
        self.cell(0, 6, f"Page {self.page_no()}", align="C")

    # ---- building blocks
    def h1(self, text):
        if self.get_y() > self.h - 60:
            self.add_page()
        self.ln(3)
        self.set_font("dv", "B", 15)
        self.set_text_color(*ACCENT)
        self.multi_cell(0, 8, text, new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(*ACCENT)
        self.set_line_width(0.6)
        self.line(self.l_margin, self.get_y(), self.l_margin + 30, self.get_y())
        self.set_line_width(0.2)
        self.ln(3)

    def h2(self, text):
        if self.get_y() > self.h - 40:
            self.add_page()
        self.ln(2)
        self.set_font("dv", "B", 11.5)
        self.set_text_color(*INK)
        self.multi_cell(0, 6.5, text, new_x="LMARGIN", new_y="NEXT")
        self.ln(1)

    def p(self, text, size=10, color=INK):
        self.set_font("dv", "", size)
        self.set_text_color(*color)
        self.multi_cell(0, 5.4, text, new_x="LMARGIN", new_y="NEXT")
        self.ln(1.5)

    def bullets(self, items, size=10):
        self.set_font("dv", "", size)
        self.set_text_color(*INK)
        for it in items:
            x = self.get_x()
            self.cell(5, 5.4, "\u2022")
            self.multi_cell(0, 5.4, it, new_x="LMARGIN", new_y="NEXT")
            self.set_x(x)
        self.ln(1.5)

    def box(self, title, text, color=ACCENT):
        self.set_fill_color(*SOFT)
        self.set_draw_color(*color)
        y0 = self.get_y()
        self.set_font("dv", "B", 10)
        self.set_text_color(*color)
        self.multi_cell(0, 6, "  " + title, fill=True, new_x="LMARGIN", new_y="NEXT")
        self.set_font("dv", "", 9.5)
        self.set_text_color(*INK)
        self.multi_cell(0, 5.2, text, fill=True, padding=(1, 3, 3, 3), new_x="LMARGIN", new_y="NEXT")
        self.set_line_width(0.8)
        self.line(self.l_margin, y0, self.l_margin, self.get_y())
        self.set_line_width(0.2)
        self.ln(3)

    def table(self, header, rows, widths=None, size=8.8):
        if self.get_y() > self.h - 50:
            self.add_page()
        self.set_font("dv", "", size)
        self.set_text_color(*INK)
        self.set_draw_color(205, 210, 215)
        head = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=ACCENT)
        self.set_fill_color(246, 248, 250)
        with FPDF.table(self, col_widths=widths, line_height=5, headings_style=head, cell_fill_color=(246, 248, 250),
                        cell_fill_mode="ROWS", text_align="LEFT", padding=1.6) as t:
            r = t.row()
            for h in header:
                r.cell(h)
            for row in rows:
                r = t.row()
                for c in row:
                    r.cell(str(c))
        self.ln(3)


def build():
    pdf = Report(orientation="P", unit="mm", format="A4")
    pdf.set_margins(16, 14, 16)
    pdf.set_auto_page_break(True, 16)
    pdf.add_font("dv", "", str(ROOT / "fonts" / "DejaVuSans.ttf"))
    pdf.add_font("dv", "B", str(ROOT / "fonts" / "DejaVuSans-Bold.ttf"))
    pdf.set_title("Kannada AMR-Aware Medical Voice Scribe - Project status")

    # ------------------------------------------------------------------ cover
    pdf.add_page()
    pdf.set_fill_color(*ACCENT)
    pdf.rect(0, 0, pdf.w, 70, "F")
    pdf.set_xy(16, 18)
    pdf.set_font("dv", "B", 22)
    pdf.set_text_color(255, 255, 255)
    pdf.multi_cell(0, 10, "Kannada AMR-Aware\nMedical Voice Scribe", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("dv", "", 11)
    pdf.set_x(16)
    pdf.multi_cell(0, 6, "Project status report  -  what it does, how it works, what was done, and what is left", new_x="LMARGIN", new_y="NEXT")
    pdf.set_y(78)
    pdf.set_text_color(*INK)
    pdf.p("Date: 23 November 2026        Status: software complete; human-only steps remain (listed in section 9)", 9.5, MUTED)

    pdf.h2("In one paragraph")
    pdf.p("The scribe helps an ASHA worker document a conversation with a patient. It takes the conversation as audio or text "
          "(Kannada, English, a mix of both, or Kannada typed in English letters), writes down what was said, pulls out the medical "
          "facts with the exact sentence behind each one, and checks the antibiotic part for missing or unclear information that "
          "matters for antimicrobial resistance (AMR). It produces an 11-section report in English and draft Kannada. The ASHA worker "
          "corrects and approves it. Everything runs on the laptop; nothing is sent to the internet. It never diagnoses or gives "
          "medical advice.")

    pdf.h2("Where it stands")
    pdf.table(["Area", "Status"], [
        ["Working app (6 pages)", "Done: paste, sample or audio  ->  extraction  ->  AMR review  ->  report  ->  approve  ->  export"],
        ["Automated tests", "476 passing (started this work at 327, with 3 failing on this machine)"],
        ["End-to-end audit", "389 of 395 checks pass (the 6 failures are Kannada-PDF text checks, failing since the original version)"],
        ["Extraction accuracy", "High on the 27 sets it was tuned on; much lower on the first run of 18 truly new conversations (section 6)"],
        ["Kannada speech recognition", "Kannada fine-tuned model + short chunks: word error 27% on a real conversation (section 7)"],
        ["Still needs people", "Real recordings, a human-labelled test, native-speaker check, user test, narrated video"],
    ], widths=(52, 126))

    pdf.box("Honest headline", "On conversations written by someone who never saw the rules, the first run missed many details (for example "
            "who prescribed the antibiotic: 4 of 13) and wrongly attributed 3 facts. Those causes were fixed, but a truly independent, "
            "human-labelled test has not been done yet. The safety rules held every time: no negation errors, no unsafe wording, and "
            "missing information was never turned into a 'no'.", WARN)

    # ------------------------------------------------------------------ 1 what it does
    pdf.add_page()
    pdf.h1("1. What the project does")
    pdf.p("An ASHA worker talks with a patient. Afterwards the scribe turns that conversation into a structured record:")
    pdf.bullets([
        "Patient details: name, age, gender, village (only what was actually said).",
        "Symptoms: present, denied, improving, worsening, resolved, with how long.",
        "Medical history: the patient's own conditions, kept separate from relatives' conditions.",
        "Medicines: name (and how sure), strength, amount per dose, how often, how long, where it came from (doctor, pharmacy, "
        "leftover at home, a neighbour) and whether it is still being taken, stopped or finished.",
        "Allergies: a confirmed allergy is kept separate from a past reaction.",
        "Advice and follow-up given by the ASHA worker.",
        "AMR documentation review: prompts such as 'strength not recorded', 'leftover antibiotic used', 'stopped early'.",
    ])
    pdf.h2("Rules it always follows")
    pdf.bullets([
        "Never invents: anything not said is 'Not mentioned', never 'No'.",
        "Every value shows the exact sentence it came from, so a person can check it.",
        "A separate checker re-reads every value against its sentence and marks anything unsupported as UNVERIFIED.",
        "No diagnosis, no prescribing, no dose advice. A safety check blocks such wording in every AMR sentence.",
        "Every report is a DRAFT until a named reviewer approves it.",
    ])

    # ------------------------------------------------------------------ 2 how it works
    pdf.h1("2. How it works (the technical pipeline)")
    pdf.table(["Step", "What happens", "Tool / file"], [
        ["1. Input", "Upload audio (WAV, MP3, M4A, FLAC, OGG, up to 90 min), paste text, or load a sample", "app.py (Streamlit)"],
        ["2. Audio decoding", "Converted to 16 kHz mono; works without ffmpeg (PyAV fallback)", "scribe/asr.py"],
        ["3. Speech to text", "Kannada fine-tuned Whisper; audio cut at pauses into chunks of 8 s or less; confidence per segment", "faster-whisper, scribe/asr.py"],
        ["4. Who spoke", "Speakers guessed from pauses, questions and typical ASHA phrases; the user confirms", "scribe/diarize.py"],
        ["5. Cleaning", "Removes fillers and repeats only; negations and numbers protected; original kept", "scribe/transcript.py"],
        ["6. Extraction", "Rule-based reading of each sentence: symptoms, history, medicines, allergies, advice", "scribe/extractor.py, medication.py, lexicon.py"],
        ["7. Verification", "Independent re-check of every value against its quoted sentence", "scribe/verify.py"],
        ["8. AMR review", "About 30 documentation rules; one prompt per issue per medicine; safety wording check", "scribe/amr.py, safety.py"],
        ["9. Report", "11 sections, English + draft Kannada; edit, approve, export PDF / JSON / CSV / Markdown", "scribe/report.py, i18n.py"],
        ["10. Storage", "Cases saved in a local SQLite file; can be reopened or deleted", "scribe/storage.py"],
    ], widths=(28, 98, 52))
    pdf.h2("Why rules and not an AI language model?")
    pdf.p("The extractor is deliberately rule-based: it is predictable, every decision can be traced, and it cannot make up text. "
          "The trade-off is that it only understands wording its rules and word lists cover, which is why new phrasings had to be "
          "added after testing (section 6).")

    pdf.h2("The six app pages")
    pdf.table(["Page", "Use"], [
        ["1  Home", "Start: paste, upload audio or load a sample. Results appear on the same page, with the DRAFT banner."],
        ["2  Transcript", "See the original and cleaned text, confirm speakers, correct mistakes and re-run."],
        ["3  Extraction", "All extracted facts with their source sentences and what needs checking."],
        ["4  Report", "Edit any cell, switch English / Kannada, approve with reviewer name, download, save locally."],
        ["5  AMR Review", "Antibiotics found, documentation prompts, short WHO / NCDC education texts."],
        ["6  Learning", "A 12-question AMR quiz for ASHA workers, with explanations and a badge."],
    ], widths=(30, 148))

    # ------------------------------------------------------------------ 3 languages
    pdf.h1("3. Languages it understands")
    pdf.bullets([
        "Kannada script, English, and mixed sentences (for example 'jvara ide, doctor Azithral bardu kottru').",
        "Kannada typed in English letters: symptoms (jvara, kemmu, gantalu novu), yes/no (haudu / illa), numbers (ondu, eradu, aravattaidu), "
        "durations (moru dina), frequencies (dinakke eradu sala) and verbs (tagonde, nilsde, tagondilla).",
        "Spoken Kannada numbers, including compounds (muvatt-naalku = 34, ainooru = 500).",
        "Indian antibiotic brand names in English and Kannada letters for 29 antibiotics (for example Azithral, Mox, Zifi, Ciprobid, "
        "Augmentin), including combination brands such as Norflox-TZ (two antibiotics).",
    ])

    # ------------------------------------------------------------------ 4 work done
    pdf.add_page()
    pdf.h1("4. What was done in this work (round 10)")
    pdf.h2("Fixed the known failures from the earlier status list")
    pdf.table(["Problem", "Now"], [
        ["'My son Ravi, he is 6' - name not found", "Found, flagged 'given by a caregiver - confirm'"],
        ["'My brother had TB. I don't have it.' - denial missed", "TB denied for the patient, present for the brother"],
        ["Leftover syrup given by a parent - source missing", "'Self-administered leftover medicine - no prescription reported'"],
        ["'since the tablets' - medicine not identified", "Linked to the only medicine named earlier, clearly flagged as inferred"],
        ["'The doctor did not prescribe it, I took amoxicillin' - marked the medicine as NOT taken", "Taken, self-obtained, no current prescription"],
        ["'tablets that were at home' - not seen as leftover", "Recognised as leftover"],
        ["'Azithral 500 tablets' - read as a dose of 500 tablets", "Strength '500 (unit not stated)', flagged to check the strip"],
        ["Reason for stopping in the next sentence - missed", "Taken from the next sentence, flagged to verify"],
    ], widths=(95, 83))
    pdf.h2("Audio")
    pdf.bullets([
        "Found and fixed a crash: with the installed audio library (PyAV 19), every transcription failed on this computer.",
        "Works without ffmpeg; refuses recordings over 90 minutes; warns over 20 minutes.",
        "Progress bar with time left; red warning when transcription confidence is low or the output is in the wrong script.",
        "Speaker-role guess no longer depends only on question marks.",
        "Default model changed to a Kannada fine-tuned model, and audio is now transcribed in short chunks (section 7).",
    ])
    pdf.h2("App")
    pdf.bullets([
        "Always-visible DRAFT / APPROVED banner; draft PDFs and Markdown are stamped 'DRAFT - NOT APPROVED'; file names end in _DRAFT or _APPROVED.",
        "Delete a saved case (with a confirmation tick-box). Errors are shown as messages instead of crashing.",
        "All four download buttons were checked in a real browser (correct file, type and name).",
    ])

    pdf.h2("The 'remaining work' - done with clearly labelled AI substitutes")
    pdf.table(["Human step", "Substitute done", "Still needed from people"], [
        ["Independent evaluation by a teammate", "18 conversations written and labelled by a separate AI that never saw the code; run once", "A human-labelled set"],
        ["Record real speech and pick a model", "Measured on 15 public FLEURS Kannada sentences and the real 72 s conversation", "5-10 recorded ASHA role-plays with medicine names"],
        ["Native-speaker review of Kannada", "AI review: wrong labels fixed, list of every change to confirm (KANNADA_REVIEW.md)", "A native speaker's sign-off"],
        ["User feedback", "Ready test kit: consent script, 7 tasks, bilingual form (USER_TEST_KIT.md)", "1-3 ASHA workers or clinicians"],
        ["Demo video", "Silent captioned GIF from a live run (docs/demo/demo.gif) + narration script", "A narrated recording"],
    ], widths=(46, 82, 50))

    # ------------------------------------------------------------------ 5 independent test details
    pdf.h1("5. Bugs found by the independent test")
    pdf.p("The 18 new conversations exposed real weaknesses. Each cause was fixed and tested on different wording:")
    pdf.bullets([
        "Short answers to the ASHA's questions ('What is your name?' -> 'Prakash.') were not read as name, age or village.",
        "The family detector matched 'maga' (son) inside 'nimage' (to you), so questions to the patient looked like questions about a relative. "
        "Polite address words (akka, amma) were also treated as relatives.",
        "'I have gone ten times' (diarrhoea) was read as 'it has gone'; 'cough not stopping' and 'I feel weak, I can't work' were read as denials.",
        "A childhood penicillin reaction and a past Septran rash were recorded as medicines taken now.",
        "'The dentist gave', 'they gave' after a hospital visit, and 'nobody prescribed' were not understood.",
        "The independent checker caught 4 of these errors by itself, which shows the verification step works.",
    ])
    pdf.p("Note: names that come only from the ASHA greeting the patient ('Gowramma, how are you?') are left out on purpose. "
          "Your own Test Case 1 rule says the name must come from the patient.", 9.5, MUTED)

    # ------------------------------------------------------------------ 6 results
    pdf.add_page()
    pdf.h1("6. Results: extraction accuracy")
    pdf.p("Each set is a group of synthetic conversations with hand-written correct answers. 'Tuned' means the rules were improved "
          "after seeing that set, so its score is optimistic. The first-run columns are the honest ones.")
    pdf.table(["Measure", "All 45 (tuned)", "Held-out #3 first run (6)", "Independent first run (18)", "Independent after fixes (18)"], [
        ["Symptoms present found", "99%", "100%", "65%", "98%"],
        ["Symptoms denied (F1)", "1.00", "1.00", "0.95", "1.00"],
        ["History: own conditions found", "82%", "100%", "73%", "87%"],
        ["Antibiotic names (F1)", "1.00", "1.00", "0.90", "1.00"],
        ["Strength / how often / how long", "30/30, 30/30, 29/31", "5/5, 4/5, 5/5", "6/13, 8/13, 9/13", "14/14, 14/14, 12/14"],
        ["Who prescribed it", "30/30", "2/5", "4/13", "14/14"],
        ["Allergy status", "42/45", "4/6", "15/18", "16/18"],
        ["Name / age / village", "16/24, 28/28, 12/13", "4/4, 3/4, 1/1", "1/13, 1/16, 0/9", "5/13, 16/16, 8/9"],
        ["'Not mentioned' kept correctly", "70/70", "9/9", "16/16", "16/16"],
        ["Invented / wrongly attributed facts", "0", "0", "3", "0"],
        ["Negation errors / unsafe AMR wording", "0 / 0", "0 / 0", "0 / 0", "0 / 0"],
    ], widths=(46, 33, 33, 33, 33), size=8.2)
    pdf.box("How to read this", "The rules work well on wording they were built for and the safety rules always held. On new wording, "
            "the first run shows the rules missed many details. After the fixes the independent set scores well too, but that score is now "
            "tuned. Only a fresh, human-labelled test can say how well it really generalises.", ACCENT)

    pdf.h2("Tests and audit")
    pdf.table(["Check", "Result"], [
        ["Automated tests (python -m pytest -q)", "476 passed, 0 failed"],
        ["End-to-end audit (python -m audit.audit_pipeline)", "389 / 395 pass; 6 Kannada-PDF text-extraction checks fail (they also fail on the original zip)"],
        ["Live browser check", "Sample loaded, DRAFT banner shown, all 4 downloads correct, approval changed files to _APPROVED"],
    ], widths=(70, 108))

    # ------------------------------------------------------------------ 7 speech
    pdf.h1("7. Results: Kannada speech recognition")
    pdf.p("WER = word error rate (lower is better; 0.27 means about 27 words wrong per 100). CER = character error rate. "
          "Real-time factor 2.9 means a 1-minute recording takes about 3 minutes on this laptop.")
    pdf.h2("15 real people reading Kannada sentences (Google FLEURS, public)")
    pdf.table(["Model", "WER", "CER", "Speed (x real time)", "What it produced"], [
        ["Whisper tiny (stock)", "1.38", "1.17", "0.2", "Kannada sounds written in English letters"],
        ["Whisper base (stock)", "1.80", "1.10", "0.8", "Urdu script"],
        ["Whisper small (stock)", "1.89", "1.02", "5.3", "Garbled Kannada"],
        ["Whisper medium (stock)", "-", "-", "-", "Stopped after more than 1 hour: not measured"],
        ["Kannada fine-tuned small (default)", "0.27", "0.14", "2.9", "Correct Kannada"],
    ], widths=(52, 16, 16, 28, 66))
    pdf.h2("The real 72-second doctor-patient conversation")
    pdf.table(["Setting", "WER", "CER", "Speed"], [
        ["Stock tiny / base / small", "1.00", "0.85 - 1.00", "0.1 - 5.3"],
        ["Kannada model, normal 30-second windows", "0.73", "0.62", "0.9"],
        ["Kannada model, chunks of 8 s or less (default now)", "0.27", "0.07", "2.9"],
    ], widths=(96, 22, 30, 30))
    pdf.bullets([
        "Kannada model: vasista22/whisper-kannada-small (IIT Madras, Apache-2.0), int8 version, about 250 MB.",
        "With normal 30-second windows it skipped about two-thirds of the words; cutting at pauses into short chunks fixed this.",
        "The benchmark's own rule gives no formal recommendation: this is the only accurate model, but it is slower than the 2x limit.",
        "Not measured yet: how well it hears medicine names. Neither test recording contains any. This needs recorded ASHA role-plays.",
        "The FLEURS score is probably optimistic: the model was trained on other parts of FLEURS.",
    ])

    # ------------------------------------------------------------------ 8 limits
    pdf.add_page()
    pdf.h1("8. Limitations (read before any demo)")
    pdf.bullets([
        "All test conversations are synthetic. No real patient data was used and no user testing was done.",
        "The rules only understand wording they cover; new phrasings, spellings and brand names can be missed (they show as "
        "'Not mentioned', not as wrong facts, in most cases).",
        "Speech recognition: measured on one real conversation and 15 read sentences only; medicine-name accuracy unknown; about 3x the "
        "recording length on a laptop CPU.",
        "Speaker labels from audio are guesses until the user confirms them.",
        "The Kannada report wording was reviewed by an AI, not yet by a native speaker.",
        "Kannada text inside the PDF report cannot be copied back out reliably on Windows; the PDF should be checked by eye.",
    ])

    pdf.h1("9. What still needs people")
    pdf.table(["Step", "Why it matters", "Guide"], [
        ["Record 5-10 ASHA-patient role-plays about antibiotics", "Measure medicine-name accuracy and confirm the speech model", "data/asr_benchmark/RECORDING_SCRIPT.md"],
        ["A teammate writes and labels 15-20 new conversations", "The only truly independent accuracy number", "docs/REMAINING_WORK.md"],
        ["Native Kannada speaker checks the report", "Confirms or corrects the AI-reviewed wording", "docs/KANNADA_REVIEW.md"],
        ["1-3 ASHA workers or clinicians try the app", "Shows what confuses real users", "docs/USER_TEST_KIT.md"],
        ["Record the narrated demo video", "For the submission", "docs/DEMO.md"],
    ], widths=(62, 62, 54))

    # ------------------------------------------------------------------ 10 run
    pdf.h1("10. How to run and test")
    pdf.p("On this computer everything is already installed. Open a terminal and run:")
    pdf.set_font("dv", "", 9)
    pdf.set_fill_color(240, 242, 245)
    pdf.multi_cell(0, 5.4, "cd C:\\Users\\HP\\Downloads\\kannada-amr-scribe-final\\proj\\kannada-amr-scribe\n"
                           "python -m streamlit run app.py          (opens the app at http://localhost:8501)\n"
                           "python -m pytest -q                     (476 tests, about 2 minutes)\n"
                           "python -m eval.run_eval                 (accuracy on all labelled conversations)\n"
                           "python -m audit.audit_pipeline          (end-to-end audit)\n"
                           "python -m eval.asr_combine fleurs       (speech model comparison table)",
                   fill=True, padding=3, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.p("On another computer: unzip kannada-amr-scribe-final.zip, run 'pip install -r requirements.txt', then the same commands. "
          "The first audio transcription downloads the Kannada model once (about 250 MB, internet needed only then).")

    pdf.h2("Main files")
    pdf.table(["File / folder", "Contents"], [
        ["app.py", "The Streamlit app (6 pages)"],
        ["scribe/", "Speech, speakers, extraction, medicines, verification, AMR review, report, Kannada labels, storage"],
        ["data/samples/", "59 sample conversations (synthetic) + 1 real public audio recording"],
        ["data/gold/gold.json", "Correct answers for 45 labelled conversations"],
        ["eval/", "Accuracy and speech benchmarks and their results"],
        ["tests/", "476 automated tests"],
        ["docs/", "REPORT, ROUND10 (details of this work), PRIVACY_ETHICS, REMAINING_WORK, KANNADA_REVIEW, USER_TEST_KIT, DEMO, demo GIF"],
    ], widths=(42, 136))

    # ------------------------------------------------------------------ 11 privacy
    pdf.h1("11. Privacy, safety and AI assistance")
    pdf.bullets([
        "Runs entirely on the local computer. Nothing is uploaded; internet is used only once to download the speech model.",
        "Only synthetic conversations and one public CC-BY role-play recording were used.",
        "Real use would need patient consent, de-identification, protected storage and ethics approval.",
        "Not a medical device: no diagnosis, prescription, resistance prediction or dose advice.",
        "AI assistance: much of this work (fixes, tests, evaluation runs, documentation and this report) was done with an AI coding "
        "assistant (Anthropic's Claude via Claude Code). All numbers come from running the code. The project team should review the code "
        "and claims before submission (see docs/PRIVACY_ETHICS.md).",
    ])

    # demo image, if present
    poster = ROOT / "docs" / "demo" / "poster.png"
    if poster.exists():
        pdf.add_page()
        pdf.h1("Appendix: the app")
        pdf.image(str(poster), w=pdf.w - 32)
        pdf.p("Home page of the app (from the demo GIF, docs/demo/demo.gif).", 9, MUTED)

    pdf.output(str(OUT))
    return OUT


if __name__ == "__main__":
    print(build())
