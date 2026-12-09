# PhishIntention (PhishNet) — reproducible CPU image. Runs on any OS with Docker (incl.
# macOS / Windows, where native detectron2 has no prebuilt wheels).
#
# Build:  docker build -t phishintention .
# Run:    docker run --rm -it \
#           -v "$PWD/model/models:/app/model/models" \   # weights (run download_weights.sh on host first)
#           -v "$PWD/data:/app/data" \                    # datasets (run download_data.sh on host first)
#           -v "$PWD/results:/app/results" \
#           phishintention \
#           python src/phishintention.py --csv datasets/attack_samples/phishintention_samples.csv \
#                                        --root data/phishing4190 --out results/out.csv
FROM python:3.8-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
      libgl1 libglib2.0-0 wget unzip ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
RUN pip install --no-cache-dir --upgrade pip

# torch 1.9 CPU + prebuilt detectron2 wheel (no compilation)
RUN pip install --no-cache-dir torch==1.9.0+cpu torchvision==0.10.0+cpu \
      -f https://download.pytorch.org/whl/torch_stable.html
RUN pip install --no-cache-dir detectron2 \
      -f https://dl.fbaipublicfiles.com/detectron2/wheels/cpu/torch1.9/index.html

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# Weights (model/models) and datasets (data) are large; mount them at run time, don't bake in.
CMD ["bash"]
