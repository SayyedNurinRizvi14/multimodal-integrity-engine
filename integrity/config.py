"""Central configuration. Every threshold used by the pipeline lives here."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Tuple


@dataclass
class Config:
    # --- Chunking -----------------------------------------------------------
    # Chunks are built from whole sentences. Small chunks give precise
    # citations; the overlap keeps a copied passage from being split in two.
    chunk_target_words: int = 90
    chunk_max_words: int = 140
    chunk_overlap_sentences: int = 1
    min_chunk_words: int = 12

    # --- Embeddings ---------------------------------------------------------
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    # Cosine similarity at or above which two chunks count as overlapping.
    # Tuned on the synthetic dataset (see EVALUATION.md).
    match_threshold: float = 0.80
    # The offline TF-IDF fallback produces lower cosine values for the same
    # overlap, so it gets its own threshold.
    fallback_match_threshold: float = 0.55
    # Sentence-level evidence inside a chunk pair that already passed the
    # chunk threshold. Paraphrased sentences typically score 0.6-0.9.
    evidence_sentence_threshold: float = 0.62
    # Long sentences this similar to a sentence elsewhere are matched even
    # if their surrounding chunks line up differently.
    strong_sentence_threshold: float = 0.90
    strong_sentence_min_words: int = 10

    # --- Boilerplate (shared prompt / template text) ------------------------
    # A sentence that appears (near-)verbatim in this many different
    # submissions is treated as shared template text and ignored for scoring.
    boilerplate_min_docs: int = 3
    boilerplate_min_words: int = 6
    # A chunk is skipped as a query if at least this share of its words is
    # boilerplate.
    boilerplate_chunk_ratio: float = 0.5

    # --- Speech recognition --------------------------------------------------
    asr_model: str = "base"          # faster-whisper / whisper model size
    asr_language: str = "en"
    silence_rms_threshold: float = 0.003  # below this the audio is "silent"

    # --- AI-generated text estimate -----------------------------------------
    ai_min_words: int = 80           # below this the estimate is "insufficient"
    perplexity_model: str = "distilgpt2"

    # --- Risk bands ----------------------------------------------------------
    high_similarity: float = 40.0    # % of a document matched elsewhere
    medium_similarity: float = 15.0
    high_ai: float = 85.0
    medium_ai: float = 60.0

    # --- Output ------------------------------------------------------------
    max_matches_per_section: int = 25
    supported_extensions: Tuple[str, ...] = field(
        default_factory=lambda: (".pdf", ".docx", ".mp4")
    )


DEFAULT_CONFIG = Config()
