# Integrity report: d11_bharatbasket_answer_llm.docx

**Overall risk: 🔴 HIGH**

No meaningful overlap with other submissions. AI-generated text likelihood is high (94%); treat as an indicator, not proof. 42% of the document is shared template text (e.g. the case prompt) and was excluded from scoring.

| Signal | Score |
|---|---|
| Internal peer similarity | 0.0% |
| External source similarity | 0.0% |
| AI-generated likelihood | 93.7% |
| Shared template text excluded | 41.9% |

Format: DOCX · status: ok · 339 words

## AI-generation signals

Method: perplexity(distilgpt2) + stylometry

- signal_burstiness: 1.000
- signal_llm_phrases: 1.000
- signal_personal_voice: 0.673
- signal_vocabulary: 0.000
- signal_perplexity: 0.854
- sentence_length_cv: 0.141
- stock_phrases_per_100w: 13.725
- first_person_and_contractions_per_100w: 0.980
- type_token_ratio: 0.745
- perplexity: 28.754

---
Engine: embedding_model=all-MiniLM-L6-v2, match_threshold=0.8, vector_index=faiss-flat-ip, speech_to_text=faster-whisper/base, ai_estimator=perplexity(distilgpt2) + stylometry, reference_corpus_documents=4
