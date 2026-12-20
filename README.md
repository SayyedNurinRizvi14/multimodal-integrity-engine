# Multimodal Submission Integrity Engine

A Python pipeline that reads **PDF reports, DOCX summaries and MP4 video pitches**, finds where a submission overlaps with other submissions or with external sources, estimates how likely the text is to be AI-generated, and writes an **explainable audit report** for each file. Every flagged passage comes with the matching text and its page number, paragraph number or video timestamp, so a reviewer can check a claim in seconds.

```bash
python run_integrity_check.py --input_dir ./sample_submissions --output_dir ./reports
```

| What a reviewer gets | Where |
|---|---|
| One JSON + one Markdown report per submission | `reports/<file>.json`, `reports/<file>.md` |
| Batch overview: risk table + peer-similarity matrix + shared template text | `reports/SUMMARY.md`, `reports/summary_matrix.csv`, `reports/summary_scores.csv` |
| Accuracy against the ground truth | `EVALUATION.md`, `evaluation/results.md` |

---

## 1. Setup

Python 3.9+ on CPU. No GPU and no paid API is needed.

**One command (installs everything, builds the dataset, runs the engine, evaluates it and runs the tests):**

```bash
./setup_and_run.sh          # Linux / macOS
setup_and_run.bat           # Windows
```

**Step by step:**

```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/build_sample_data.py                      # optional: rebuild the dataset
python run_integrity_check.py --input_dir ./sample_submissions --output_dir ./reports
python scripts/evaluate.py --sweep                       # metrics -> evaluation/results.md
python -m pytest -q tests
```

The first run downloads three small open models (about 300 MB in total) from Hugging Face: `all-MiniLM-L6-v2` (embeddings), Whisper `base` (speech-to-text, via faster-whisper) and `distilgpt2` (perplexity). Use `--offline` to run without any download (TF-IDF embeddings and a stylometry-only AI estimate; see §6).

| Option | Default | Meaning |
|---|---|---|
| `--input_dir` | `./sample_submissions` | folder with `.pdf`, `.docx`, `.mp4` files |
| `--output_dir` | `./reports` | where reports are written |
| `--reference_dir` | `./reference_corpus` | local external-source corpus (`''` disables) |
| `--asr_model` | `base` | Whisper size: `tiny`, `base`, `small` |
| `--threshold` | `0.80` | chunk cosine similarity needed for a match |
| `--offline` | off | never download models |
| `--no_asr` | off | skip video transcription |

---

## 2. How it works

```
 PDF ──► pypdf ─► strip headers/footers/page numbers ─┐
 DOCX ─► python-docx (paragraphs + tables) ───────────┼─► sentences with location
 MP4 ──► PyAV audio ─► silence check ─► Whisper ──────┘   (page / paragraph / timestamp)
                                                          │
                     shared-template detection ◄──────────┤  sentences in ≥3 files = boilerplate
                                                          ▼
                     sentence-window chunks (~90 words, 1-sentence overlap)
                                                          ▼
                     all-MiniLM-L6-v2 embeddings (384-d, L2-normalised)
                          │                                    │
              peer index (FAISS IndexFlatIP)        reference-corpus index
                          ▼                                    ▼
         top-5 chunk search, own document excluded, cosine ≥ 0.80
                          ▼
         sentence alignment inside each matched chunk pair (cosine ≥ 0.62)
         + near-identical long sentences anywhere (cosine ≥ 0.90)
                          ▼
   peer % · external % · AI-likelihood % ─► risk band ─► JSON + Markdown + summary matrix
```

### Task 1 - Ingestion and normalisation (`integrity/extract.py`, `integrity/text_utils.py`)
- **PDF:** text per page with `pypdf`. Lines that repeat on at least half of the pages (running headers and footers) and bare page numbers ("Page 3", "3 of 7") are removed before anything else, so they can never create false matches.
- **DOCX:** every paragraph and every table row, keeping the paragraph number as the location (DOCX has no fixed pages).
- **MP4:** the audio track is decoded with PyAV (no system ffmpeg needed) and transcribed with **Whisper base** through faster-whisper, with voice-activity detection on so silent stretches cannot produce invented text. Each Whisper segment's time range is shared across its sentences in proportion to their length, so every sentence carries its own timestamp.
- **Normalisation:** Unicode NFKC, soft hyphens and hyphenated line breaks removed, whitespace collapsed, sentences split with abbreviation handling ("e.g.", "Rs.", "Dr.").
- **Chunking:** sentences are grouped into windows of about 90 words (max 140) with a one-sentence overlap. Chunks never cut a sentence in half, which keeps citations readable. (The brief suggests 200-400 tokens; I chose smaller windows because each match is then pinned to a precise page or timestamp. See *Assumptions*.)
- **Bad files never stop the batch:** a zero-byte file, a corrupt PDF, a scanned PDF with no text, a video with no audio track or a silent one all return a report with `status` set (`empty`, `unreadable`, `no_speech`) and a warning, and the remaining files are processed.

