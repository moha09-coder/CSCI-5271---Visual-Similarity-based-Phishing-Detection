# Adversarial image dataset

The adversarial pages are **generated deterministically**, not stored, so the "dataset" is the
generator + the sample list. Transforms live in `../../src/perturb.py` (paper-style logo edits +
whole-page transforms) and `../../src/perturb2.py` (attacks the paper never ran: overlays/popups,
logo-on-a-disk, occlusion bars, 2×2 tiling, 3-way combinations, whole-page shift, opacity).

- `examples/` — a handful of rendered PNGs for one page so you can eyeball them.
- `materialize.py` — writes the full set to disk:
  ```bash
  python materialize.py --samples ../attack_samples/phishintention_samples.csv \
                        --root ../../data/phishing4190 --out ./images
  ```
  Each output is named `<page>__<attack>.png`. Logo-level attacks use the `logo_box` column in the
  sample CSV (the AWL detector's box), so they hit the same region the matcher reads.
