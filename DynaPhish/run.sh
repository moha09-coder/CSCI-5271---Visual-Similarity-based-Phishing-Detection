#!/usr/bin/env bash
# Run run_components.py in the WSL env and log it to logs/<name>.log.
#   wsl -d Ubuntu -- bash ".../experiments/dynaphish/run.sh" <name> <run_components.py args...>
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
name="$1"; shift
mkdir -p logs results
export PYTHONWARNINGS="ignore::FutureWarning,ignore::UserWarning"   # torch.load / deprecation noise
"$HOME/miniforge3/envs/phishintention/bin/python" -u run_components.py "$@" 2>&1 \
  | grep --line-buffered -v -E '^\s*[0-9]+%\|' > "logs/$name.log"   # drop tqdm progress bars
