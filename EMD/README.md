# EMD (Earth Mover's Distance) reproduction

**Model:** Fu et al., TDSC 2006. Shrinks a screenshot to 100×100 and keeps the 20 most common quantized
RGBA colors, each with its pixel centroid (the "signature"). It then scores the page against every
reference screenshot using an EMD-like color + position distance. Score ≥ **0.94** means phishing, and
the best-matching reference gives the predicted brand.

**Upstream code:** `PhishingEval/code/EMD/eval_emd.py` (unmodified).
**Paper numbers (Table 3, `phishing4190`, merge277 refs):** 1,150 detected (27.45%), 236 identified (20.42% of detected).

## Files

| File | What |
|---|---|
| `emd_fast.py` | Vectorized + multiprocess re-implementation. Same output CSV format as upstream. |
| `verify_equivalence.py` | Scores (test, ref) pairs with the *original* functions and with `emd_fast`, then asserts they match exactly. |
| `evaluate.py` | Metrics, same logic and brand mappings as `code/analyze/analyze_emd.ipynb`. Accepts several CSVs to compare. |
| `results/` | Output CSVs (`<dataset>_<targetlist>.csv`). |
| `logs/` | Run logs. |
| `cache/` | Cached reference signatures (`<targetlist>_signatures.npz`). Safe to delete. |

## Why a re-implementation?

The original scores one (test, reference) pair at a time in nested Python loops: about 23.5 s per test
screenshot against the ~9.5k references, so about **27 h** for `phishing4190`. `emd_fast.py` computes the
same numbers with numpy across all references at once, in parallel. It deliberately keeps the
original's quirks (tie-breaking, zero-padding, greedy column deletion, silently skipped references), so
the results stay faithful to what the paper measured.

## How to run (from this folder)

```bash
PY=../../.venv-emd/Scripts/python
D=../../PhishingEval/data

# 1. equivalence check vs. original code
$PY verify_equivalence.py --tests $D/phishing4190 --refs $D/targetlist/merge277 --n_tests 10 --n_refs 500

# 2. 3-sample smoke test, then the full Table 3 set
$PY emd_fast.py --input_csv $D/data_test/data_test.csv --input_folder $D/data_test \
    --targetlist $D/targetlist/merge277 --output_csv results/data_test_merge277.csv
$PY emd_fast.py --input_csv $D/phishing4190/phishing4190_2.csv --input_folder $D/phishing4190 \
    --targetlist $D/targetlist/merge277 --output_csv results/phishing4190_merge277.csv

# 3. metrics (ours vs. the authors' shipped result.csv)
$PY evaluate.py results/phishing4190_merge277.csv ../../PhishingEval/code/EMD/result.csv
```

## Findings so far

1. **The authors' shipped `code/EMD/result.csv` doesn't match the paper.** At the 0.94 threshold it
   gives 1,012 detected (**24.15%**) and 224 identified (22.13%), versus 27.45% / 20.42% in Table 3.
2. **Implementation bug: low-color screenshots are never classified.** When a signature has fewer than
   20 colors, the distance matrix is zero-padded. The first all-zero row ties with every remaining
   column, and the greedy matcher deletes all tied columns at once. The next row then calls `np.min` on
   an empty array, which raises, and the `try/except` silently drops that reference. A screenshot with
   **≤ 18 quantized colors** therefore fails against *every* reference and gets no prediction (score 0).
   Low-color references are likewise unmatchable. One of the 3 `data_test` phishing pages (16 colors)
   hits this.
   **Confirmed on `phishing4190`** (`analyze_low_color.py`, log in `logs/analyze_low_color.log`):
   exactly 509 screenshots have ≤ 18 colors, and they are *exactly* the 509 zero-score rows
   (12.15%) in the authors' `result.csv`. The cross-tab is perfectly diagonal. So 12% of the phishing
   set was impossible for EMD to detect, regardless of threshold, which caps detection at 87.85%.
   Minimalist, flat-colored phishing pages evade EMD for free.
3. **Scores pile up just under the threshold.** 63% of samples score in [0.90, 0.94). That makes the
   fixed threshold brittle (the paper's Takeaway 7), and it is a natural target for our defense.

## Results

### Equivalence (`logs/verify_equivalence.log`)
20 phishing screenshots × 1,000 merge277 references gave 20,000 pairs, with **0 mismatches and max |diff| = 0**
(3,205 pairs skipped by both implementations). Scoring was 34.1 s with the original vs 0.61 s with the fast version.

### `phishing4190` vs. merge277 (`results/phishing4190_merge277.csv`, `logs/evaluate_phishing4190.log`)
Run time **232 s** (14 workers) vs. ~27 h for the original.

| | Ours | Authors' `result.csv` | Paper Table 3 |
|---|---|---|---|
| Detected (score ≥ 0.94) | 1,012 (**24.15%**) | 1,012 (24.15%) | 1,150 (27.45%) |
| Brand identified (Itp/Ntp) | 224 (**22.13%**) | 224 (22.13%) | 236 (20.42%) |
| No prediction (low-color bug) | 509 (12.15%) | 509 (12.15%) | – |

- **We reproduce the authors' released results exactly.** All 4,190 rows match the shipped `result.csv`,
  with the same score and top-1 brand on every row.
- **The paper's Table 3 number doesn't follow from the released code/data/results.** No single threshold
  gives both 1,150 detected and 236 identified (scan below). It probably comes from a different run
  (e.g. `merge277_new`, or an older code version), but that is unconfirmed.
- **The threshold is extremely sensitive:**

  | Threshold | 0.940 | 0.939 | 0.9385 | 0.938 | 0.937 | 0.935 |
  |---|---|---|---|---|---|---|
  | Detected | 24.15% | 29.59% | 30.86% | 32.10% | 35.37% | 40.98% |
  | Itp/Ntp | 22.13% | 29.03% | 28.46% | 27.66% | 27.26% | 24.34% |

  A 0.001 change moves detection by 5.4 points. An attacker only needs to push a page's score a hair
  under 0.94.

### Next steps
- False-positive rate on benign pages (`archive100`, paper: 26.36%)
- Robustness on `visible_dataset2` / `perturbated_dataset` (paper Table 8: ~48.8% / 48.2% detection)
- Optional: rerun with `merge277_new` to see whether it explains the Table 3 gap
