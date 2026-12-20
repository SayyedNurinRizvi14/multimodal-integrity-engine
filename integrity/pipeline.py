"""End-to-end integrity analysis.

Stages
------
1. Ingest every file (PDF/DOCX text, MP4 speech) into located sentences.
2. Mark shared template sentences as boilerplate.
3. Chunk + embed; index peer chunks and reference-corpus chunks.
4. Chunk retrieval (top-k cosine, self-matches excluded) finds candidate
   overlaps; sentence-level alignment inside each candidate pair produces
   the exact evidence and the coverage percentages.
5. Score: peer %, external %, AI-likelihood %, overall risk + explanation.
"""
from __future__ import annotations

import logging
import os
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

from .ai_detect import AiEstimate, AiTextEstimator
from .asr import SpeechRecognizer
from .boilerplate import boilerplate_share, mark_boilerplate
from .config import Config
from .embeddings import Embedder, VectorIndex
from .extract import load_document, load_reference
from .models import Chunk, Document, Sentence, format_ts
from .text_utils import build_chunks, jaccard

log = logging.getLogger(__name__)

TOP_K = 5


@dataclass
class SentencePair:
    q_idx: int
    o_doc: str
    o_idx: int
    sim: float
    chunk_sim: float


@dataclass
class Passage:
    matched_file: str
    similarity_score: float          # cosine of the best chunk pair
    sentence_similarity: float       # mean cosine of aligned sentences
    lexical_overlap: float           # word-trigram Jaccard (exact-copy signal)
    match_type: str                  # verbatim | near-verbatim | paraphrase
    query_passage: str
    matched_passage: str
    query_location: dict
    matched_location: dict
    n_words: int
    matched_title: Optional[str] = None
    matched_url: Optional[str] = None


@dataclass
class DocResult:
    doc: Document
    peer_similarity: float = 0.0
    external_similarity: float = 0.0
    ai: Optional[AiEstimate] = None
    peer_passages: List[Passage] = field(default_factory=list)
    multimodal_passages: List[Passage] = field(default_factory=list)
    external_passages: List[Passage] = field(default_factory=list)
    per_doc_share: Dict[str, float] = field(default_factory=dict)
    boilerplate_share: float = 0.0
    risk: str = "LOW"
    explanation: str = ""


@dataclass
class RunResult:
    results: List[DocResult]
    engine: dict
    boilerplate: Dict[str, int]
    elapsed_s: float


def _span_location(sents: List[Sentence], prefix: str) -> dict:
    first, last = sents[0], sents[-1]
    loc = {}
    pages = sorted({s.page for s in sents if s.page is not None})
    if pages:
        loc[f"{prefix}_page"] = pages[0] if len(pages) == 1 else f"{pages[0]}-{pages[-1]}"
    paras = sorted({s.paragraph for s in sents if s.paragraph is not None})
    if paras:
        loc[f"{prefix}_paragraph"] = paras[0] if len(paras) == 1 else f"{paras[0]}-{paras[-1]}"
    if first.start is not None and last.end is not None:
        loc[f"{prefix}_timestamp"] = f"{format_ts(first.start)} - {format_ts(last.end)}"
    return loc


