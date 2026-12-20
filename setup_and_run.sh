#!/usr/bin/env bash
# One-command setup and full run (Linux / macOS).
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
python scripts/build_sample_data.py
python run_integrity_check.py --input_dir ./sample_submissions --output_dir ./reports
python scripts/evaluate.py --sweep
python -m pytest -q tests
