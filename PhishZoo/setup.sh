#!/usr/bin/env bash
# PhishZoo (PhishNet) setup — CPU, cross-platform (Linux / macOS / Windows). No compilation.
set -e
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
echo "[1/2] venv"
"$PY" -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
echo "[2/2] dependencies"
pip install -r requirements.txt
echo
echo "Done. Next:"
echo "  ./download_data.sh            # datasets from Zenodo -> data/"
echo "  . .venv/bin/activate && see README.md for run commands"
