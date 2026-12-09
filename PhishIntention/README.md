# PhishIntention — PhishNet

Reproduction and robustness evaluation of **PhishIntention** (Liu et al., USENIX Security 2022)
as used in the **PhishingEval** study (Ji & Kim, USENIX Security 2025), plus adversarial attacks
we added. Part of the PhishNet group project (CSCI 5271).

Everything here is **turnkey**: pinned dependencies, automatic weight/data download, and no path
or code edits needed. The original model code in [`model/`](model/) is the authors' release,
unmodified; all of our glue lives in [`src/`](src/).

---

## 1. Install

The model needs **detectron2**, which only has prebuilt wheels for **Linux + torch 1.9 CPU**.
Pick one:

### Option A — Docker (any OS, recommended)
```bash
docker build -t phishintention .
```
Then prefix the run commands below with the mount wrapper shown in the [`Dockerfile`](Dockerfile) header.

### Option B — native, Linux x86-64
```bash
./setup.sh                 # Python 3.8 venv + torch 1.9 CPU + prebuilt detectron2 + requirements
. .venv/bin/activate
```
If you use conda: `conda create -y -n phishintention python=3.8 && conda activate phishintention && PYTHON=python ./setup.sh`

> macOS / Windows without Docker: detectron2 has no prebuilt wheel there and must be compiled
> against a matching torch — use **Docker** instead.

## 2. Get the weights and data (not shipped — too big for git)
```bash
./download_weights.sh      # ~1.7 GB from Zenodo -> model/models/
./download_data.sh         # expand277 + phishing4190 from Zenodo -> data/
```

## 3. Run

All scripts take `--csv` (dataset), `--root` (image dir), `--out` (output CSV). Paths can be
relative to wherever you run from. The **first run builds a logo-feature cache for the 277
brands (~10–15 min on CPU, one time)**; later runs reuse `.cache/`.

```bash
# Baseline detection on the 4,190 APWG phishing pages
python src/phishintention.py \
  --csv data/phishing4190/phishing4190_2.csv \
  --root data/phishing4190 \
  --out results/phishing4190.csv

# Paper-style + whole-page attacks on pages it detects (needs datasets/attack_samples)
python src/attacks.py \
  --samples datasets/attack_samples/phishintention_samples.csv \
  --root data/phishing4190 --out results/attacks.csv

# Attacks the paper never ran (overlays, 3-way combos, logo-on-disk, tiling…)
python src/attacks_novel.py \
  --samples datasets/attack_samples/phishintention_samples.csv \
  --root data/phishing4190 --out results/attacks_novel.csv

# Speed it up with more CPU threads / split across processes:
PI_THREADS=4 python src/phishintention.py ... --shard 0/2   # run 1/2 of the rows
```

## 4. Output columns
`scr_path, true_brand, domain, phish (0/1), pred (brand), conf, stage, n_box, logo_box, crp_html, crp`

`stage` is where a page left the pipeline: `no_element`, `not_crp`, `no_logo`,
`no_brand_match_or_same_domain`, or `phish`.

## 5. Folder map
```
model/        PhishingEval's reproduce_phishintention, UNMODIFIED (weights go in model/models/)
src/          our runner + attack code (phishintention.py, attacks*.py, perturb*.py, …)
datasets/     datasets WE synthesized (benign_ref, attack samples, neutral-URL variants, adversarial)
results/      our result CSVs (baseline, attacks, novel attacks, benign, neutral-URL reruns)
requirements.txt / setup.sh / Dockerfile / download_*.sh
CHANGES.md    every change from the original PhishingEval code
PAPER_NOTES.md how our numbers map to the paper's tables
```

See [`CHANGES.md`](CHANGES.md) for exactly what we changed (nothing in `model/`; two version-safe
shims in `src/phishintention.py`), and [`datasets/README.md`](datasets/README.md) for the data we made.
