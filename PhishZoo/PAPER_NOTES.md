# PhishZoo — how our numbers map to the paper

Paper: Ji & Kim, USENIX Security 2025 (arXiv:2405.19598). It evaluates **7 detectors**; ours is
**PhishZoo** (TF-IDF on URL/HTML to gate candidate brands + SIFT logo matching; no deep model, no
domain check).

## Baseline (4,190 APWG pages)
| Metric | Paper (Table 3, base ref list) | This repo (expand277) |
|---|---|---|
| Detected as phishing | 3,190 (76.13%) | 3,678 (87.8%) |
| Correct brand among detected | 306 (9.59%) | ~27% |
| False positives (benign) | 93.92% (Table 4) | 82.4% of 289 benign_ref, 100% of benign_28 |

Our detection/identification read higher than the paper's **base** row because we use the larger
**expand277** reference list; the paper's own extended-list run (Table 2, R_ext) shows the same lift
(86% detection, ~29% identification). The headline conclusion is identical: PhishZoo flags almost
everything (including legitimate pages) and rarely names the right brand.

## Why PhishZoo over-flags (confirmed)
- The TF-IDF gate is leaky: stop words like "and"/"the" are brand keywords for dozens of brands.
- Tiny reference logos (0–10 SIFT keypoints) score ~100% on unrelated pages.
- No domain check, so a brand's own page is flagged whenever a logo matches.

## Attacks beyond the paper (our finding — `results/novel_pz.csv`)
On the 24 pages PhishZoo caught with the right brand, the brand survives on:
- **3 combined edits** (paper capped at 2): erase+text+noise → **17%**
- **Logo on a colored disk / occlusion bars**: 26%
- **Logo tiled 2×2**: 30%
- A dimming modal popup costs it 50 points of brand accuracy
- Removing the brand words from the HTML drops detection from 100% to 17% (the gate opens nothing)

Full write-ups are in the project reports (comparison + per-model).
