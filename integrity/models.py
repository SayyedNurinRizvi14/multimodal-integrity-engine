"""Plain data structures shared by every stage of the pipeline."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Segment:
    """A piece of raw text with its location in the source file.

    PDFs carry a page number, DOCX files a paragraph number and videos a
    start/end time in seconds.
    """
    text: str
    page: Optional[int] = None
    paragraph: Optional[int] = None
    start: Optional[float] = None
    end: Optional[float] = None


@dataclass
class Sentence:
    text: str
    page: Optional[int] = None
    paragraph: Optional[int] = None
    start: Optional[float] = None
    end: Optional[float] = None
    is_boilerplate: bool = False

    @property
    def n_words(self) -> int:
        return len(self.text.split())


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    sentences: List[Sentence]
    index: int

    @property
    def text(self) -> str:
        return " ".join(s.text for s in self.sentences)

    @property
    def n_words(self) -> int:
        return sum(s.n_words for s in self.sentences)

    @property
    def boilerplate_ratio(self) -> float:
        total = self.n_words
        if total == 0:
            return 0.0
        return sum(s.n_words for s in self.sentences if s.is_boilerplate) / total

    def location(self) -> dict:
        """Page / paragraph / timestamp range covered by this chunk."""
        loc: dict = {}
        pages = sorted({s.page for s in self.sentences if s.page is not None})
        if pages:
            loc["page"] = pages[0] if len(pages) == 1 else f"{pages[0]}-{pages[-1]}"
        paras = sorted({s.paragraph for s in self.sentences if s.paragraph is not None})
        if paras:
            loc["paragraph"] = paras[0] if len(paras) == 1 else f"{paras[0]}-{paras[-1]}"
        starts = [s.start for s in self.sentences if s.start is not None]
        ends = [s.end for s in self.sentences if s.end is not None]
        if starts and ends:
            loc["timestamp"] = f"{format_ts(min(starts))} - {format_ts(max(ends))}"
        return loc


@dataclass
class Document:
    doc_id: str
    path: str
    modality: str                      # "pdf" | "docx" | "mp4" | "reference"
    segments: List[Segment] = field(default_factory=list)
    sentences: List[Sentence] = field(default_factory=list)
    chunks: List[Chunk] = field(default_factory=list)
    status: str = "ok"                 # ok | empty | unreadable | no_speech | asr_unavailable
    warnings: List[str] = field(default_factory=list)
    title: Optional[str] = None
    source_url: Optional[str] = None

    @property
    def is_usable(self) -> bool:
        return self.status == "ok" and bool(self.chunks)

    @property
    def full_text(self) -> str:
        return " ".join(s.text for s in self.sentences)

    @property
    def n_words(self) -> int:
        return sum(s.n_words for s in self.sentences)


def format_ts(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"