### Task 2 - Indexing and peer similarity (`integrity/embeddings.py`, `integrity/pipeline.py`)
- Chunks and sentences are embedded with **sentence-transformers/all-MiniLM-L6-v2** (384 dimensions, L2-normalised, so the inner product equals cosine similarity).
- Chunks go into a **FAISS `IndexFlatIP`** (NumPy fallback). Search is exact; at this size an approximate index would only add error.
- For each chunk of a submission the engine takes the top 5 neighbours and **drops every chunk that belongs to the same file** before ranking (self-match exclusion, unit-tested).
- A neighbour at cosine ≥ 0.80 opens a candidate pair. Inside that pair every sentence is aligned with its best counterpart (cosine ≥ 0.62). Using the chunk as a gate and the sentence as evidence stops short generic sentences from matching on their own, while still showing exactly which sentences overlap.
- A second route catches verbatim copies whose surrounding windows line up differently (for example a copied paragraph placed after new intro text): any sentence of 10+ words with cosine ≥ 0.90 to a sentence in another file counts as a match on its own.
- **Peer similarity %** = words in aligned sentences ÷ words of original (non-template) text. A per-file breakdown (`similarity_by_document`) feeds the summary matrix.

### Task 3 - External and AI signals
- **External similarity** (`reference_corpus/`): the same retrieval runs against a local corpus of reference articles, each with a title and source line. Swapping in a real corpus (Wikipedia dumps, past submissions, a search API) only means adding files or a loader; the scoring is unchanged.
- **AI-generated likelihood** (`integrity/ai_detect.py`) combines two families of evidence:
  - **perplexity** under `distilgpt2`: machine text is unusually predictable to another language model;
  - **stylometry**: sentence-length *burstiness* (people mix short and long sentences), density of stock assistant phrases ("it is important to note", "furthermore", "leverage"), first-person voice and contractions, and vocabulary variety.

  Each signal is mapped to 0-1 and combined with fixed weights, then spread through a logistic curve. Texts under 80 words get no estimate. Every feature value is written into the report so the score can be inspected, and the report labels it an *indicator, not proof*.
- The JSON keeps the three signals separate: `peer_similarity_percentage`, `external_similarity_percentage`, `ai_generated_probability`.

### Task 4 - Citation and explainability (`integrity/report.py`)
For every overlap the report shows:
- the offending passage from the submission and the matched passage from the source, side by side;
- locations on both sides: `query_page` / `query_paragraph` / `query_timestamp` and `matched_page` / `matched_paragraph` / `matched_timestamp`;
- the chunk cosine score, the mean sentence cosine and the **word-trigram Jaccard overlap**, plus a label: `verbatim` (Jaccard ≥ 0.6), `near-verbatim` or `paraphrase` (high meaning overlap, low word overlap);
- a plain-English summary, e.g. *"83% of the original text overlaps other submissions; most of it (83%) matches p01_… as verbatim copying. 48% of the document is shared template text (e.g. the case prompt) and was excluded from scoring."*

Matches across formats (video ↔ document) are listed under `multimodal_matches`; same-format matches under `peer_matches`; reference-corpus matches under `external_matches`.

### Risk band
| Band | Rule |
|---|---|
| HIGH | peer or external similarity ≥ 40%, or AI likelihood ≥ 85% |
| MEDIUM | peer or external similarity ≥ 15%, or AI likelihood ≥ 60% |
| LOW | everything else |
| NOT_EVALUATED | file could not be read (empty, corrupt, no speech) |

All thresholds live in `integrity/config.py`.

---

## 3. The five scenarios

