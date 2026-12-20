"""Text cleaning, sentence splitting and sentence-window chunking."""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from typing import Iterable, List, Optional

from .config import Config
from .models import Chunk, Document, Segment, Sentence

_ABBREVIATIONS = {
    "e.g.", "i.e.", "etc.", "vs.", "mr.", "mrs.", "ms.", "dr.", "prof.",
    "inc.", "ltd.", "co.", "fig.", "no.", "approx.", "rs.", "u.s.", "st.",
}
_SENT_BOUNDARY = re.compile(r"(?<=[.!?])[\"')\]]*\s+(?=[\"'(\[]?[A-Z0-9])")
_PAGE_NUMBER = re.compile(r"^\s*(page\s*)?\d+(\s*(of|/)\s*\d+)?\s*$", re.IGNORECASE)
_WORD = re.compile(r"[a-z0-9]+")


def normalize_whitespace(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\u00ad", "")               # soft hyphen
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)     # hyphenated line breaks
    text = re.sub(r"[ \t\f\v]+", " ", text)
    text = re.sub(r"\s*\n\s*", "\n", text)
    return text.strip()


def strip_repeated_lines(pages: List[str], min_share: float = 0.5) -> List[str]:
    """Remove running headers/footers and page numbers from PDF pages.

    A line that appears on at least ``min_share`` of the pages (and on at
    least two pages) is treated as a header or footer.
    """
    if not pages:
        return pages
    line_sets = [set(_line_key(l) for l in p.split("\n") if l.strip()) for p in pages]
    counts: Counter = Counter()
    for s in line_sets:
        counts.update(s)
    threshold = max(2, int(round(min_share * len(pages))))
    repeated = {k for k, c in counts.items() if c >= threshold} if len(pages) > 1 else set()
    cleaned = []
    for page in pages:
        keep = []
        for line in page.split("\n"):
            if not line.strip():
                continue
            if _PAGE_NUMBER.match(line):
                continue
            if _line_key(line) in repeated:
                continue
            keep.append(line.strip())
        cleaned.append(" ".join(keep))
    return cleaned


def _line_key(line: str) -> str:
    # Digits are dropped so "Page 1" and "Page 2" count as the same footer.
    return re.sub(r"\d+", "#", line.strip().lower())


def split_sentences(text: str) -> List[str]:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    parts = _SENT_BOUNDARY.split(text)
    sentences: List[str] = []
    buffer = ""
    for part in parts:
        candidate = (buffer + " " + part).strip() if buffer else part.strip()
        last_word = candidate.split()[-1].lower() if candidate.split() else ""
        if last_word in _ABBREVIATIONS:
            buffer = candidate
            continue
        sentences.append(candidate)
        buffer = ""
    if buffer:
        sentences.append(buffer)
    # Very long "sentences" (bullet lists without full stops) are split on ";".
    out: List[str] = []
    for s in sentences:
        if len(s.split()) > 60 and ";" in s:
            out.extend(p.strip() for p in s.split(";") if p.strip())
        else:
            out.append(s)
    return out


def segments_to_sentences(segments: Iterable[Segment]) -> List[Sentence]:
    """Split each segment into sentences that keep the segment's location.

    Video segments get their time range split across their sentences in
    proportion to the number of words, so every sentence has its own
    approximate timestamp.
    """
    result: List[Sentence] = []
    for seg in segments:
        parts = split_sentences(seg.text)
        if not parts:
            continue
        if seg.start is not None and seg.end is not None:
            total = sum(len(p.split()) for p in parts) or 1
            cursor = seg.start
            span = max(0.0, seg.end - seg.start)
            for p in parts:
                dur = span * len(p.split()) / total
                result.append(Sentence(p, start=cursor, end=cursor + dur))
                cursor += dur
        else:
            for p in parts:
                result.append(Sentence(p, page=seg.page, paragraph=seg.paragraph))
    return result


def merge_asr_fragments(sentences: List[Sentence]) -> List[Sentence]:
    """Speech recognisers often emit half sentences; join them back up."""
    merged: List[Sentence] = []
    for s in sentences:
        if merged and not re.search(r"[.!?][\"')\]]*$", merged[-1].text):
            prev = merged[-1]
            merged[-1] = Sentence(prev.text + " " + s.text, start=prev.start, end=s.end)
        else:
            merged.append(s)
    return merged


def build_chunks(doc: Document, cfg: Config,
                 sentences: Optional[List[Sentence]] = None) -> List[Chunk]:
    """Group consecutive sentences into ~90-word windows with overlap.

    ``sentences`` lets the caller chunk a subset (e.g. the document without
    its shared template text) while keeping the original Sentence objects.
    """
    sents = doc.sentences if sentences is None else sentences
    chunks: List[Chunk] = []
    i = 0
    n = len(sents)
    while i < n:
        window: List[Sentence] = []
        words = 0
        j = i
        while j < n and (words < cfg.chunk_target_words or not window):
            if window and words + sents[j].n_words > cfg.chunk_max_words:
                break
            window.append(sents[j])
            words += sents[j].n_words
            j += 1
        if words >= cfg.min_chunk_words or not chunks:
            chunks.append(Chunk(f"{doc.doc_id}#{len(chunks)}", doc.doc_id, window, len(chunks)))
        elif chunks:
            # A short tail is attached to the previous chunk instead of
            # becoming a tiny chunk of its own.
            chunks[-1].sentences.extend(s for s in window if s not in chunks[-1].sentences)
        if j >= n:
            break
        i = max(i + 1, j - cfg.chunk_overlap_sentences)
    return chunks


def word_tokens(text: str) -> List[str]:
    return _WORD.findall(text.lower())


def fingerprint(text: str) -> str:
    """Order-preserving normalised form used to spot verbatim repeats."""
    return " ".join(word_tokens(text))


def jaccard(a: str, b: str, n: int = 3) -> float:
    """Word n-gram Jaccard overlap: a purely lexical similarity measure."""
    ta, tb = word_tokens(a), word_tokens(b)
    ga = {tuple(ta[i:i + n]) for i in range(max(0, len(ta) - n + 1))}
    gb = {tuple(tb[i:i + n]) for i in range(max(0, len(tb) - n + 1))}
    if not ga or not gb:
        return 0.0
    return len(ga & gb) / len(ga | gb)
