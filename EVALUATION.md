# Evaluation

All numbers below come from `python scripts/evaluate.py --sweep`, run on the 15-file synthetic set in `sample_submissions/` against the ground truth in `sample_submissions/dataset_manifest.json`. The full generated tables are in [`evaluation/results.md`](evaluation/results.md) and [`evaluation/results.json`](evaluation/results.json).

Engine settings: `all-MiniLM-L6-v2` embeddings, FAISS `IndexFlatIP`, chunk match threshold 0.80, faster-whisper `base`, AI estimate = distilgpt2 perplexity + stylometry, 4 reference-corpus articles.

## 1. Metrics

### Scenario checks

| Scenario | Result | Evidence |
|---|---|---|
| 1. Cross-modal duplication | pass | `v13` matched `p03` (cosine 0.997), video 00:00:04-00:00:26 -> PDF page 1 |
| 2. Paraphrased content | pass | `d08` vs `d07`: cosine 0.911 while word-trigram Jaccard is 0.02; 84.9% of `d08` matched |
| 3. Corrupted / empty | pass | `p06` reported `empty`, `v15` reported `no_speech`; all other files processed |
| 4. Shared template text | pass | `p05`, `d09`, `d10`, `d11`: peer similarity 0.0% with 42-49% template text excluded |
| 5. Batch run | pass | 15/15 files have a JSON and a Markdown report, plus `SUMMARY.md` and the similarity matrix |

### Peer copying (78 document pairs; a pair is flagged when at least 10% of one document matches the other)

| | Predicted copy | Predicted clean |
|---|---|---|
| **Actually copied** | TP = 3 | FN = 0 |
| **Actually independent** | FP = 0 | TN = 75 |

Precision 1.0 · Recall 1.0 · F1 1.0

### External (reference corpus) matching
TP 1 · FP 0 · FN 0 · TN 12 -> precision 1.0, recall 1.0

### AI-generated text (threshold 50%)

| | Predicted AI | Predicted human |
|---|---|---|
| **AI-generated** | TP = 1 | FN = 0 |
| **Human-style** | FP = 0 | TN = 10 |

`d11` (LLM-written) scores 93.7%; every human-style document scores below 9%, except `p04` at 43.8% (see failure 3).

### Threshold sweep (chunk cosine threshold)

| Threshold | Precision | Recall | F1 | Paraphrase caught | Cross-modal caught |
|---|---|---|---|---|---|
| 0.70 | 1.0 | 1.0 | 1.0 | yes | yes |
| 0.75 | 1.0 | 1.0 | 1.0 | yes | yes |
| 0.80 | 1.0 | 1.0 | 1.0 | yes | yes |
| 0.85 | 1.0 | 1.0 | 1.0 | yes | yes |
| 0.90 | 1.0 | 1.0 | 1.0 | yes | yes |

**How to read these numbers:** a perfect score on 15 synthetic files built for this test does not show the engine is perfect. The positives are few (3 copy pairs, 1 external copy, 1 AI document) and the texts are clean. The sweep is flat because every planted copy is strong; real submissions would show a trade-off. The failures below matter more than the totals.

## 2. Failure analysis

### Failure 1 - A verbatim copy was missed because of the case prompt (found and fixed)
- **What happened:** in an earlier run, `p02` (three paragraphs copied word for word from `p01`) scored **0.0%** peer similarity. Pair recall was 0.667 and F1 0.8 at the default threshold.
- **Why:** both files start with the same ~150-word case prompt. Chunks were built *before* template sentences were removed, so the copied paragraphs shared chunks with template text. Those chunks were skipped as mostly-template, and the copied sentences were never used as queries.
- **Fix:** after template detection, each document is re-chunked from its non-template sentences only (`integrity/pipeline.py`). After the fix `p02` scores 77.6% and recall is 1.0.
- **Lesson:** any filtering step that runs before chunking can hide real evidence. A regression test with "template + copied paragraph" should guard this.

### Failure 2 - The original author is flagged as well as the copier
- **What happens:** `p01` (the original) is rated **HIGH** (40.4%) because `p02` copied it. `p03` (the source of the sentences read aloud in `v13`) is rated **MEDIUM** (31.7%).
- **Why:** similarity is symmetric, and the engine has no information about who wrote first.
- **How to resolve it:** use submission timestamps or version history to mark the earlier file as the likely *source*, report it under a separate "your work was reused by..." section, and leave it out of its own risk band. Until then the README says reviewers must decide direction.

### Failure 3 - AI estimate is unsure on formal, reference-style text
- **What happens:** `p04` is human-style but copies an encyclopedic reference article. It scores **43.8%** AI likelihood, close to the 50% line.
- **Why:** formal, information-dense text is very predictable to a language model (low perplexity) and has even sentence lengths, the same signals that point to machine text.
- **How to resolve it:** skip the AI estimate on passages already explained by peer or external matches, calibrate the score on labelled platform data, and report a "cannot tell" band (for example 35-65%) instead of a single number.

### Limitation - clean synthetic speech
The videos use the operating system's text-to-speech voice, so transcription is almost perfect. Accented speech, background noise and Hinglish would lower transcript quality and cosine scores. Real recordings, Whisper `small`, or a multilingual embedding model would be the next tests.

## 3. Trade-offs

| Choice | Why | What it costs |
|---|---|---|
| `all-MiniLM-L6-v2` (384-d) | Small (~90 MB), fast on CPU, good at paraphrase (cosine 0.91 on the paraphrase pair) | Lower accuracy than `all-mpnet-base-v2`; English-only |
| FAISS `IndexFlatIP` (exact) | At this size exact search is instant and loses no recall | Does not scale to millions of vectors; HNSW / IVF-PQ for production (README section 5) |
| Chunk gate + sentence alignment | Chunk match finds candidates; sentence match gives exact, citable evidence | Two thresholds to tune; very short copied sentences (<10 words) are only caught inside a matching chunk |
| Whisper `base` (faster-whisper, int8, VAD) | Faster than real time on a laptop CPU; VAD stops invented text on silence | Less accurate than `small`/`medium` on accents and noise |
| distilgpt2 perplexity + stylometry | Free, transparent, every feature value is in the report | Not a trained detector; an indicator only, never proof |
| Local reference corpus | Free and reproducible, as the brief allows | Only catches copies of sources that are in the corpus |