| Scenario | How the engine handles it |
|---|---|
| 1. Cross-modal duplication | The video's Whisper transcript is chunked and indexed like any document, so a paragraph read aloud matches the PDF. The match is reported under `multimodal_matches` with the video timestamp and the PDF page. |
| 2. Paraphrase | Matching uses semantic embeddings, so reworded sentences still score high cosine while their word-trigram Jaccard stays low; the report labels them `paraphrase` and shows both scores. |
| 3. Corrupted / empty | Zero-byte files, unreadable PDFs, videos without an audio track and silent videos (RMS energy check + VAD) are reported as `NOT_EVALUATED` with a reason; the batch continues. |
| 4. Common template text | Any sentence that appears in 3 or more submissions is treated as shared material (case prompt, instructions, citations), excluded from every score, and listed in `SUMMARY.md`. Chunks that are mostly template text are not used as queries. |
| 5. Batch | One command processes the whole folder and writes per-file JSON/MD reports plus a summary table and an asymmetric similarity matrix. |

---

## 4. Sample data and evaluation

`sample_submissions/` holds 15 synthetic files (6 PDF, 6 DOCX, 3 MP4) with built-in relationships, documented in `sample_submissions/dataset_manifest.json`:

| Relationship | Files |
|---|---|
| Exact copy across documents | `p02` copies three paragraphs of `p01` page 2 |
| Cross-modal copy | `v13` (video) reads two sentences of `p03` aloud |
| Paraphrase | `d08` rewrites every sentence of `d07` |
| External copy | `p04` copies a reference article in `reference_corpus/` |
| AI-generated | `d11` answer generated by a large language model |
| Shared template | the same ~150-word case prompt opens 6 files |
| Fully original controls | `d12`, `v14` (plus the original answers `p05`, `d09`, `d10`) |
| Degraded | `p06` zero-byte PDF, `v15` video with no audio track |

All companies, people and figures are fictional; no real student data is used. The videos are made by `scripts/build_sample_data.py` with the operating system's text-to-speech voice, so the dataset can be rebuilt from scratch.

`python scripts/evaluate.py --sweep` scores the reports against the manifest (pair-level precision/recall, confusion matrices, scenario checks and a threshold sweep). Results and failure analysis: **[EVALUATION.md](EVALUATION.md)**.

---

## 5. Scaling to 10,000 submissions

The prototype processes the 15-file set in well under a minute on a laptop CPU. For a challenge with 10,000 submissions (about 7,000 documents and 3,000 short videos), the same stages become independent workers connected by a queue.

**Architecture**

```
upload ─► object storage (S3/GCS) ─► queue (SQS / Redis Streams / Kafka)
            ├─► extract workers (CPU)   PDF/DOCX text, page metadata
            ├─► ASR workers (GPU)       Whisper, batched
            └─► embed workers (GPU)     MiniLM, batches of 256
                      ▼
          vector DB (Qdrant / Milvus / pgvector)  +  metadata DB (Postgres)
                      ▼
          match workers: top-k search per chunk ─► sentence alignment ─► scores
                      ▼
          report workers ─► JSON/Markdown to storage ─► reviewer dashboard
```

**Compute**
- *Extraction* is cheap and CPU-bound: a few hundred ms per document; 20 CPU workers clear 7,000 documents in a few minutes.
- *ASR* is the bottleneck. Whisper `base` runs faster than real time on CPU, but at 2 minutes per pitch, 3,000 videos is 100 hours of audio. One T4/L4 GPU with faster-whisper (int8/float16, batched) transcribes roughly 50-100x real time, so 1-2 hours; two GPUs halve that. VAD removes silence first, which also cuts cost.
- *Embedding*: ~10,000 files × ~15 chunks = ~150k chunks plus ~1.5M sentences. MiniLM embeds thousands of sentences per second on a GPU: minutes, not hours.
- Everything is asynchronous and idempotent: each job writes its output keyed by file hash, so retries and re-runs are safe and duplicate uploads are detected for free (identical hash = identical file).

**Vector index**
- 150k chunk vectors × 384 dims × 4 bytes ≈ 230 MB, which fits in memory. An exact `IndexFlatIP` is still possible at this size; an all-pairs search costs 150k × 150k dot products ≈ 2×10¹⁰ multiply-adds, which takes minutes on one GPU.
- For continuous ingestion and larger competitions I would switch to **HNSW** (FAISS `IndexHNSWFlat` or Qdrant): sub-millisecond queries at >95% recall@10, with the trade-off of more memory (graph links) and slightly approximate results. Because the chunk score is only a *gate* and every hit is re-checked at sentence level, a missed neighbour at rank 11 costs little.
- Above ~10M vectors: IVF-PQ (product quantisation) to cut memory 10-20x, with sentence-level re-ranking on the exact vectors.
- Partition by competition/challenge so each search only touches relevant submissions; keep the reference corpus in its own collection.

