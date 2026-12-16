#!/usr/bin/env bash
# Resume the whole robustness pipeline after a pause. Safe to run repeatedly:
#  - generation skips variants already complete
#  - authors manifests/hardlinks are idempotent
#  - PhishIntention resumes from its existing output CSV
#  - EMD re-runs from scratch (cheap, ~3 min uncontended)
# Run from experiments/robustness:  bash resume.sh
set -e
PY=../../.venv-emd/Scripts/python
ROB="$(cd "$(dirname "$0")" && pwd)"
cd "$ROB"

echo "[1/5] generate remaining manipulations (skips completed)"
"$PY" -u generate_manip.py --max_width 1920

echo "[2/5] stage authors' datasets (idempotent)"
"$PY" build_authors_manifest.py >/dev/null

echo "[3/5] combine manifests"
"$PY" combine_manifests.py

echo "[4/5] EMD over everything"
"$PY" ../emd/emd_fast.py --input_csv manifests/all_squat.csv --input_folder gen \
  --targetlist ../../PhishingEval/data/targetlist/merge277 --output_csv results/emd_all.csv

echo "[5/5] PhishIntention over everything (WSL GPU, resumes)"
wsl -d Ubuntu -- bash -c "cd '$PWD' && PYTHONWARNINGS='ignore::FutureWarning,ignore::UserWarning' \
  ~/miniforge3/envs/phishintention/bin/python -u ../dynaphish/run_components.py \
  --input_csv manifests/all_squat.csv --input_folder gen --output_csv results/pi_all.csv --expand N"

echo "done. analyze with:"
echo "  $PY analyze_robustness.py --csv results/robustness_summary.csv"
