#!/usr/bin/env bash
# Isolated WSL env for LogoMorph-style image-logo variants via Stable Diffusion img2img.
# Separate from the phishintention env so it cannot break it.
set -euo pipefail
CONDA="$HOME/miniforge3/bin/conda"
ENV=sddiff
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$HERE/logs"
exec > >(tee "$HERE/logs/setup_diffusion.log") 2>&1

if ! "$CONDA" env list | grep -qw "$ENV"; then
  "$CONDA" create -y -n "$ENV" python=3.10 pip
fi
PY="$HOME/miniforge3/envs/$ENV/bin/python"
"$PY" -m pip install --upgrade pip
"$PY" -m pip install torch==2.4.1 torchvision==0.19.1 --index-url https://download.pytorch.org/whl/cu121
"$PY" -m pip install "diffusers==0.31.0" "transformers==4.46.3" accelerate safetensors pillow "numpy<2"

# Pre-download a compact img2img model (SD-Turbo, ~2.5GB) so generation runs offline/fast.
"$PY" - <<'EOF'
import torch
from diffusers import AutoPipelineForImage2Image
p = AutoPipelineForImage2Image.from_pretrained("stabilityai/sd-turbo", torch_dtype=torch.float16)
print("sd-turbo ready, device cuda available:", torch.cuda.is_available())
EOF
echo "diffusion env '$ENV' ready: $PY"
