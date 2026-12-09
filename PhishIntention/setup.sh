#!/usr/bin/env bash
# PhishIntention (PhishNet) native setup — Linux x86-64, CPU, no compilation.
# Mirrors the authors' env_phishintention recipe: Python 3.8 + torch 1.9 CPU + a PREBUILT
# detectron2 wheel. On macOS / Windows there are no prebuilt detectron2 wheels — use Docker
# (see README) or WSL2/Linux.
set -e
cd "$(dirname "$0")"

PY="${PYTHON:-python3.8}"
if ! command -v "$PY" >/dev/null 2>&1; then
  echo "Python 3.8 not found. Install it, or set PYTHON=path/to/python3.8, or use conda:"
  echo "  conda create -y -n phishintention python=3.8 && conda activate phishintention && PYTHON=python ./setup.sh"
  exit 1
fi

echo "[1/4] venv"
"$PY" -m venv .venv
. .venv/bin/activate
pip install --upgrade pip

echo "[2/4] torch 1.9 CPU + torchvision"
pip install torch==1.9.0+cpu torchvision==0.10.0+cpu \
  -f https://download.pytorch.org/whl/torch_stable.html

echo "[3/4] detectron2 (prebuilt wheel, no compile)"
pip install detectron2 \
  -f https://dl.fbaipublicfiles.com/detectron2/wheels/cpu/torch1.9/index.html

echo "[4/4] the rest"
pip install -r requirements.txt

echo
echo "Done. Next:"
echo "  ./download_weights.sh         # ~1.7 GB from Zenodo -> model/models/"
echo "  ./download_data.sh            # datasets from Zenodo -> data/"
echo "  . .venv/bin/activate && see README.md for run commands"
