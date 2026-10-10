"""Read an SOP document and split it into numbered sentences K1, K2, ...

Every BPMN element Runut makes points back to these numbers, so the
numbering must be stable: the same text always gives the same sentences.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# Words that end in a full stop but do not end a sentence (case-insensitive,
# written without the final dot). Indonesian first, then common English ones.
ABBREVIATIONS = frozenset({
    "dll", "dsb", "dst", "dkk", "no", "bpk", "ibu", "sdr", "sdri", "yth", "tgl",
    "rp", "hlm", "hal", "jl", "dr", "drs", "ir", "prof", "pt", "cv", "tbk",
    "mis", "spt", "a.n", "u.p", "u.b", "s.d",
    "e.g", "i.e", "etc", "vs", "mr", "mrs", "ms", "approx", "dept",
})

# "1.", "2)", "a.", "b)", "-", "•" or "*" at the start of a line.
LIST_MARKER = re.compile(r"^\s*(?:\d{1,3}[.)]|[A-Za-z][.)]|[-•*])\s+")

# End of a sentence: . ! or ?, maybe closing brackets/quotes, then a space,
# then something that can start a sentence (capital letter, digit, bracket, quote).
SENTENCE_END = re.compile(r"[.!?][)\]\"'”’]*(?=\s+[A-Z0-9(\[\"“‘])")


@dataclass(frozen=True)
class Sentence:
    id: str    # "K1", "K2", ...
    text: str


def load_sop(path: str | Path) -> str:
    """Return the plain text of a .txt, .pdf or .docx SOP."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".txt":
        return path.read_text(encoding="utf-8-sig")
    if suffix == ".pdf":
        import pdfplumber  # imported here: only needed for PDFs

        with pdfplumber.open(path) as pdf:
            return "\n".join(page.extract_text() or "" for page in pdf.pages)
    if suffix == ".docx":
        import docx

        # Each Word paragraph is its own block, so separate them by a blank line.
        return "\n\n".join(p.text for p in docx.Document(str(path)).paragraphs)
    raise ValueError(f"Unsupported SOP file '{path.name}': use .txt, .pdf or .docx")


def _blocks(text: str) -> list[str]:
    """Group lines into blocks: a list item or a paragraph, wrapped lines joined."""
    blocks: list[str] = []
    current: list[str] = []
    for line in text.splitlines():
        if not line.strip():
            if current:
                blocks.append(" ".join(current))
                current = []
            continue
        marker = LIST_MARKER.match(line)
        if marker:
            if current:
                blocks.append(" ".join(current))
            current = [line[marker.end():].strip()]
        else:
            current.append(line.strip())
    if current:
        blocks.append(" ".join(current))
    return [b for b in blocks if b]


def _is_abbreviation(block: str, dot_index: int) -> bool:
    """Is the full stop at dot_index the end of an abbreviation like 'dll.'?"""
    start = dot_index
    while start > 0 and not block[start - 1].isspace() and block[start - 1] not in "([\"'“‘":
        start -= 1
    word = block[start:dot_index].casefold()
    return word in ABBREVIATIONS or (len(word) == 1 and word.isalpha())  # "A." initial


def _split_block(block: str) -> list[str]:
    sentences, start = [], 0
    for match in SENTENCE_END.finditer(block):
        if block[match.start()] == "." and _is_abbreviation(block, match.start()):
            continue
        sentences.append(block[start:match.end()].strip())
        start = match.end()
    rest = block[start:].strip()
    if rest:
        sentences.append(rest)
    return sentences


def split_sentences(text: str) -> list[Sentence]:
    """Number every sentence of the SOP: K1, K2, ..."""
    parts = [s for block in _blocks(text) for s in _split_block(re.sub(r"\s+", " ", block))]
    return [Sentence(id=f"K{i}", text=s) for i, s in enumerate(parts, 1)]
