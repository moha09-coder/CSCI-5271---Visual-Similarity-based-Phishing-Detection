# Phishpedia baseline, logo-edit and combined-detector experiment

Evaluates **Phishpedia** (Lin et al., USENIX Security 2021) on real phishing and legitimate pages, then tests how much its detection drops when the logo on a phishing page is removed, recolored or resized. It also checks whether simple URL/HTML red flags are present on the pages Phishpedia misses. It then combines Phishpedia with those red flags to test whether a combined detector holds up better against logo manipulation.

Requires Phishpedia: https://github.com/lindsey98/Phishpedia (not included in this repo).

## What's in this repo

| Path | Contents |
|---|---|
| `scripts/run_phishpedia.py` | Runs Phishpedia over a folder of pages and appends one row per page to a CSV |
| `scripts/edit_logos.py` | Makes logo-edited copies of phishing screenshots (URL and HTML unchanged) |
| `scripts/capture_benign.py` | Saves screenshots, URLs and HTML of legitimate sites |
| `scripts/analyze.py` | Builds the tables, figures and red-flag analysis |
| `scripts/combine.py` | Combines Phishpedia's verdicts with the red flags and compares six rules |
| `scripts/plot_combined.py` | Plots Phishpedia alone vs Phishpedia OR 1+ red flag (`fig_or_rule.png`) |
| `data/benign_urls.txt` | The 40 legitimate URLs we tried to capture |
| `data/phish_sample_ids.txt` | The 100 phishing page folders used, from Phishpedia's benchmark dataset |
| `results/results.csv` | All results: 100 phishing + 36 benign (clean), plus the 3 logo edits |
| `results/results_baseline_backup.csv` | Clean results only, saved before the logo edits (still includes the excluded Reddit row) |
| `analysis_baseline/` | Baseline tables, per-brand table, failure list, red flags |
| `analysis_edits/` | Before/after logo-edit tables and both figures |
| `analysis_combined/` | Combined-detector tables, per-page verdicts and figure |
| `Phishpedia_results_notes.md` | Checked methods and results notes for the paper |

The phishing pages themselves are **not** included: they contain live phishing HTML. They come from Phishpedia's public dataset (linked in its README).

## Setup we used (macOS, Apple Silicon, CPU only)

```bash
git clone https://github.com/lindsey98/Phishpedia.git
cd Phishpedia
pixi install
export KMP_DUPLICATE_LIB_OK=TRUE
chmod +x setup.sh
./setup.sh
```

- `export KMP_DUPLICATE_LIB_OK=TRUE` is required on Mac, or detectron2 fails to build with an OpenMP error. Run it in every new terminal, or add it to `~/.zshrc`.
- The `WARN ... ambiguous version specifier` messages from Pixi are harmless.
- Don't test with `datasets/test_sites`: the example page in the repo is empty.
- Copy the six files from `scripts/` and `data/benign_urls.txt` into the `Phishpedia` folder before running them.

## How we ran it

**Settings:** logo-match threshold **0.83** (from Ji et al.; the repo's default is 0.87). Use the same value for every run.

**1. Phishing pages:** 100 pages from Phishpedia's benchmark, 10 each from Amazon, Apple, Facebook, LinkedIn, Office365, Netflix, PayPal, Steam, U.S. Bank and Wells Fargo, copied into `my_tests/`.

```bash
pixi run python run_phishpedia.py --pages my_tests --label phish --threshold 0.83 --out results.csv --save_vis 20
```

**2. Benign pages:** 40 URLs attempted, 37 captured; Reddit excluded because it returned a bot-check page, leaving **n = 36**.

```bash
pixi run pip install playwright
pixi run python -m playwright install chromium
pixi run python capture_benign.py --urls benign_urls.txt --count 40 --out data/benign
pixi run python run_phishpedia.py --pages data/benign --label benign --threshold 0.83 --out results.csv
```

**3. Baseline analysis:**

```bash
pixi run pip install tabulate
pixi run python analyze.py --results results.csv --domain_map models/domain_map.pkl --out analysis_baseline
```

**4. Logo edits** on the 99 phishing pages where a logo was found:

```bash
pixi run python edit_logos.py --results results.csv --out edited --edits remove recolor resize
pixi run python run_phishpedia.py --pages edited/remove  --label phish --edit remove  --threshold 0.83 --out results.csv
pixi run python run_phishpedia.py --pages edited/recolor --label phish --edit recolor --threshold 0.83 --out results.csv
pixi run python run_phishpedia.py --pages edited/resize  --label phish --edit resize  --threshold 0.83 --out results.csv
pixi run python analyze.py --results results.csv --domain_map models/domain_map.pkl --out analysis_edits
```

**5. Combined detector:** Phishpedia combined with the URL/HTML red flags. Needs `analyze.py` in the same folder.

```bash
pixi run python combine.py --results results.csv --domain_map models/domain_map.pkl --out analysis_combined
```

**6. Combined figure:**

pixi run python plot_combined.py

## Main results

| | Result |
|---|---|
| Detection, unedited phishing | 79/100 (79%) |
| False positives, legitimate pages | 6/36 (16.7%) |
| Precision / recall / F1 | 0.929 / 0.790 / 0.854 |
| Logo removed | 78.3% → 3.3% (n = 92) |
| Logo recolored | 79.8% → 14.1% (n = 99) |
| Logo resized to 60% | 79.8% → 79.8% (n = 99) |
| Missed pages with a URL/HTML red flag | 17/21 clean misses (81%) vs 2/36 legitimate pages (5.6%) |
| Phishpedia OR 1+ red flag, unedited | 96/100 caught, 6/36 false positives, F1 0.950 (Phishpedia alone: 0.854) |
| Phishpedia OR 1+ red flag, logo removed | 72.8% (Phishpedia alone: 3.3%) |
| Phishpedia OR 1+ red flag, logo recolored | 74.7% (Phishpedia alone: 14.1%) |
| Phishpedia OR 1+ red flag, logo resized | 94.9% (Phishpedia alone: 79.8%) |

## Known issues

- **7 removed-logo pages crashed Phishpedia** (`KeyError('Simplii Financial')`): Simplii Financial appeared among Phishpedia's top-3 candidate brands; it has reference logos but no entry in `domain_map.pkl`. These pages are excluded, so removal has n = 92.
- **The 6 false positives** (Microsoft login, U.S. Bank login, Steam login, Bing, Yahoo, YouTube) are caused by legitimate domains missing from Phishpedia's brand-to-domain list.
- **The red flags are simple rules**, not a trained detector. After tightening, `lookalike_domain` fired on no legitimate pages and on only a few phishing pages.
- **The combined results are tested on the same small dataset** the rules describe: evidence that combining helps, not a measured rate for a deployed system.
- **Some phishing URLs in `results.csv` and `analysis_combined/combined_per_page.csv` contain the email addresses of people who were targeted.** Keep this repo private.
