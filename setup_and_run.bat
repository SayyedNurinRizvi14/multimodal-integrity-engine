@echo off
REM One-click setup and full run on Windows: creates .venv, installs dependencies,
REM builds the sample dataset, runs the engine, evaluates it and runs the tests.
cd /d "%~dp0"
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python scripts\build_sample_data.py
python run_integrity_check.py --input_dir ./sample_submissions --output_dir ./reports
python scripts\evaluate.py --sweep
python -m pytest -q tests
