"""ASHA learning module: multiple-choice questions on AMR and antibiotic documentation.

Content is general awareness material aligned with WHO / NCDC (India) community messages and the
project's documentation-first scope. It contains no dosing or drug-selection questions.
Questions are English only in this prototype (Kannada translation is future work).
"""
from __future__ import annotations

QUESTIONS = [
    {"id": "q1", "topic": "AMR basics",
     "q": "What is antimicrobial resistance (AMR)?",
     "options": ["Microbes stop responding to medicines that used to work against them",
                 "An allergy to antibiotic tablets",
                 "A side effect that appears after taking any medicine",
                 "A vaccine-preventable fever"],
     "answer": 0, "why": "AMR means bacteria and other microbes no longer respond to medicines that once worked, making infections harder to treat."},
    {"id": "q2", "topic": "AMR basics",
     "q": "Which of these contributes to AMR?",
     "options": ["Overuse and misuse of antibiotics", "Washing hands", "Completing vaccinations", "Safe drinking water"],
     "answer": 0, "why": "Overuse and misuse of antibiotics are major drivers of AMR. Hygiene, vaccination and clean water reduce infections."},
    {"id": "q3", "topic": "Responsible use",
     "q": "Antibiotics are medicines against which kind of germ?",
     "options": ["Bacteria", "Viruses such as those causing the common cold", "Both equally", "None of them"],
     "answer": 0, "why": "Antibiotics act on bacteria. They do not work against viral illnesses, and deciding whether one is needed is for a qualified clinician."},
    {"id": "q4", "topic": "Responsible use",
     "q": "A neighbour offers a patient his leftover antibiotic tablets. What is the right message?",
     "options": ["Do not use leftover or shared antibiotics; see a health professional",
                 "Take them if the symptoms look similar",
                 "Take half the strip to be safe",
                 "Mix them with the patient's other medicines"],
     "answer": 0, "why": "Leftover or shared antibiotics should not be used; antibiotics are taken only when prescribed by a qualified health professional."},
    {"id": "q5", "topic": "Documentation",
     "q": "A patient says 'the doctor gave me antibiotics' but cannot name them. How should the ASHA worker record this?",
     "options": ["Antibiotic mentioned; name 'Not mentioned'; ask to see the prescription or packaging if possible",
                 "Write the most common antibiotic name",
                 "Leave the antibiotic out of the record",
                 "Write 'no antibiotics'"],
     "answer": 0, "why": "Record exactly what was said, mark the unknown as 'Not mentioned', and verify with the prescription or the prescriber. Never guess a name."},
    {"id": "q6", "topic": "Documentation",
     "q": "The patient was not asked about allergies. What should the record say?",
     "options": ["Allergies: Not mentioned", "No known allergies", "Allergic to penicillin", "Leave the field out"],
     "answer": 0, "why": "Missing information must never be turned into a negative. 'Not mentioned' is different from 'no known allergies'."},
    {"id": "q7", "topic": "Documentation",
     "q": "Which details are useful to record about an antibiotic the patient reports?",
     "options": ["Name, dose, how often, how many days, who prescribed it, whether still taking",
                 "Only the colour of the tablet",
                 "Only the price paid",
                 "Nothing; the doctor will ask again"],
     "answer": 0, "why": "These details help the treating professional understand the medicine history. Record only what the patient actually reports."},
    {"id": "q8", "topic": "Documentation",
     "q": "A patient says they took antibiotics for two days and stopped. What should you do?",
     "options": ["Record it, note the reason for stopping if given, and refer to the doctor; do not tell the patient to restart or stop",
                 "Tell the patient to restart immediately",
                 "Tell the patient the infection is now resistant",
                 "Ignore it"],
     "answer": 0, "why": "ASHA workers document and refer. Decisions about continuing, stopping or changing medicine belong to a qualified clinician."},
    {"id": "q9", "topic": "Misuse awareness",
     "q": "Buying antibiotics without a prescription is…",
     "options": ["A practice to discourage; antibiotics should be used when prescribed",
                 "Fine if the pharmacy allows it",
                 "Recommended for fever",
                 "Required before visiting a doctor"],
     "answer": 0, "why": "Community messages advise using antibiotics only when prescribed by a certified health professional."},
    {"id": "q10", "topic": "Referral",
     "q": "A patient has a fever for several days and has been self-medicating. What is an appropriate ASHA action?",
     "options": ["Document what was taken and refer the patient to the PHC / doctor",
                 "Suggest a stronger antibiotic",
                 "Wait a few more weeks",
                 "Advise doubling the dose"],
     "answer": 0, "why": "Document and refer to the health facility. Suggesting medicines or doses is outside the ASHA documentation role."},
    {"id": "q11", "topic": "Referral",
     "q": "Which situation should be escalated to a health facility rather than managed at home?",
     "options": ["Symptoms that persist or worsen, or any danger sign", "A mild cough that has just started and is improving",
                 "A routine vaccination reminder", "A request for a health leaflet"],
     "answer": 0, "why": "Persistent or worsening illness and danger signs should be referred to the nearest health facility."},
    {"id": "q12", "topic": "AMR basics",
     "q": "What does this scribe's AMR review do?",
     "options": ["Flags missing or unclear antibiotic documentation and shows education",
                 "Diagnoses resistant infections",
                 "Chooses the best antibiotic",
                 "Tells patients when to stop medicine"],
     "answer": 0, "why": "The AMR review only flags documentation gaps and gives education. It never diagnoses, predicts resistance or recommends medicines."},
]

BADGES = [(100, "AMR Champion"), (80, "Stewardship Star"), (60, "Awareness Builder"), (0, "Getting Started")]


def grade(answers: dict[str, int]) -> dict:
    """answers: {question_id: chosen_option_index}. Unanswered questions count as wrong."""
    correct = sum(1 for q in QUESTIONS if answers.get(q["id"]) == q["answer"])
    pct = round(100 * correct / len(QUESTIONS))
    badge = next(name for th, name in BADGES if pct >= th)
    return {"correct": correct, "total": len(QUESTIONS), "percent": pct, "badge": badge}
