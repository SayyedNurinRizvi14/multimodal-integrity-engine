## Results on the synthetic dataset

Engine: embedding_model=all-MiniLM-L6-v2, match_threshold=0.8, vector_index=faiss-flat-ip, speech_to_text=faster-whisper/base, ai_estimator=perplexity(distilgpt2) + stylometry, reference_corpus_documents=4

### Scenario checks

| Scenario | Result | Evidence |
|---|---|---|
| 1. Cross-modal duplication | ✅ pass | matched p03 (cosine 0.997) at video 00:00:04 - 00:00:26 -> PDF page 1 |
| 2. Paraphrased content | ✅ pass | cosine 0.911 vs word-trigram Jaccard 0.02 (paraphrase); 84.9% of d08 matched |
| 3. Corrupted / empty submissions | ✅ pass | p06_corrupted_empty.pdf: empty, v15_silent_pitch.mp4: no_speech; all other files processed |
| 4. Benign common formatting | ✅ pass | p05: peer 0.0%, template excluded 42.9%; d09: peer 0.0%, template excluded 48.5%; d10: peer 0.0%, template excluded 46.7%; d11: peer 0.0%, template excluded 41.9% |
| 5. Multi-document batch | ✅ pass | 15/15 files have JSON+MD reports |

### Peer copying (document pairs, a pair is flagged when ≥10% of one document matches the other)

| | Predicted copy | Predicted clean |
|---|---|---|
| **Actually copied** | TP = 3 | FN = 0 |
| **Actually independent** | FP = 0 | TN = 75 |

Precision **1.0**, recall **1.0**, F1 **1.0** over 78 document pairs.

### External (reference corpus) matching

TP 1 · FP 0 · FN 0 · TN 12 → precision **1.0**, recall **1.0**

### AI-generated text (threshold 50%)

| | Predicted AI | Predicted human |
|---|---|---|
| **AI-generated** | TP = 1 | FN = 0 |
| **Human-style** | FP = 0 | TN = 10 |

| Document | AI probability | Ground truth |
|---|---|---|
| d07_tulsi_mart_loyalty.docx | 7.2% | human-style |
| d08_tulsi_mart_rewards_rewritten.docx | 8.0% | human-style |
| d09_bharatbasket_answer_ishita.docx | 2.5% | human-style |
| d10_bharatbasket_answer_rohan.docx | 2.8% | human-style |
| d11_bharatbasket_answer_llm.docx | 93.7% | AI |
| d12_canteen_food_waste_study.docx | 2.1% | human-style |
| p01_bharatbasket_answer_aarav.pdf | 3.0% | human-style |
| p02_bharatbasket_answer_kabir.pdf | 1.3% | human-style |
| p03_ev_charging_market_note.pdf | 8.3% | human-style |
| p04_solar_microgrids_term_paper.pdf | 43.8% | human-style |
| p05_bharatbasket_answer_meher.pdf | 2.7% | human-style |

### Threshold sweep (chunk cosine threshold)

| Threshold | Precision | Recall | F1 | Paraphrase caught | Cross-modal caught |
|---|---|---|---|---|---|
| 0.70 | 1.0 | 1.0 | 1.0 | yes | yes |
| 0.75 | 1.0 | 1.0 | 1.0 | yes | yes |
| 0.80 | 1.0 | 1.0 | 1.0 | yes | yes |
| 0.85 | 1.0 | 1.0 | 1.0 | yes | yes |
| 0.90 | 1.0 | 1.0 | 1.0 | yes | yes |
