#!/usr/bin/env bash
set -euo pipefail

python3 - <<'PY'
import sys
if sys.version_info < (3, 10):
    raise SystemExit("Python 3.10+ is required for this project. Current version: %s" % sys.version.split()[0])
PY

echo "[setup] Installing Python dependencies..."
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt

echo "[setup] Downloading spaCy large English model..."
python3 -m spacy download en_core_web_lg

echo "[setup] Complete."
