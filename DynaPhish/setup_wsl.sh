#!/usr/bin/env bash
# Build the PhishIntention / DynaPhish-core environment inside WSL2 Ubuntu, no sudo needed.
#
# Why not the upstream setup? Upstream pins torch 1.9 + CUDA 11.1 (no support for
# RTX 40xx GPUs) and detectron2 prebuilt wheels that only exist for Linux + those
# old versions; the authors note they could not reinstall it themselves.
# Here: user-level Miniforge, Python 3.10, torch 2.4.1 (CUDA 12.1), and detectron2
# built from source. Versions are recorded in logs/env_versions.txt.
#
# Usage (from Windows):  wsl -d Ubuntu -- bash "<path>/experiments/dynaphish/setup_wsl.sh"
set -euo pipefail

ENV=phishintention
CONDA="$HOME/miniforge3/bin/conda"
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$HERE/logs"
exec > >(tee "$HERE/logs/setup_wsl.log") 2>&1   # UTF-8 log regardless of how it is launched
# big wheels over a flaky connection: keep resuming instead of failing
export PIP_RESUME_RETRIES=50 PIP_TIMEOUT=60 PIP_RETRIES=10

if [ ! -x "$CONDA" ]; then
  curl -fsSL -o /tmp/Miniforge3.sh https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh
  bash /tmp/Miniforge3.sh -b -p "$HOME/miniforge3"
fi

if ! "$CONDA" env list | grep -qw "$ENV"; then
  "$CONDA" create -y -n "$ENV" python=3.10 pip git "gxx_linux-64=12.*" ninja
fi
PY="$HOME/miniforge3/envs/$ENV/bin/python"
export CC="$HOME/miniforge3/envs/$ENV/bin/x86_64-conda-linux-gnu-gcc"
export CXX="$HOME/miniforge3/envs/$ENV/bin/x86_64-conda-linux-gnu-g++"
export PATH="$HOME/miniforge3/envs/$ENV/bin:$PATH"

"$PY" -m pip install --upgrade pip
"$PY" -m pip install torch==2.4.1 torchvision==0.19.1 --index-url https://download.pytorch.org/whl/cu121
"$PY" -m pip install "numpy<2" "pillow<10" opencv-python-headless pandas scipy scikit-learn tldextract \
    lxml editdistance tqdm fvcore pycocotools

# detectron2 has no wheels for modern torch; build from source. No nvcc in WSL, so
# its custom CUDA ops are skipped. Faster-RCNN only needs torchvision's NMS/ROIAlign,
# which do run on the GPU.
if ! "$PY" -c "import detectron2" 2>/dev/null; then
  "$PY" -m pip install --no-build-isolation "git+https://github.com/facebookresearch/detectron2.git"
fi

"$PY" - <<'EOF' | tee "$HERE/logs/env_versions.txt"
import torch, torchvision, detectron2, numpy, PIL, cv2, sys
print("python", sys.version.split()[0])
print("torch", torch.__version__, "cuda", torch.version.cuda, "gpu available", torch.cuda.is_available(),
      torch.cuda.get_device_name(0) if torch.cuda.is_available() else "")
print("torchvision", torchvision.__version__, "| detectron2", detectron2.__version__)
print("numpy", numpy.__version__, "| pillow", PIL.__version__, "| opencv", cv2.__version__)
EOF
echo "environment '$ENV' ready: $PY"
