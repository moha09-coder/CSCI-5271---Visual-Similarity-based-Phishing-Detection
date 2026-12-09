# Datasets we synthesized

These are the datasets **we created** for the PhishNet evaluation (the standard APWG / expand277
data comes from Zenodo via `../download_data.sh`). They live here, under PhishIntention, and are
shared with the PhishZoo work (we ran the same data on both detectors).

| Path | What it is | Rows |
|---|---|---|
| `benign_ref/benign_ref.csv` | Benign control set: each protected brand's own login + home page (from expand277), scored against the brand's real domain. Measures false positives. | 289 |
| `benign_ref/build_benign_ref.py` | Rebuilds the above (and copies out the images) from expand277. | — |
| `attack_samples/phishintention_samples.csv` | 26 phishing4190 pages PhishIntention caught with the right brand (one per brand) + the AWL logo box per page, so logo attacks hit the matcher's region. | 26 |
| `attack_samples/phishzoo_samples.csv` | Same idea for PhishZoo (shared here). | 26 |
| `neutral_url_variants/visible_185_neutral.csv` | visible_185 with a neutral URL (`secure-account-check.com`) instead of the brand-name URL, so the domain check is tested fairly. | 185 |
| `neutral_url_variants/perturbed_7_neutral.csv` | Same for perturbed_7. | 7 |
| `neutral_url_variants/benign_ref_real_hostnames.csv` | benign_ref with `www.<brand>.com` hostnames. | 289 |
| `adversarial/` | The adversarial **image** dataset: generated on demand by `materialize.py` from the base pages + the transform libs in `../src/perturb.py` and `../src/perturb2.py`. A few example images are in `adversarial/examples/`. | — |

## Regenerate
```bash
# benign set (needs expand277 + the bundled domain_map.pkl from the PhishZoo package)
python benign_ref/build_benign_ref.py --expand ../data/targetlist/expand277 \
       --domain_map ../../phishzoo/src/domain_map.pkl

# full adversarial image set for the attack samples
python adversarial/materialize.py --samples attack_samples/phishintention_samples.csv \
       --root ../data/phishing4190 --out adversarial/images
```

The CSVs use the columns `scr_path, brand, domain` (+ `logo_box` for the attack samples), where
`scr_path` is relative to the dataset `--root` you pass at run time.
