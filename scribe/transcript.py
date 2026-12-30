"""Transcript data model, parsing of pasted text into speaker turns, and conservative cleaning."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

ASHA = "ASHA"          # the health-worker / clinician side of the conversation
PATIENT = "Patient"
UNKNOWN = "Unknown"

_PREFIXES = {
    ASHA: ["asha worker", "community health worker", "healthcare worker", "chw", "asha", "health worker", "doctor", "dr", "nurse", "anm", "ಆಶಾ", "ಆಶಾ ಕಾರ್ಯಕರ್ತೆ", "ಡಾಕ್ಟರ್", "ವೈದ್ಯರು", "ಹೆಲ್ತ್ ವರ್ಕರ್"],
    PATIENT: ["patient", "pt", "villager", "ರೋಗಿ", "ಪೇಷೆಂಟ್", "ಪೇಷಂಟ್", "ಮರೀಜ್"],
}
_PREFIX_RE = re.compile(
    r"^\s*[\[(]?(" + "|".join(sorted((p for v in _PREFIXES.values() for p in v), key=len, reverse=True)) + r")[\])]?\s*[:：\-–]\s*",
    re.IGNORECASE,
)

FILLERS_EN = r"\b(?:um+|uh+|er+|erm|hmm+|mm+)\b"
FILLERS_KN = r"(?:ಉಮ್+|ಅಹ್+|ಹ್ಮ್+)"
# tokens that must NEVER be collapsed by de-duplication (negations, numbers, units)
_PROTECTED = re.compile(r"^(ಇಲ್ಲ\w*|ಇಲ್ವ\w*|ಅಲ್ಲ|no|not|never|none|\d+\w*)$", re.IGNORECASE)


@dataclass
class Turn:
    idx: int
    speaker: str
    text: str                       # original text for the turn (never altered)
    start: float | None = None
    end: float | None = None
    confidence: float | None = None  # ASR avg_logprob -> 0..1 (None for typed text)
    speaker_source: str = "labelled"  # labelled | assumed-alternating | unknown | heuristic-gap | edited
    display_label: str = ""          # e.g. "Doctor" when the file said Doctor

    def to_dict(self):
        return asdict(self)


@dataclass
class Transcript:
    turns: list[Turn] = field(default_factory=list)
    source: str = "text"       # text | audio
    language: str = "kn"
    asr_model: str = ""
    notes: list[str] = field(default_factory=list)
    original_turns: list[dict] | None = None   # snapshot of the transcript before the first human correction
    header: list[str] = field(default_factory=list)   # title / metadata lines of a pasted file (NOT speech, never evidence)

    def snapshot_original(self) -> None:
        """Remember the as-transcribed/as-pasted turns once, before any correction."""
        if self.original_turns is None:
            self.original_turns = [t.to_dict() for t in self.turns]

    def original_text(self) -> str:
        return "\n\n".join(f"[{t.speaker}] {t.text}" for t in self.turns)

    def to_dict(self):
        return {"turns": [t.to_dict() for t in self.turns], "source": self.source, "language": self.language,
                "asr_model": self.asr_model, "notes": self.notes, "original_turns": self.original_turns,
                "was_corrected": self.original_turns is not None, "header": self.header}

    @classmethod
    def from_dict(cls, d):
        return cls(turns=[Turn(**t) for t in d.get("turns", [])], source=d.get("source", "text"),
                   language=d.get("language", "kn"), asr_model=d.get("asr_model", ""), notes=d.get("notes", []),
                   original_turns=d.get("original_turns"), header=d.get("header", []))


def strip_markup(raw: str) -> str:
    """Remove copy-paste decoration (markdown bold/italics, bullets, numbering, blockquote marks) so that
    '**ASHA Worker:** Hello', '1. Patient: ...' and '- ASHA: ...' are read like 'ASHA Worker: Hello'."""
    out = []
    for ln in raw.split("\n"):
        ln = re.sub(r"[*_`]+", "", ln)
        ln = re.sub(r"^\s*(?:[>#]+|[-•·▪●]|\d{1,3}[.)])\s+", "", ln)
        ln = ln.replace("\u200b", "").replace("\ufeff", "").replace("\xa0", " ")
        out.append(ln)
    return "\n".join(out)


def _role_for(prefix: str) -> str:
    p = prefix.lower()
    for role, names in _PREFIXES.items():
        if p in [n.lower() for n in names]:
            return role
    return UNKNOWN


# A pasted file often starts with a title and a metadata block ("Language: ...", "Patient: Lakshmi, 32 years",
# "ASHA Worker: ASHA-01", "Location: ...").  That block is file metadata, not speech: it must never become a turn,
# and its contents (name, age, location) must not be extracted as things the patient said.
_META_KEY_RE = re.compile(r"^\s*(?:language|location|setting|date|participants?|scenario|village|recording|case|test case|title|duration|source)\b\s*[:\-–]", re.I)
_META_TITLE_RE = re.compile(r"\btest case\b|\bconversation\b[^.?!]{0,40}\(|^\s*(?:asha\s*worker\s*[–\-]\s*)?patient\s+conversation\b|^\s*(?:sample|dummy|mock)\b[^.?!]{0,60}\bconversation\b", re.I)


def _header_like(block: list[str]) -> bool:
    """A block is header-like if it holds a title or a non-speaker metadata key.  A single labelled dialogue line is not."""
    hit = any((_META_KEY_RE.match(ln) or (len(ln) < 110 and _META_TITLE_RE.search(ln))) for ln in block)
    if not hit:
        return False
    if len(block) == 1 and _PREFIX_RE.match(block[0]) and not _META_KEY_RE.match(block[0]) and not _META_TITLE_RE.search(block[0]):
        return False
    return True


def split_header(text: str) -> tuple[str, list[str]]:
    """Return (text without the metadata header, header lines).  The header is the run of leading blocks (separated by blank
    lines) that hold a title or non-speaker metadata keys, e.g.

        ASHA Worker-Patient Conversation (Test Case 1)          <- title
        Language: Kannada / Patient: Lakshmi, 32 years / ...    <- metadata (speaker words here are NOT turns)

    A file that starts directly with dialogue has none."""
    lines = text.split("\n")
    i, header = 0, []
    while True:
        while i < len(lines) and not lines[i].strip():
            i += 1
        j = i
        while j < len(lines) and lines[j].strip():
            j += 1
        block = lines[i:j]
        if not block or not _header_like(block):
            break
        header += [ln.strip() for ln in block]
        i = j
    rest = "\n".join(lines[i:])
    if header and any(_PREFIX_RE.match(h) and not _META_KEY_RE.match(h) and not _META_TITLE_RE.search(h) for h in header) \
            and not any(_PREFIX_RE.match(ln) for ln in rest.split("\n")):
        # speaker-labelled lines inside the "header" with no dialogue after it: they ARE the dialogue ("Language: Kannada" then turns)
        k = 0
        while k < len(lines) and (not lines[k].strip() or _META_KEY_RE.match(lines[k]) or (len(lines[k]) < 110 and _META_TITLE_RE.search(lines[k]))):
            k += 1
        keep = [ln.strip() for ln in lines[:k] if ln.strip()]
        return "\n".join(lines[k:]), keep
    return (rest if header else text), header


def parse_text(raw: str, speaker_mode: str = "auto") -> Transcript:
    """Turn pasted text into speaker turns.

    speaker_mode:
      auto      - use 'ASHA:'/'Patient:' style prefixes if present; otherwise, if the text has
                  blank-line separated paragraphs, assume strict alternation starting with ASHA
                  (flagged as an assumption); otherwise mark speakers Unknown.
      alternate - always alternate ASHA, Patient, ASHA ... per paragraph/line.
      none      - speakers Unknown.
    """
    raw = strip_markup((raw or "").replace("\r\n", "\n")).strip()
    tr = Transcript(source="text")
    raw, header = split_header(raw)
    raw = raw.strip()
    tr.header = header
    if header:
        tr.notes.append("Ignored the metadata header (title / language / patient / location lines): " + " | ".join(h[:60] for h in header))
    if not raw:
        return tr
    lines = [ln for ln in raw.split("\n")]
    labelled = sum(1 for ln in lines if _PREFIX_RE.match(ln))

    if labelled >= 1 and speaker_mode != "none":   # one labelled line is enough (labels only match known role words)
        cur = None
        for ln in lines:
            if not ln.strip():
                continue
            m = _PREFIX_RE.match(ln)
            if m:
                if cur:
                    tr.turns.append(cur)
                label = m.group(1)
                cur = Turn(idx=len(tr.turns), speaker=_role_for(label), text=ln[m.end():].strip(),
                           speaker_source="labelled", display_label=label)
            elif cur:
                cur.text += " " + ln.strip()
            else:
                # text before the first speaker label (a title such as "Sample ASHA Worker-Patient Conversation") is not speech
                tr.notes.append(f"Ignored a line before the first speaker label: \"{ln.strip()[:80]}\"")
        if cur:
            tr.turns.append(cur)
    else:
        blocks = [b.strip() for b in re.split(r"\n\s*\n", raw) if b.strip()]
        if len(blocks) < 2:  # fall back to line-per-turn
            blocks = [b.strip() for b in lines if b.strip()]
        use_alt = speaker_mode == "alternate" or (speaker_mode == "auto" and len(blocks) >= 2 and "\n\n" in raw)
        for i, b in enumerate(blocks):
            b = " ".join(b.split("\n"))
            if use_alt:
                tr.turns.append(Turn(i, ASHA if i % 2 == 0 else PATIENT, b, speaker_source="assumed-alternating"))
            else:
                tr.turns.append(Turn(i, UNKNOWN, b, speaker_source="unknown"))
        if use_alt:
            tr.notes.append("No speaker labels found: turns were ASSUMED to alternate ASHA/Patient starting with ASHA. "
                            "Please check the speaker labels on the Transcript page.")
        else:
            tr.notes.append("No speaker labels found: speaker roles are Unknown, so advice and patient statements "
                            "cannot be separated reliably.")
    for i, t in enumerate(tr.turns):
        t.idx = i
    return tr


def clean_text(text: str) -> tuple[str, list[str]]:
    """Make text readable without removing medical meaning.

    Only (1) filler sounds, (2) immediate repeated words that are not negations/numbers and
    (3) extra whitespace are touched. Returns (cleaned, change_log).
    """
    log: list[str] = []
    out = re.sub(FILLERS_EN, "", text, flags=re.IGNORECASE)
    out = re.sub(FILLERS_KN, "", out)
    if out != text:
        log.append("removed filler sounds")
    toks, res, removed = out.split(), [], 0
    for tok in toks:
        core = re.sub(r"[^\wಀ-೿]", "", tok)
        prev = re.sub(r"[^\wಀ-೿]", "", res[-1]) if res else None
        if prev and core and core.lower() == prev.lower() and not _PROTECTED.match(core):
            removed += 1
            continue
        res.append(tok)
    if removed:
        log.append(f"collapsed {removed} repeated word(s)")
    cleaned = re.sub(r"\s+([,.?!])", r"\1", " ".join(res)).strip()
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    return cleaned, log


def cleaned_turns(tr: Transcript) -> list[Turn]:
    out = []
    for t in tr.turns:
        c, _ = clean_text(t.text)
        out.append(Turn(**{**t.to_dict(), "text": c}))
    return out
