# Changes from the original PhishingEval code

## One change to the original code
`src/eval_phishzoo.py` — a single line, marked inline with `# [PhishNet change]`:
```python
# scikit-learn >= 1.2 removed TfidfVectorizer.get_feature_names()
index=vectorizer.get_feature_names_out(),   # was: vectorizer.get_feature_names()
```
Everything else in `eval_phishzoo.py` and all of `utils.py` and `domain_map.pkl` are the authors'
originals.

## Our additions (`src/`)
| File | What it is |
|---|---|
| `phishzoo.py` | Faster runner with the **same decision logic** as `eval_phishzoo.py` (TF-IDF keyword gate ∩ page text/URL → SIFT match, Lowe ratio 0.9, score = good matches ÷ logo keypoints × 100, phish if best gated brand > 40). One FLANN index per page instead of per logo; verified to match the original decision on 30/30 test pages. Reference logos wider than 1024 px are downscaled (one brand's logo is 6916×6823 and OOMs otherwise) — marked in the code. |
| `attacks.py` | Runs PhishZoo on perturbed copies of pages it caught. |
| `attacks_novel.py` | Attacks the paper never evaluated. |
| `perturb.py`, `perturb2.py` | The transform libraries. |
| `brandmatch.py` | Brand-name matching with a few aliases. |

## Paths
`phishzoo.py` resolves `domain_map.pkl` next to itself and the dataset via `--targetlist/--root` (or
`$PE_DATA`), so it runs from any directory with no hardcoded paths.

## New component (PhishNet addition)
See REPORT.md for the domain-check component and full before/after results. Result CSVs are in results/.
