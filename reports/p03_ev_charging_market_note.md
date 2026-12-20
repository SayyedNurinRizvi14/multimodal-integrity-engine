# Integrity report: p03_ev_charging_market_note.pdf

**Overall risk: 🟠 MEDIUM**

32% of the original text overlaps other submissions; most of it (32%) matches v13_ev_swapping_pitch.mp4 as verbatim copying across formats (video speech vs written document). AI-generated text likelihood is low (8%); treat as an indicator, not proof.

| Signal | Score |
|---|---|
| Internal peer similarity | 31.7% |
| External source similarity | 0.0% |
| AI-generated likelihood | 8.3% |
| Shared template text excluded | 0.0% |

Format: PDF · status: ok · 180 words

**Overlap by submission**

- v13_ev_swapping_pitch.mp4: 31.7% of this document

## Cross-format matches (video ↔ document)

### 1. v13_ev_swapping_pitch.mp4 - verbatim, similarity 1.00

| | Location | Text |
|---|---|---|
| **This submission** | p. 1 | We estimate that a battery swapping station placed next to a busy market can serve around 180 swaps a day, and it breaks even in roughly fourteen months if each swap costs the rider forty rupees. Our recommendation is to partner with neighbourhood petrol pumps, because they already have the land, the power connection and the footfall. |
| **Matched source** | 00:00:04 - 00:00:26 | We estimate that a battery swapping station placed next to a busy market can serve around 180 swaps a day, and it breaks even in roughly 14 months if each swap costs the rider 40 rupees. Our recommendation is to partner with neighborhood petrol pumps, because they already have the land, the power connection and the footfall. |

Sentence similarity 0.99 · word-trigram overlap 0.72

## AI-generation signals

Method: perplexity(distilgpt2) + stylometry

- signal_burstiness: 0.563
- signal_llm_phrases: 0.000
- signal_personal_voice: 0.267
- signal_vocabulary: 0.000
- signal_perplexity: 0.230
- sentence_length_cv: 0.425
- stock_phrases_per_100w: 0.000
- first_person_and_contractions_per_100w: 2.198
- type_token_ratio: 0.731
- perplexity: 66.200

---
Engine: embedding_model=all-MiniLM-L6-v2, match_threshold=0.8, vector_index=faiss-flat-ip, speech_to_text=faster-whisper/base, ai_estimator=perplexity(distilgpt2) + stylometry, reference_corpus_documents=4