**Cost, throughput, latency**
| Stage | Throughput (indicative) | Cost driver |
|---|---|---|
| PDF/DOCX extraction | ~5-10 docs/s per CPU core | CPU hours (cheap) |
| Whisper ASR | 50-100x real time per GPU | GPU hours, dominant cost |
| Embedding | thousands of sentences/s per GPU | small |
| ANN search + alignment | thousands of queries/s | memory for the index |
| AI estimate (distilgpt2) | ~20-50 docs/s per GPU | small; can run only on files above a peer/external risk threshold |

End-to-end, a 10,000-submission challenge can be processed in roughly 1-3 hours with 2 GPUs and a pool of CPU workers, and a single new submission can be checked in seconds against the existing index.

**Other production changes:** template detection based on the official prompt provided by organisers (plus the frequency rule), language detection and multilingual embeddings (e.g. `paraphrase-multilingual-MiniLM-L12-v2`) for Hindi/Hinglish submissions, OCR (Tesseract or PaddleOCR) for scanned PDFs, a calibrated AI detector trained on labelled data from the platform, and a reviewer UI that shows the two passages side by side.

---

## 6. Assumptions

- A "match" means meaning overlap of a sentence that sits inside a matching chunk (chunk cosine ≥ 0.80, sentence cosine ≥ 0.62). Similarity percentages are shares of *words*, not of chunks, so a long document with one copied paragraph gets a proportionally small score.
- A sentence repeated in 3 or more different submissions is treated as shared material. With fewer than 3 files this rule cannot tell template text from a copy, so it never triggers.
- Smaller chunks (~90 words) than the 200-400 tokens in the brief, because sample documents are short and reviewers need precise locations. Chunk size is one setting in `config.py`.
- DOCX files have no stable page numbers, so their location is the paragraph number.
- External search uses a local reference corpus (allowed by the brief) instead of live web scraping, to stay free and reproducible.
- The AI-generation estimate is an indicator. It is not trained on labelled data from the platform and must never be used as the only reason for a penalty.
- Both directions of a copy are flagged (source and copier get the same overlap evidence); deciding who copied from whom (submission time, drafts) is left to the reviewer.
- `--offline` mode exists so the pipeline still runs where model downloads are blocked; it uses TF-IDF + LSA instead of MiniLM (weaker on paraphrase) and drops the perplexity signal. The active backends are printed in every report.

---

## 7. Project structure

```
run_integrity_check.py      CLI entry point
integrity/
  config.py                 every threshold in one place
  models.py                 Document / Sentence / Chunk data classes
  extract.py                PDF, DOCX, MP4 ingestion with graceful failure
  asr.py                    audio decoding, silence check, Whisper wrapper
  text_utils.py             cleaning, header/footer removal, sentences, chunking, Jaccard
  boilerplate.py            shared template detection
  embeddings.py             MiniLM / TF-IDF embedder, FAISS/NumPy index with self-exclusion
  ai_detect.py              perplexity + stylometry AI-text estimate
  pipeline.py               retrieval, sentence alignment, scoring, explanations
  report.py                 JSON, Markdown, summary matrix
scripts/
  build_sample_data.py      builds the 15-file dataset + manifest
  sample_texts.py           text of the synthetic dataset
  evaluate.py               metrics vs ground truth, threshold sweep
reference_corpus/           external-source articles
sample_submissions/         dataset + dataset_manifest.json
reports/                    generated reports for the sample data
evaluation/                 generated metrics
tests/                      unit + end-to-end tests (no model download needed)
EVALUATION.md               metrics, failure analysis, trade-offs
```

---

## 8. Tools used

Python, sentence-transformers, faster-whisper, Hugging Face transformers, FAISS, pypdf, python-docx, scikit-learn and pytest.

Disclosure, as required by the brief: an AI coding assistant (Claude) was used extensively for this project. It wrote much of the code, the synthetic sample texts and the documentation, and helped with debugging. I reviewed and ran the pipeline, and the evaluation numbers come from that run.
