# PhishIntention — how our numbers map to the paper

Paper: Ji & Kim, *Evaluating the Effectiveness and Robustness of Visual Similarity-based Phishing
Detection Models*, USENIX Security 2025 (arXiv:2405.19598). It evaluates **7 detectors**; ours is
**PhishIntention** (a logo-based model: AWL detector + CRP login check + OCR-Siamese matcher + domain check).

## Baseline (Table 3, D_sample = 4,190 APWG pages)
| Metric | Paper | This repo |
|---|---|---|
| Detected as phishing | 2,056 (49.07%) | 2,056 (49.1%) — exact match |
| Correct brand among detected | 2,027 (98.56%) | ~96% (slightly stricter brand aliasing) |
| False positives (benign) | 0 | 0 of 289 benign_ref + 0 of benign_28 |

Where pages leave the pipeline (our `results/pi_p4190_all.csv`): the **login-page (CRP) check**
drops the most — ~1,031 of 4,190 — followed by no-element and no-logo-match.

## Robustness (paper Table 8/9)
The paper manipulated the **cropped logo** (color, small rotation, flip, scale, blur, elimination,
reposition, omission, font, case, integration, replacement) + logo perturbations (SRNet, ViT, Swin,
FGSM, PGD, CW), with **≤ 2 combined**, and typosquatted the real domain. Our `attacks.py` reproduces
logo + whole-page versions; `attacks_novel.py` adds what the paper never ran.

## Attacks beyond the paper (our finding — `results/novel_pi.csv`)
On the 26 pages PhishIntention caught, detection still works on:
- **Logo on a colored disk** (their LogoBackground/Shape rows, never evaluated): **19%**
- **Occlusion bars / logo tiled 2×2**: 27–31% (only the first logo box is matched)
- **3 combined edits** (paper capped at 2): down to **15%**
- **Brand name on another TLD** (`paypal.top`, vs their typosquatting of the real domain): **0 of 26** — the domain check compares the registrable name only
- Rotating the whole page 45°: **0%**
- Shrugs off: cookie banner (100%), whole-page shift (96%), 45%-opacity logo (92%)

Full write-ups are in the project reports (comparison + per-model).
