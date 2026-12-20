#!/usr/bin/env python
"""Run the integrity engine over a folder of submissions.

    python run_integrity_check.py --input_dir ./sample_submissions --output_dir ./reports
"""
from __future__ import annotations

import argparse
import logging
import sys

from integrity.config import Config
from integrity.pipeline import IntegrityEngine
from integrity.report import write_reports


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Multimodal submission integrity checker")
    p.add_argument("--input_dir", default="./sample_submissions",
                   help="folder containing .pdf, .docx and .mp4 submissions")
    p.add_argument("--output_dir", default="./reports", help="where reports are written")
    p.add_argument("--reference_dir", default="./reference_corpus",
                   help="local external-source corpus (.md/.txt); '' to disable")
    p.add_argument("--asr_model", default=None, help="Whisper size: tiny|base|small (default base)")
    p.add_argument("--threshold", type=float, default=None,
                   help="chunk cosine threshold for a match (default 0.80)")
    p.add_argument("--offline", action="store_true",
                   help="no model downloads: TF-IDF embeddings, stylometric AI estimate")
    p.add_argument("--no_asr", action="store_true", help="skip video transcription")
    p.add_argument("-v", "--verbose", action="store_true")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(levelname)-7s %(message)s")
    for noisy in ("httpx", "urllib3", "huggingface_hub", "sentence_transformers",
                  "faster_whisper", "transformers", "filelock"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    cfg = Config()
    if args.asr_model:
        cfg.asr_model = args.asr_model
    if args.threshold is not None:
        cfg.match_threshold = args.threshold

    engine = IntegrityEngine(cfg, offline=args.offline, enable_asr=not args.no_asr)
    run = engine.run(args.input_dir, args.reference_dir or None)
    written = write_reports(run, args.output_dir)

    print()
    print(f"{'file':42} {'risk':14} {'peer%':>6} {'ext%':>6} {'ai%':>6}")
    for r in run.results:
        ai = f"{r.ai.probability:.0f}" if r.ai and r.ai.probability is not None else "n/a"
        print(f"{r.doc.doc_id:42} {r.risk:14} {r.peer_similarity:6.1f} "
              f"{r.external_similarity:6.1f} {ai:>6}")
    print(f"\n{len(written)} report files written to {args.output_dir} "
          f"({run.elapsed_s:.1f}s). Start with {args.output_dir}/SUMMARY.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
