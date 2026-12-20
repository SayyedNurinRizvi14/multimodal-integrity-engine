# Batch integrity summary

Generated 2026-12-20 15:58 UTC · 15 files · 103.4s

Engine: embedding_model=all-MiniLM-L6-v2, match_threshold=0.8, vector_index=faiss-flat-ip, speech_to_text=faster-whisper/base, ai_estimator=perplexity(distilgpt2) + stylometry, reference_corpus_documents=4

## Scores

| File | Format | Risk | Peer % | External % | AI % | Template excluded % | Status |
|---|---|---|---|---|---|---|---|
| [d07_tulsi_mart_loyalty.docx](d07_tulsi_mart_loyalty.md) | docx | HIGH | 85 | 0 | 7 | 0 | ok |
| [d08_tulsi_mart_rewards_rewritten.docx](d08_tulsi_mart_rewards_rewritten.md) | docx | HIGH | 85 | 0 | 8 | 0 | ok |
| [d09_bharatbasket_answer_ishita.docx](d09_bharatbasket_answer_ishita.md) | docx | LOW | 0 | 0 | 2 | 48 | ok |
| [d10_bharatbasket_answer_rohan.docx](d10_bharatbasket_answer_rohan.md) | docx | LOW | 0 | 0 | 3 | 47 | ok |
| [d11_bharatbasket_answer_llm.docx](d11_bharatbasket_answer_llm.md) | docx | HIGH | 0 | 0 | 94 | 42 | ok |
| [d12_canteen_food_waste_study.docx](d12_canteen_food_waste_study.md) | docx | LOW | 0 | 0 | 2 | 0 | ok |
| [p01_bharatbasket_answer_aarav.pdf](p01_bharatbasket_answer_aarav.md) | pdf | HIGH | 40 | 0 | 3 | 33 | ok |
| [p02_bharatbasket_answer_kabir.pdf](p02_bharatbasket_answer_kabir.md) | pdf | HIGH | 78 | 0 | 1 | 48 | ok |
| [p03_ev_charging_market_note.pdf](p03_ev_charging_market_note.md) | pdf | MEDIUM | 32 | 0 | 8 | 0 | ok |
| [p04_solar_microgrids_term_paper.pdf](p04_solar_microgrids_term_paper.md) | pdf | HIGH | 0 | 81 | 44 | 0 | ok |
| [p05_bharatbasket_answer_meher.pdf](p05_bharatbasket_answer_meher.md) | pdf | LOW | 0 | 0 | 3 | 43 | ok |
| [p06_corrupted_empty.pdf](p06_corrupted_empty.md) | pdf | NOT_EVALUATED | 0 | 0 | n/a | 0 | empty |
| [v13_ev_swapping_pitch.mp4](v13_ev_swapping_pitch.md) | mp4 | HIGH | 81 | 0 | n/a | 0 | ok |
| [v14_edtech_planner_pitch.mp4](v14_edtech_planner_pitch.md) | mp4 | LOW | 0 | 0 | n/a | 0 | ok |
| [v15_silent_pitch.mp4](v15_silent_pitch.md) | mp4 | NOT_EVALUATED | 0 | 0 | n/a | 0 | no_speech |

## Peer similarity matrix

Cell = % of the row file's original text that matches the column file (template text excluded).

| | d07 | d08 | d09 | d10 | d11 | d12 | p01 | p02 | p03 | p04 | p05 | p06 | v13 | v14 | v15 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| d07 | · | **85** |  |  |  |  |  |  |  |  |  |  |  |  |  |
| d08 | **85** | · |  |  |  |  |  |  |  |  |  |  |  |  |  |
| d09 |  |  | · |  |  |  |  |  |  |  |  |  |  |  |  |
| d10 |  |  |  | · |  |  |  |  |  |  |  |  |  |  |  |
| d11 |  |  |  |  | · |  |  |  |  |  |  |  |  |  |  |
| d12 |  |  |  |  |  | · |  |  |  |  |  |  |  |  |  |
| p01 |  |  |  |  |  |  | · | **40** |  |  |  |  |  |  |  |
| p02 |  |  |  |  |  |  | **78** | · |  |  |  |  |  |  |  |
| p03 |  |  |  |  |  |  |  |  | · |  |  |  | **32** |  |  |
| p04 |  |  |  |  |  |  |  |  |  | · |  |  |  |  |  |
| p05 |  |  |  |  |  |  |  |  |  |  | · |  |  |  |  |
| p06 |  |  |  |  |  |  |  |  |  |  |  | · |  |  |  |
| v13 |  |  |  |  |  |  |  |  | **81** |  |  |  | · |  |  |
| v14 |  |  |  |  |  |  |  |  |  |  |  |  |  | · |  |
| v15 |  |  |  |  |  |  |  |  |  |  |  |  |  |  | · |

## Shared template sentences (excluded from scoring)

- (6 files) read the case carefully before you begin
- (6 files) bharatbasket is a mid sized grocery delivery company operating in six indian cities
- (6 files) over the last four quarters its order volume has grown by 38 percent but its operating margin has fallen from 4 1 percent to 1 2 percent
- (6 files) customer complaints about late deliveries have doubled and the company is losing riders to competitors that pay higher incentives
- (6 files) the board has asked the leadership team for a plan that restores profitability within eighteen months without slowing growth
- (6 files) your task is to diagnose the main causes of the margin decline propose no more than three priority initiatives and explain how each initiati…
- (6 files) answers must not exceed 1 000 words
- (6 files) all figures in the case are fictional and provided for evaluation only
- (6 files) cite any external sources you use
- (5 files) case prompt campus case challenge 2026 round 1