class IntegrityEngine:
    def __init__(self, cfg: Optional[Config] = None, offline: bool = False,
                 enable_asr: bool = True):
        self.cfg = cfg or Config()
        self.embedder = Embedder(self.cfg, force_fallback=offline)
        self.asr = SpeechRecognizer(self.cfg) if enable_asr else None
        self.ai = AiTextEstimator(self.cfg, use_perplexity=not offline)

    # ------------------------------------------------------------------ ingest
    def ingest(self, input_dir: str) -> List[Document]:
        files = sorted(
            f for f in os.listdir(input_dir)
            if os.path.splitext(f)[1].lower() in self.cfg.supported_extensions
        )
        docs = []
        for name in files:
            t0 = time.time()
            doc = load_document(os.path.join(input_dir, name), self.cfg, self.asr)
            log.info("%-40s %-6s %-16s %5d words  %.1fs", name, doc.modality, doc.status,
                     doc.n_words, time.time() - t0)
            for w in doc.warnings:
                log.warning("%s: %s", name, w)
            docs.append(doc)
        return docs

    def load_references(self, ref_dir: Optional[str]) -> List[Document]:
        if not ref_dir or not os.path.isdir(ref_dir):
            return []
        refs = [load_reference(os.path.join(ref_dir, f), self.cfg)
                for f in sorted(os.listdir(ref_dir)) if f.lower().endswith((".md", ".txt"))]
        return [r for r in refs if r.chunks]

    # ------------------------------------------------------------------- run
    def run(self, input_dir: str, ref_dir: Optional[str] = None) -> RunResult:
        t0 = time.time()
        docs = self.ingest(input_dir)
        refs = self.load_references(ref_dir)
        return self.analyze(docs, refs, t0)

    def analyze(self, docs: List[Document], refs: List[Document],
                t0: Optional[float] = None) -> RunResult:
        """Score already-ingested documents (lets evaluation sweep thresholds
        without transcribing the videos again)."""
        t0 = t0 or time.time()
        for d in docs:
            for s in d.sentences:
                s.is_boilerplate = False
        usable = [d for d in docs if d.is_usable]
        common = mark_boilerplate(usable, self.cfg)
        # Re-chunk without the shared template text, so a copied paragraph that
        # follows the case prompt is not diluted inside a template-heavy chunk.
        for d in usable:
            original = [s for s in d.sentences if not s.is_boilerplate]
            d.chunks = build_chunks(d, self.cfg, original) if original else build_chunks(d, self.cfg)

        # Fallback embedder learns its vocabulary from this batch.
        self.embedder.fit([c.text for d in usable + refs for c in d.chunks]
                          + [s.text for d in usable + refs for s in d.sentences])

        peer_chunks = [c for d in usable for c in d.chunks]
        ref_chunks = [c for d in refs for c in d.chunks]
        peer_index = self._index(peer_chunks)
        ref_index = self._index(ref_chunks)
        sent_vecs = self._sentence_vectors(usable + refs)

        by_id = {d.doc_id: d for d in usable + refs}
        results = []
        for doc in docs:
            res = DocResult(doc=doc)
            if doc.is_usable:
                res.boilerplate_share = boilerplate_share(doc)
                peer_pairs = self._align(doc, peer_index, peer_chunks, sent_vecs, by_id)
                ext_pairs = self._align(doc, ref_index, ref_chunks, sent_vecs, by_id)
                res.peer_similarity, res.per_doc_share = self._coverage(doc, peer_pairs)
                res.external_similarity, _ = self._coverage(doc, ext_pairs)
                for p in self._passages(doc, peer_pairs, by_id):
                    other = by_id[p.matched_file]
                    if "mp4" in (doc.modality, other.modality) and doc.modality != other.modality:
                        res.multimodal_passages.append(p)
                    else:
                        res.peer_passages.append(p)
                res.external_passages = self._passages(doc, ext_pairs, by_id)
                original = " ".join(s.text for s in doc.sentences if not s.is_boilerplate)
                res.ai = self.ai.estimate(original)
            self._score(res)
            results.append(res)

        engine = {
            "embedding_model": self.embedder.backend,
            "match_threshold": self.embedder.threshold,
            "vector_index": peer_index.backend if peer_index else "n/a",
            "speech_to_text": self.asr.backend if (self.asr and any(
                d.modality == "mp4" and d.status not in ("empty",) for d in docs)) else "not used",
            "ai_estimator": self.ai.method,
            "reference_corpus_documents": len(refs),
        }
        return RunResult(results, engine, common, time.time() - t0)

    # --------------------------------------------------------------- helpers
    def _index(self, chunks: List[Chunk]) -> Optional[VectorIndex]:
        if not chunks:
            return None
        vecs = self.embedder.encode([c.text for c in chunks])
        index = VectorIndex(vecs, [c.doc_id for c in chunks])
        return index

    def _sentence_vectors(self, docs: List[Document]) -> Dict[str, np.ndarray]:
        out = {}
        for d in docs:
            if d.sentences:
                out[d.doc_id] = self.embedder.encode([s.text for s in d.sentences])
        return out

    def _evidence_threshold(self) -> float:
        return self.cfg.evidence_sentence_threshold if self.embedder.is_semantic else 0.45

    def _align(self, doc: Document, index: Optional[VectorIndex], pool: List[Chunk],
               sent_vecs: Dict[str, np.ndarray], by_id: Dict[str, Document]
               ) -> Dict[int, SentencePair]:
        """Best matching sentence (in another document) for each query sentence.

        Route 1: a sentence counts if it sits inside a chunk whose match in the
        other document clears the chunk threshold; that gate stops short
        generic sentences ("Thank you for reading.") from creating matches,
        while still catching paraphrased sentences.
        Route 2: a long sentence (10+ words) that is near-identical (cosine
        >= 0.90) to one elsewhere counts even without the chunk gate.
        """
        if index is None:
            return {}
        queries = [c for c in doc.chunks if c.boilerplate_ratio < self.cfg.boilerplate_chunk_ratio]
        if not queries:
            return {}
        q_vecs = self.embedder.encode([c.text for c in queries])
        hits = index.search(q_vecs, TOP_K, exclude_owner=doc.doc_id)
        sent_pos = {id(s): i for i, s in enumerate(doc.sentences)}
        best: Dict[int, SentencePair] = {}
        thr_chunk = self.embedder.threshold
        thr_sent = self._evidence_threshold()
        dq = sent_vecs[doc.doc_id]

        for chunk, chunk_hits in zip(queries, hits):
            for cand_i, chunk_sim in chunk_hits:
                if chunk_sim < thr_chunk:
                    continue
                cand = pool[cand_i]
                other = by_id[cand.doc_id]
                opos = {id(s): i for i, s in enumerate(other.sentences)}
                o_idx = [opos[id(s)] for s in cand.sentences
                         if id(s) in opos and not s.is_boilerplate]
                if not o_idx:
                    continue
                do = sent_vecs[other.doc_id][o_idx]
                for s in chunk.sentences:
                    if s.is_boilerplate or s.n_words < 4:
                        continue
                    qi = sent_pos[id(s)]
                    sims = do @ dq[qi]
                    j = int(np.argmax(sims))
                    sim = float(sims[j])
                    if sim < thr_sent:
                        continue
                    pair = SentencePair(qi, other.doc_id, o_idx[j], sim, chunk_sim)
                    prev = best.get(qi)
                    if prev is None or (sim, chunk_sim) > (prev.sim, prev.chunk_sim):
                        best[qi] = pair

        # Second route: a long sentence that is near-identical to a sentence in
        # another document counts on its own, even when the surrounding windows
        # line up differently (e.g. a copied paragraph after new intro text).
        strong = self.cfg.strong_sentence_threshold if self.embedder.is_semantic else 0.85
        min_w = self.cfg.strong_sentence_min_words
        q_idx = [i for i, s in enumerate(doc.sentences)
                 if not s.is_boilerplate and s.n_words >= min_w]
        if q_idx:
            for oid in sorted({c.doc_id for c in pool} - {doc.doc_id}):
                other = by_id[oid]
                o_idx = [i for i, s in enumerate(other.sentences)
                         if not s.is_boilerplate and s.n_words >= min_w]
                if not o_idx:
                    continue
                sims = dq[q_idx] @ sent_vecs[oid][o_idx].T
                for row, qi in enumerate(q_idx):
                    j = int(np.argmax(sims[row]))
                    sim = float(sims[row, j])
                    if sim >= strong and (qi not in best or sim > best[qi].sim):
                        best[qi] = SentencePair(qi, oid, o_idx[j], sim, sim)
        return best

    @staticmethod
    def _coverage(doc: Document, pairs: Dict[int, SentencePair]) -> Tuple[float, Dict[str, float]]:
        scored_words = sum(s.n_words for s in doc.sentences if not s.is_boilerplate)
        if not scored_words:
            return 0.0, {}
        matched = sum(doc.sentences[i].n_words for i in pairs)
        per_doc: Dict[str, int] = defaultdict(int)
        for i, p in pairs.items():
            per_doc[p.o_doc] += doc.sentences[i].n_words
        share = {k: round(100.0 * v / scored_words, 1) for k, v in per_doc.items()}
        return round(100.0 * matched / scored_words, 1), share

    def _passages(self, doc: Document, pairs: Dict[int, SentencePair],
                  by_id: Dict[str, Document]) -> List[Passage]:
        """Group aligned sentences into contiguous, human-readable passages."""
        by_other: Dict[str, List[SentencePair]] = defaultdict(list)
        for p in pairs.values():
            by_other[p.o_doc].append(p)
        passages: List[Passage] = []
        for other_id, plist in by_other.items():
            plist.sort(key=lambda p: p.q_idx)
            runs: List[List[SentencePair]] = [[plist[0]]]
            for p in plist[1:]:
                last = runs[-1][-1]
                if p.q_idx - last.q_idx <= 2 and abs(p.o_idx - last.o_idx) <= 3:
                    runs[-1].append(p)
                else:
                    runs.append([p])
            other = by_id[other_id]
            for run in runs:
                q_sents = [doc.sentences[p.q_idx] for p in run]
                o_idx = sorted({p.o_idx for p in run})
                o_sents = [other.sentences[i] for i in o_idx]
                q_text = " ".join(s.text for s in q_sents)
                o_text = " ".join(s.text for s in o_sents)
                lex = jaccard(q_text, o_text)
                mtype = "verbatim" if lex >= 0.6 else "near-verbatim" if lex >= 0.25 else "paraphrase"
                passages.append(Passage(
                    matched_file=other_id,
                    similarity_score=round(max(p.chunk_sim for p in run), 3),
                    sentence_similarity=round(float(np.mean([p.sim for p in run])), 3),
                    lexical_overlap=round(lex, 3),
                    match_type=mtype,
                    query_passage=q_text,
                    matched_passage=o_text,
                    query_location=_span_location(q_sents, "query"),
                    matched_location=_span_location(o_sents, "matched"),
                    n_words=sum(s.n_words for s in q_sents),
                    matched_title=other.title,
                    matched_url=other.source_url,
                ))
        passages.sort(key=lambda p: (-p.n_words * p.sentence_similarity))
        return passages[: self.cfg.max_matches_per_section]

    def _score(self, res: DocResult) -> None:
        cfg = self.cfg
        doc = res.doc
        if not doc.is_usable:
            res.risk = "NOT_EVALUATED"
            res.explanation = ("File could not be evaluated: " + " ".join(doc.warnings)
                               + " Flag for manual review or ask for a re-upload.")
            return
        ai_p = res.ai.probability if res.ai and res.ai.probability is not None else 0.0
        sim = max(res.peer_similarity, res.external_similarity)
        if sim >= cfg.high_similarity or ai_p >= cfg.high_ai:
            res.risk = "HIGH"
        elif sim >= cfg.medium_similarity or ai_p >= cfg.medium_ai:
            res.risk = "MEDIUM"
        else:
            res.risk = "LOW"
        res.explanation = explain(res, cfg)


