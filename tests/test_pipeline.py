"""Fast, model-free tests (they use the offline TF-IDF embedder)."""
from __future__ import annotations

import os
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from integrity.boilerplate import mark_boilerplate  # noqa: E402
from integrity.config import Config  # noqa: E402
from integrity.embeddings import VectorIndex  # noqa: E402
from integrity.extract import load_document  # noqa: E402
from integrity.models import Document, Segment  # noqa: E402
from integrity.pipeline import IntegrityEngine  # noqa: E402
from integrity.text_utils import (  # noqa: E402
    build_chunks, jaccard, segments_to_sentences, split_sentences, strip_repeated_lines)

CFG = Config()


def make_doc(doc_id, paragraphs):
    d = Document(doc_id=doc_id, path=doc_id, modality="docx")
    d.segments = [Segment(p, paragraph=i + 1) for i, p in enumerate(paragraphs)]
    d.sentences = segments_to_sentences(d.segments)
    d.chunks = build_chunks(d, CFG)
    return d


def test_sentence_split_keeps_abbreviations():
    s = split_sentences("Margins fell, e.g. in Pune. Costs rose by 4.2 percent. Riders quit!")
    assert s == ["Margins fell, e.g. in Pune.", "Costs rose by 4.2 percent.", "Riders quit!"]


def test_headers_footers_and_page_numbers_are_stripped():
    pages = ["Acme Corp - Confidential\nReal text on page one.\nPage 1",
             "Acme Corp - Confidential\nMore real text here.\nPage 2"]
    cleaned = strip_repeated_lines(pages)
    assert cleaned == ["Real text on page one.", "More real text here."]


def test_chunks_overlap_and_keep_location():
    text = " ".join(f"Sentence number {i} has exactly seven words." for i in range(40))
    d = Document("x.pdf", "x.pdf", "pdf", segments=[Segment(text, page=3)])
    d.sentences = segments_to_sentences(d.segments)
    chunks = build_chunks(d, CFG)
    assert len(chunks) > 1
    assert all(c.location()["page"] == 3 for c in chunks)
    assert chunks[0].sentences[-1] is chunks[1].sentences[0]  # one-sentence overlap


def test_video_timestamps_are_spread_over_sentences():
    seg = Segment("First short sentence here. Second sentence is a bit longer than that.",
                  start=10.0, end=20.0)
    sents = segments_to_sentences([seg])
    assert sents[0].start == 10.0 and sents[-1].end == pytest.approx(20.0)
    assert sents[0].end == pytest.approx(sents[1].start)


def test_self_matches_are_excluded():
    vecs = np.array([[1, 0], [1, 0], [0, 1]], dtype=np.float32)
    idx = VectorIndex(vecs, ["a", "a", "b"])
    hits = idx.search(np.array([[1, 0]], dtype=np.float32), k=2, exclude_owner="a")[0]
    assert [h[0] for h in hits] == [2]


def test_boilerplate_needs_three_documents():
    prompt = "Explain how the company should restore its operating margin within eighteen months."
    docs = [make_doc(f"d{i}", [prompt, f"Original answer number {i} about something else entirely."])
            for i in range(3)]
    common = mark_boilerplate(docs, CFG)
    assert len(common) == 1
    assert all(d.sentences[0].is_boilerplate for d in docs)
    assert not any(d.sentences[1].is_boilerplate for d in docs)


def test_lexical_overlap_separates_copy_from_paraphrase():
    a = "The retailer runs forty two stores and most members never redeem their points."
    assert jaccard(a, a) == 1.0
    assert jaccard(a, "Few shoppers use rewards even though the chain operates many outlets.") < 0.1


def test_empty_and_unknown_files_do_not_crash(tmp_path):
    empty = tmp_path / "empty.pdf"
    empty.write_bytes(b"")
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"%PDF-1.4 this is not really a pdf")
    assert load_document(str(empty), CFG).status == "empty"
    assert load_document(str(broken), CFG).status in ("unreadable", "empty")


def test_end_to_end_offline(tmp_path):
    docx = pytest.importorskip("docx")
    shared = ("Our proposal is to merge the eleven weakest dark stores into seven and only open "
              "a new store once a catchment crosses nine hundred orders a day for three weeks.")
    texts = {
        "a.docx": ["Answer A.", shared, "We would also track cost per order every week."],
        "b.docx": ["Answer B.", shared, "Rider churn is the second number we would watch."],
        "c.docx": ["Answer C.", "Canteen waste fell when a half plate was added to the menu "
                   "at a lower price, and revenue stayed the same over the trial week."],
    }
    for name, paras in texts.items():
        d = docx.Document()
        for p in paras:
            d.add_paragraph(p)
        d.save(tmp_path / name)
    engine = IntegrityEngine(Config(), offline=True, enable_asr=False)
    run = engine.run(str(tmp_path), None)
    res = {r.doc.doc_id: r for r in run.results}
    assert res["a.docx"].per_doc_share.get("b.docx", 0) > 30
    assert "a.docx" not in res["a.docx"].per_doc_share          # never matches itself
    assert res["c.docx"].peer_similarity == 0
    passage = res["a.docx"].peer_passages[0]
    assert passage.match_type == "verbatim" and "query_paragraph" in passage.query_location
