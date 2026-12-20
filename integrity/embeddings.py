"""Dense sentence embeddings and a cosine-similarity vector index."""
from __future__ import annotations

import logging
from typing import List, Optional, Sequence, Tuple

import numpy as np

from .config import Config

log = logging.getLogger(__name__)


def l2_normalize(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float32)
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return x / norms


class Embedder:
    """all-MiniLM-L6-v2 when available; TF-IDF + LSA as an offline fallback.

    MiniLM maps text to 384-dimensional vectors in which paraphrases sit
    close together, which is what lets the engine catch reworded copying.
    The fallback only sees shared vocabulary, so it is weaker on
    paraphrase; the active backend is written into every report.
    """

    def __init__(self, cfg: Config, force_fallback: bool = False):
        self.cfg = cfg
        self._model = None
        self._tfidf = None
        self._svd = None
        self.backend = "tfidf-lsa"
        if not force_fallback:
            try:
                from sentence_transformers import SentenceTransformer
                self._model = SentenceTransformer(cfg.embedding_model, device="cpu")
                self.backend = cfg.embedding_model.split("/")[-1]
            except Exception as exc:  # noqa: BLE001
                log.warning("Sentence-Transformers model unavailable (%s); "
                            "using the TF-IDF/LSA fallback.", exc)

    @property
    def is_semantic(self) -> bool:
        return self._model is not None

    @property
    def threshold(self) -> float:
        return self.cfg.match_threshold if self.is_semantic else self.cfg.fallback_match_threshold

    def fit(self, corpus: Sequence[str]) -> None:
        """Only the fallback needs fitting (vocabulary of this batch)."""
        if self.is_semantic or not corpus:
            return
        from sklearn.decomposition import TruncatedSVD
        from sklearn.feature_extraction.text import TfidfVectorizer

        self._tfidf = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True,
                                      stop_words="english", min_df=1)
        matrix = self._tfidf.fit_transform(corpus)
        n_comp = min(256, matrix.shape[1] - 1, matrix.shape[0] - 1)
        self._svd = TruncatedSVD(n_components=n_comp, random_state=0) if n_comp >= 16 else None
        if self._svd is not None:
            self._svd.fit(matrix)

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 1), dtype=np.float32)
        if self.is_semantic:
            vecs = self._model.encode(list(texts), batch_size=64, show_progress_bar=False,
                                      normalize_embeddings=True)
            return np.asarray(vecs, dtype=np.float32)
        if self._tfidf is None:
            self.fit(texts)
        matrix = self._tfidf.transform(texts)
        dense = self._svd.transform(matrix) if self._svd is not None else matrix.toarray()
        return l2_normalize(dense)


class VectorIndex:
    """Exact inner-product search over L2-normalised vectors (= cosine).

    FAISS ``IndexFlatIP`` is used when installed, otherwise a NumPy matrix
    product. Both are exact; at this corpus size an approximate index
    (HNSW) would add error without saving time. See the README for the
    10,000-document design.
    """

    def __init__(self, vectors: np.ndarray, owners: List[str]):
        self.vectors = l2_normalize(vectors) if len(vectors) else vectors
        self.owners = np.asarray(owners)
        self._faiss = None
        self.backend = "numpy"
        try:
            import faiss
            if len(self.vectors):
                self._faiss = faiss.IndexFlatIP(self.vectors.shape[1])
                self._faiss.add(self.vectors)
                self.backend = "faiss-flat-ip"
        except Exception:  # noqa: BLE001 - faiss is optional
            self._faiss = None

    def search(self, queries: np.ndarray, k: int, exclude_owner: Optional[str] = None
               ) -> List[List[Tuple[int, float]]]:
        """Top-k neighbours per query, never returning the query's own document."""
        if len(self.vectors) == 0 or len(queries) == 0:
            return [[] for _ in range(len(queries))]
        queries = l2_normalize(queries)
        # Over-fetch so that dropping self-matches still leaves k results.
        fetch = min(len(self.vectors), k + int((self.owners == exclude_owner).sum()) + 1)
        if self._faiss is not None:
            scores, idx = self._faiss.search(queries, fetch)
        else:
            sims = queries @ self.vectors.T
            idx = np.argsort(-sims, axis=1)[:, :fetch]
            scores = np.take_along_axis(sims, idx, axis=1)
        results = []
        for row_idx, row_scores in zip(idx, scores):
            hits = []
            for i, s in zip(row_idx, row_scores):
                if i < 0:
                    continue
                if exclude_owner is not None and self.owners[i] == exclude_owner:
                    continue  # self-match exclusion
                hits.append((int(i), float(s)))
                if len(hits) == k:
                    break
            results.append(hits)
        return results