def explain(res: DocResult, cfg: Config) -> str:
    """Plain-English summary a reviewer can verify in under 30 seconds."""
    parts = []
    doc = res.doc
    top = sorted(res.per_doc_share.items(), key=lambda kv: -kv[1])
    if res.peer_similarity >= cfg.medium_similarity and top:
        main, share = top[0]
        kinds = {p.match_type for p in res.peer_passages + res.multimodal_passages
                 if p.matched_file == main}
        kind = ("verbatim copying" if kinds == {"verbatim"} else
                "paraphrased content" if kinds == {"paraphrase"} else "copied or reworded content")
        cross = any(p.matched_file == main for p in res.multimodal_passages)
        parts.append(f"{res.peer_similarity:.0f}% of the original text overlaps other submissions; "
                     f"most of it ({share:.0f}%) matches {main} as {kind}"
                     + (" across formats (video speech vs written document)" if cross else "") + ".")
    elif res.peer_similarity > 0:
        parts.append(f"Minor overlap with other submissions ({res.peer_similarity:.0f}% of the text).")
    else:
        parts.append("No meaningful overlap with other submissions.")

    if res.external_similarity >= cfg.medium_similarity and res.external_passages:
        src = res.external_passages[0]
        name = src.matched_title or src.matched_file
        parts.append(f"{res.external_similarity:.0f}% matches the external source '{name}'.")
    elif res.external_similarity > 0:
        parts.append(f"Small overlap with external sources ({res.external_similarity:.0f}%).")

    if res.ai and res.ai.probability is not None:
        p = res.ai.probability
        level = "high" if p >= cfg.high_ai else "elevated" if p >= cfg.medium_ai else "low"
        parts.append(f"AI-generated text likelihood is {level} ({p:.0f}%); treat as an indicator, "
                     f"not proof.")
    if res.boilerplate_share > 0:
        parts.append(f"{res.boilerplate_share * 100:.0f}% of the document is shared template text "
                     f"(e.g. the case prompt) and was excluded from scoring.")
    if doc.modality == "mp4":
        parts.append("Text comes from an automatic speech transcript; timestamps locate each match.")
    return " ".join(parts)
