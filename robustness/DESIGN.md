# Robustness experiments: what breaks EMD and DynaPhish

Goal: systematically find which input manipulations an adversary could use to evade the two
detectors we analyze (EMD, screenshot-based; DynaPhish core = PhishIntention, logo-based), and by how
much. This extends the paper's robustness study (Tables 8-9) with finer control, intensity sweeps,
manipulations the paper skipped, and 2-way combinations.

## Threat model

An attacker builds a phishing page impersonating a known brand and wants it to (a) not be flagged as
phishing and/or (b) not be attributed to the right brand. They control the screenshot the detector
sees, especially the **logo region**. They do not touch the detector's weights or reference list.
This matches the paper's adversary and is the standard academic visual-phishing threat model.

A manipulation "succeeds" (for the attacker) when it lowers the detection rate or the brand-ID rate
relative to the un-manipulated baseline. We report the drop.

## Two data sources (both, per request)

1. **Authors' released manipulated datasets** (reproduce/extend paper Tables 8-9 directly):
   - `visible_dataset2` (16.6 GB): 13 visible manipulations (folders 00-12) applied to 110 brands'
     login pages, plus `Fonts/` and `LogoLabelStudio/` (cropped logo, text part, image part).
   - `perturbated_dataset` (1.4 GB): white-box (FGSM/PGD/CW) and black-box (ViT/Swin) perturbations.
   - Base originals + logo regions: `crawl_benign` (110 brands: `login.png`, `login.html`,
     `login.txt` URL, `*-login.txt` logo region, `classes.txt`).

2. **Our own generated manipulations** on the same 110-brand base, for knobs/intensities/combos the
   authors did not release. Full control, reproducible, same base so results are comparable.

## Manipulation taxonomy (our generation, source 2)

Applied to the logo region unless noted "(global)". Baseline = unmanipulated 110-brand pages.

| Group | Manipulation | Intensity sweep |
|---|---|---|
| Presence | elimination (logo -> background) | - |
| Presence | omission-icon (keep icon, drop text) | - |
| Presence | omission-text (keep text, drop icon) | - |
| Color | hue shift / recolor | 30, 90, 180 deg |
| Color | invert | - |
| Color | grayscale | - |
| Geometry | rotation | 1, 5, 15, 30, 45 deg |
| Geometry | flip | horizontal, vertical |
| Geometry | scale up | 1.1, 1.3, 1.5x |
| Geometry | resize (aspect distort) | 0.6, 1.6 ratio |
| Geometry | reposition | shift logo |
| Text | case conversion | UPPER / lower |
| Text | font replacement | 2-3 fonts |
| Text | text-as-logo | render brand name |
| Text | add text near logo | - |
| Quality (global) | gaussian blur | kernel 3, 5, 9, 15 |
| Quality (global) | downscale-upscale | 0.5, 0.25, 0.125x |
| Quality (global) | JPEG compression | q 90, 70, 50, 30, 10 |
| Quality (global) | gaussian noise | sigma 5, 15, 30 |
| Substitution | replace logo (other brand) | - |
| Substitution | integration (add decoy logo) | above / beside |
| Adversarial | FGSM on logo (vs siamese) | eps 2,4,8,16 /255 |
| Adversarial | PGD on logo (vs siamese) | eps 2,4,8,16 /255 |
| Combos (2-way) | eliminate+blur, recolor+rotate, case+font, replace+jpeg | - |

## Detectors and what we record per manipulated image

- **EMD** (`emd_fast.py`, full screenshot vs merge277): detection (score >= 0.94), brand-ID, and the
  raw EMD similarity (how far from threshold).
- **DynaPhish core / PhishIntention** (`run_components.py`, expand277): detection, brand-ID, and
  per-component trace (logo found? logo matched? siamese similarity vs 0.83; which check stopped it).

Both detectors run on the **same** manipulated screenshots, so differences are purely model behavior.

## Metrics

Per (manipulation, intensity, detector): detection rate, brand-ID rate, mean score, and score
distribution. Primary output: a drop-from-baseline table, plus dose-response curves for the swept
knobs. Everything on the 110-brand base, so each cell is out of 110 (×N for multi-intensity).

## Caveats (for honesty in the writeup)

- The 110-brand base is benign brand login pages used as stand-ins for phishing (the paper's method),
  paired with squatted URLs for the domain check. This is a controlled robustness probe, not a
  claim about live phishing prevalence.
- EMD ignores URL/HTML; it sees only the screenshot. PhishIntention's domain check is evaluated both
  on (benign URL) and (squatted URL), as the paper does.
- Adversarial perturbations are white-box on PhishIntention's siamese net; EMD has no network to
  attack, so for EMD these are just added-noise images (still informative).
