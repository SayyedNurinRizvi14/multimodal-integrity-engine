"""Estimate how likely a text is to be machine-generated.

Two signals are combined:

1. **Perplexity** under a small language model (distilgpt2). Text that an
   LLM wrote tends to be *predictable* to another LLM, so its perplexity is
   low. Only used when ``transformers`` and ``torch`` are installed.
2. **Stylometric features** that need no model:
   - *burstiness*: humans mix short and long sentences, LLM prose is even;
   - density of stock LLM phrases ("it is important to note", "furthermore");
   - first-person voice and contractions, which humans use far more;
   - vocabulary variety (type-token ratio on the first 300 words).

Each feature is mapped to a 0-1 "AI-likeness" value and the values are
combined with fixed, documented weights. This is an *indicator* for a
reviewer, never proof on its own; very short texts return no estimate.
"""
from __future__ import annotations

import logging
import math
import re
import statistics
from dataclasses import dataclass
from typing import Dict, Optional

from .config import Config
from .text_utils import split_sentences, word_tokens

log = logging.getLogger(__name__)

LLM_PHRASES = [
    "it is important to note", "it is worth noting", "in conclusion", "furthermore",
    "moreover", "additionally", "in today's", "plays a crucial role", "plays a pivotal role",
    "a key role", "delve", "landscape", "leverage", "leveraging", "multifaceted",
    "holistic", "robust", "seamless", "seamlessly", "ensure", "ensuring", "foster",
    "fostering", "navigate", "navigating", "overall,", "in summary", "ultimately",
    "a testament to", "paving the way", "stakeholders", "comprehensive", "streamline",
    "enhance", "enhancing", "crucial", "pivotal", "dynamic", "ever-evolving",
    "not only", "by doing so", "this approach", "strategic", "synergy", "empower",
]
FIRST_PERSON = {"i", "i'm", "i've", "i'd", "me", "my", "mine", "we", "we're", "our", "us"}
_CONTRACTION = re.compile(r"\b\w+'(t|s|re|ve|ll|d|m)\b", re.IGNORECASE)


def _clip(x: float) -> float:
    return max(0.0, min(1.0, x))


@dataclass
class AiEstimate:
    probability: Optional[float]          # 0-100, None if not enough text
    method: str
    features: Dict[str, float]

    def to_dict(self) -> dict:
        return {"probability": self.probability, "method": self.method,
                "features": {k: round(v, 3) for k, v in self.features.items()}}


class AiTextEstimator:
    WEIGHTS_WITH_PPL = {"perplexity": 0.35, "burstiness": 0.20, "llm_phrases": 0.20,
                        "personal_voice": 0.15, "vocabulary": 0.10}
    WEIGHTS_NO_PPL = {"burstiness": 0.32, "llm_phrases": 0.32,
                      "personal_voice": 0.22, "vocabulary": 0.14}

    def __init__(self, cfg: Config, use_perplexity: bool = True):
        self.cfg = cfg
        self._lm = None
        self._tok = None
        if use_perplexity:
            try:
                import torch  # noqa: F401
                from transformers import AutoModelForCausalLM, AutoTokenizer
                self._tok = AutoTokenizer.from_pretrained(cfg.perplexity_model)
                self._lm = AutoModelForCausalLM.from_pretrained(cfg.perplexity_model)
                self._lm.eval()
            except Exception as exc:  # noqa: BLE001
                log.info("Perplexity model unavailable (%s); stylometry only.", exc)
                self._lm = None

    @property
    def method(self) -> str:
        return (f"perplexity({self.cfg.perplexity_model}) + stylometry"
                if self._lm is not None else "stylometry (burstiness, phrasing, voice, vocabulary)")

    def perplexity(self, text: str) -> Optional[float]:
        if self._lm is None:
            return None
        import torch
        enc = self._tok(text, return_tensors="pt", truncation=True, max_length=512)
        if enc["input_ids"].shape[1] < 20:
            return None
        with torch.no_grad():
            loss = self._lm(**enc, labels=enc["input_ids"]).loss
        return float(math.exp(loss.item()))

    def estimate(self, text: str) -> AiEstimate:
        words = word_tokens(text)
        if len(words) < self.cfg.ai_min_words:
            return AiEstimate(None, "insufficient text (< %d words)" % self.cfg.ai_min_words, {})

        sentences = [s for s in split_sentences(text) if len(s.split()) >= 3]
        lengths = [len(s.split()) for s in sentences] or [len(words)]
        mean_len = statistics.mean(lengths)
        cv = statistics.pstdev(lengths) / mean_len if mean_len else 0.0
        lower = " " + " ".join(text.lower().split()) + " "
        phrase_hits = sum(lower.count(p) for p in LLM_PHRASES)
        phrase_rate = phrase_hits / len(words) * 100          # hits per 100 words
        first_person = sum(1 for w in re.findall(r"[a-z']+", text.lower()) if w in FIRST_PERSON)
        contractions = len(_CONTRACTION.findall(text))
        voice_rate = (first_person + contractions) / len(words) * 100
        sample = words[:300]
        ttr = len(set(sample)) / len(sample)

        scores = {
            # cv ~0.25 (very even) -> 1.0 ; cv ~0.65 (bursty) -> 0.0
            "burstiness": _clip((0.65 - cv) / 0.40),
            # 0 stock phrases -> 0.0 ; 2.5+ per 100 words -> 1.0
            "llm_phrases": _clip(phrase_rate / 2.5),
            # lots of I/we and contractions -> human
            "personal_voice": _clip(1.0 - voice_rate / 3.0),
            # LLM prose reuses fewer, more formal words: high TTR on short text
            # is human-like, mid TTR with formal tone is neutral.
            "vocabulary": _clip((0.72 - ttr) / 0.20),
        }
        raw = {"sentence_length_cv": cv, "stock_phrases_per_100w": phrase_rate,
               "first_person_and_contractions_per_100w": voice_rate, "type_token_ratio": ttr}

        ppl = self.perplexity(text)
        if ppl is not None:
            # ppl <= 20 -> very predictable (AI-like) ; ppl >= 80 -> human-like
            scores["perplexity"] = _clip((80.0 - ppl) / 60.0)
            raw["perplexity"] = ppl
            weights = self.WEIGHTS_WITH_PPL
        else:
            weights = self.WEIGHTS_NO_PPL

        combined = sum(weights[k] * scores[k] for k in weights)
        # Spread the combined score with a logistic curve centred at 0.5 so
        # clear cases end near 0 or 100 and borderline ones stay near 50.
        probability = 100.0 / (1.0 + math.exp(-9.0 * (combined - 0.5)))
        feats = {**{f"signal_{k}": v for k, v in scores.items()}, **raw}
        return AiEstimate(round(probability, 1), self.method, feats)
