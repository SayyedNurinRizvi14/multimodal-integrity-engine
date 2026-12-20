"""Detect shared template text (case prompts, instructions, citations).

When many submissions contain the same sentence, that sentence was almost
certainly handed out by the organisers. It is marked as boilerplate and
excluded from every similarity score, so five students answering the same
prompt are not accused of copying each other.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Set

from .config import Config
from .models import Document
from .text_utils import fingerprint


def mark_boilerplate(docs: List[Document], cfg: Config) -> Dict[str, int]:
    """Flag sentences that occur in at least ``boilerplate_min_docs`` documents.

    Returns {fingerprint: number_of_documents} for the flagged sentences.
    """
    seen_in: Dict[str, Set[str]] = defaultdict(set)
    for doc in docs:
        for s in doc.sentences:
            if s.n_words >= cfg.boilerplate_min_words:
                seen_in[fingerprint(s.text)].add(doc.doc_id)

    min_docs = max(2, cfg.boilerplate_min_docs)
    common = {fp: len(ids) for fp, ids in seen_in.items() if len(ids) >= min_docs}
    for doc in docs:
        for s in doc.sentences:
            if fingerprint(s.text) in common:
                s.is_boilerplate = True
    return common


def boilerplate_share(doc: Document) -> float:
    total = doc.n_words
    if not total:
        return 0.0
    return sum(s.n_words for s in doc.sentences if s.is_boilerplate) / total
