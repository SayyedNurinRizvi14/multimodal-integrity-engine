"""Turn PDF, DOCX and MP4 submissions into located sentences and chunks.

Every extractor returns a ``Document``. A file that cannot be read never
raises: it comes back with ``status`` set and a warning, so one broken
upload cannot stop a batch of thousands.
"""
from __future__ import annotations

import logging
import os
from typing import List, Optional

from .asr import AsrUnavailable, NoAudioTrack, SpeechRecognizer, load_audio, rms
from .config import Config
from .models import Document, Segment
from .text_utils import (
    build_chunks,
    merge_asr_fragments,
    normalize_whitespace,
    segments_to_sentences,
    strip_repeated_lines,
)

log = logging.getLogger(__name__)


def extract_pdf(path: str) -> List[Segment]:
    from pypdf import PdfReader

    reader = PdfReader(path)
    raw_pages = [normalize_whitespace(page.extract_text() or "") for page in reader.pages]
    pages = strip_repeated_lines(raw_pages)
    return [Segment(text, page=i + 1) for i, text in enumerate(pages) if text.strip()]


def extract_docx(path: str) -> List[Segment]:
    import docx

    document = docx.Document(path)
    segments: List[Segment] = []
    n = 0
    for para in document.paragraphs:
        text = normalize_whitespace(para.text)
        if not text:
            continue
        n += 1
        segments.append(Segment(text, paragraph=n))
    # Text inside tables is part of the submission too.
    for table in document.tables:
        for row in table.rows:
            cells = [normalize_whitespace(c.text) for c in row.cells if c.text.strip()]
            if cells:
                n += 1
                segments.append(Segment(" | ".join(cells) + ".", paragraph=n))
    return segments


def extract_mp4(path: str, asr: SpeechRecognizer, cfg: Config, doc: Document) -> List[Segment]:
    try:
        audio = load_audio(path)
    except NoAudioTrack:
        doc.status = "no_speech"
        doc.warnings.append("Video has no audio track; nothing to transcribe.")
        return []
    if audio.size == 0 or rms(audio) < cfg.silence_rms_threshold:
        doc.status = "no_speech"
        doc.warnings.append(f"Audio track is silent (RMS {rms(audio):.4f}); nothing to transcribe.")
        return []
    segments = asr.transcribe(audio)
    if not segments:
        doc.status = "no_speech"
        doc.warnings.append("No speech was detected in the audio track.")
    return segments


def load_document(path: str, cfg: Config, asr: Optional[SpeechRecognizer] = None) -> Document:
    doc_id = os.path.basename(path)
    ext = os.path.splitext(path)[1].lower()
    modality = ext.lstrip(".")
    doc = Document(doc_id=doc_id, path=path, modality=modality)

    if not os.path.exists(path) or os.path.getsize(path) == 0:
        doc.status = "empty"
        doc.warnings.append("File is empty (0 bytes); skipped.")
        return doc

    try:
        if ext == ".pdf":
            doc.segments = extract_pdf(path)
        elif ext == ".docx":
            doc.segments = extract_docx(path)
        elif ext == ".mp4":
            if asr is None:
                raise AsrUnavailable("speech recognition disabled")
            doc.segments = extract_mp4(path, asr, cfg, doc)
        else:
            doc.status = "unreadable"
            doc.warnings.append(f"Unsupported file type '{ext}'.")
            return doc
    except AsrUnavailable as exc:
        doc.status = "asr_unavailable"
        doc.warnings.append(f"Could not transcribe video: {exc}")
        return doc
    except Exception as exc:  # noqa: BLE001 - corrupted files raise anything
        doc.status = "unreadable"
        doc.warnings.append(f"Could not read file ({type(exc).__name__}: {exc}).")
        log.warning("%s: %s", doc_id, exc)
        return doc

    if doc.status != "ok":
        return doc

    doc.sentences = segments_to_sentences(doc.segments)
    if modality == "mp4":
        doc.sentences = merge_asr_fragments(doc.sentences)
    if not doc.sentences:
        doc.status = "empty"
        doc.warnings.append("No extractable text (scanned image or blank document?).")
        return doc
    doc.chunks = build_chunks(doc, cfg)
    return doc


def load_reference(path: str, cfg: Config) -> Document:
    """Load one external reference article (Markdown or text).

    The first ``# `` line is the title and an optional ``Source:`` line is
    kept as the citation URL.
    """
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    title, url, body = None, None, []
    for line in lines:
        if line.startswith("# ") and title is None:
            title = line[2:].strip()
        elif line.lower().startswith("source:") and url is None:
            url = line.split(":", 1)[1].strip()
        else:
            body.append(line)
    paragraphs = [p.strip() for p in "\n".join(body).split("\n\n") if p.strip()]
    doc = Document(doc_id=os.path.basename(path), path=path, modality="reference",
                   title=title, source_url=url)
    doc.segments = [Segment(normalize_whitespace(p).replace("\n", " "), paragraph=i + 1)
                    for i, p in enumerate(paragraphs)]
    doc.sentences = segments_to_sentences(doc.segments)
    doc.chunks = build_chunks(doc, cfg)
    return doc
