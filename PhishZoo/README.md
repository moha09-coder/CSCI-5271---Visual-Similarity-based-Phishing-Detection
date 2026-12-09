# PhishZoo — PhishNet

Reproduction and robustness evaluation of **PhishZoo** (Afroz & Greenstadt, 2011) as used in the
**PhishingEval** study (Ji & Kim, USENIX Security 2025), plus adversarial attacks we added. Part of
the PhishNet group project (CSCI 5271).

**Turnkey**: pinned, cross-platform dependencies, automatic data download, no code edits needed.
PhishZoo is pure OpenCV + scikit-learn (no deep model), so it installs and runs anywhere.

---

## 1. Install
```bash
./setup.sh                 # Python venv + pinned requirements (SIFT ships free in opencv>=4.4)
. .venv/bin/activate
```
Cross-platform (Linux / macOS / Windows), CPU only, no compilation.

## 2. Get the data
```bash
./download_data.sh         # expand277 + phishing4190 from Zenodo -> data/
```
If you already downloaded it for the PhishIntention package, skip this and just
`export PE_DATA=../phishintention/data`.

## 3. Run
```bash
# Detection + brand identification on the 4,190 APWG phishing pages
# (the FIRST run builds a TF-IDF keyword index for the 277 brands — a few minutes, one time)
python src/phishzoo.py \
  --csv data/phishing4190/phishing4190_2.csv \
  --root data/phishing4190 \
  --out results/phishing4190.csv

# Attacks on pages it caught (paper-style logo edits + whole-page transforms)
python src/attacks.py \
  --targetlist data/targetlist/expand277 \
  --domain_map src/domain_map.pkl \
  --samples ../phishintention/datasets/attack_samples/phishzoo_samples.csv \
  --root data/phishing4190 --out results/attacks.csv

# Attacks the paper never ran
python src/attacks_novel.py \
  --targetlist data/targetlist/expand277 \
  --domain_map src/domain_map.pkl \
  --samples ../phishintention/datasets/attack_samples/phishzoo_samples.csv \
  --root data/phishing4190 --out results/attacks_novel.csv
```
`src/phishzoo.py` also takes `--limit N` (first N rows) and `--shard k/n` (parallel runs).

## 4. Output columns
`scr_path, true_brand, domain, phish (0/1), pred (brand), sim, n_gate, vis_pred, vis_sim, vis_phish,
dom_match, n_kp`

- `phish` / `pred` / `sim` — the gated decision (brand keyword present **and** logo match > 40).
- `n_gate` — how many brands the TF-IDF keyword gate let through.
- `vis_*` — the best visual match ignoring the gate; `dom_match` — whether the predicted brand's
  domain appears in the URL.

## 5. Folder map
```
src/            eval_phishzoo.py + utils.py (original) + our runner/attacks (phishzoo.py, attacks*.py, perturb*.py)
                domain_map.pkl (brand -> domains, from PhishingEval)
results/        our result CSVs (baseline, attacks, novel attacks)
requirements.txt / setup.sh / download_data.sh
CHANGES.md      the one change we made to the original code
PAPER_NOTES.md  how our numbers map to the paper's tables
```

The synthesized datasets (benign_ref, attack samples, neutral-URL variants, adversarial generator)
are shared and live in the **PhishIntention** package under `datasets/` — see
`../phishintention/datasets/README.md`. See [`CHANGES.md`](CHANGES.md) and [`PAPER_NOTES.md`](PAPER_NOTES.md).
