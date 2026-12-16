# Robustness experiments: what input manipulations break EMD and DynaPhish

See `DESIGN.md` for the threat model and the full manipulation taxonomy. This README is the how-to and
the results index.

## What is tested

Two detectors, on the **same** manipulated screenshots:
- **EMD** (screenshot-based) — `../emd/emd_fast.py`, full screenshot vs merge277.
- **DynaPhish core = PhishIntention** (logo-based) — `../dynaphish/run_components.py`, expand277.

Base: the 110 brand pages in `crawl_benign` (the paper's robustness base). Each page is paired with a
squatted URL so it registers as phishing under the domain check (the paper's protocol). Baseline
detection on the un-manipulated pages is low (~24%, matching paper Table 8), so we report the **change
from baseline** and, for PhishIntention, the **pure logo-match rate** (did the siamese still match the
logo to a brand), which isolates the logo manipulation from the CRP/login gate.

Two image sources, both run through the same detectors:
1. **Our generated manipulations** (`manip_lib.py` + `generate_manip.py`): ~46 variants incl. intensity
   sweeps and manipulations the paper did not release. Generated at 1920px (both detectors downscale
   internally, so this is near-lossless and ~5x faster).
2. **The authors' released datasets**: `visible_dataset2` (13 visible manipulations) and
   `perturbated_dataset` (FGSM/PGD/CW white-box, ViT/Swin black-box, SRNet). Hardlinked into `gen/`
   under `authors_*` variant names so they flow through the identical pipeline (anchors to paper Tables 8-9).

## Files

| File | Role |
|---|---|
| `manip_lib.py` | all visible manipulation functions (PIL+numpy), registry of variants |
| `build_base.py` | crawl_benign -> manifests/base.csv (logo boxes, brand map, squat URLs) |
| `generate_manip.py` | generate our manipulated screenshots -> gen/<variant>/, manifests/<variant>.csv |
| `build_authors_manifest.py` | hardlink authors' images into gen/authors_* + manifests |
| `combine_manifests.py` | concatenate -> manifests/all_squat.csv (one run over everything) |
| `analyze_robustness.py` | per-variant detection / logo-match / brand-ID / flip, vs baseline |
| `manifests/brand_map.csv` | folder -> reference brand (hand-corrected) |

## Run order

```bash
PY=../../.venv-emd/Scripts/python
$PY build_base.py --use_map manifests/brand_map.csv
$PY generate_manip.py --max_width 1920            # ~45 min, ~5000 images
$PY build_authors_manifest.py                     # hardlinks authors' images into gen/
$PY combine_manifests.py                          # -> manifests/all_squat.csv
# EMD (Windows venv):
$PY ../emd/emd_fast.py --input_csv manifests/all_squat.csv --input_folder gen \
     --targetlist ../../PhishingEval/data/targetlist/merge277 --output_csv results/emd_all.csv
# PhishIntention (WSL GPU):
wsl -d Ubuntu -- bash -c '~/miniforge3/envs/phishintention/bin/python ../dynaphish/run_components.py \
     --input_csv manifests/all_squat.csv --input_folder gen --output_csv results/pi_all.csv --expand N'
$PY analyze_robustness.py --csv results/robustness_summary.csv
```

## Results

### EMD (7,127 images, `results/emd_all.csv`)

**EMD is essentially immune to logo manipulation.** Baseline detection on our 1920px base is 47%;
across all 46 of our manipulation variants and all intensities it stays in a 44–54% band. The only
dent is heavy whole-image Gaussian blur (kernel 15 -> 37%). Dose-response (detection vs intensity):

```
blur       3:49%  5:45%  9:45%  15:37%      <- only knob that clearly hurts EMD
jpeg       10:54% 30:47% 50:49% 70:51% 90:48%
downscale  0.125:46% 0.25:48% 0.5:48%
rotate     1:48% 5:47% 15:46% 30:46% 45:45%
scale/hue/noise/resize/font: all flat ~44-49%
```

Why: EMD resizes the whole screenshot to 100x100 and compares colour distributions, so the logo is a
few pixels and manipulating it barely moves the global signature. Its predicted *brand* flips a lot
under global changes (blur/downscale/jpeg/noise: 50–75% flip) but its brand-ID was ~6% correct to
begin with, so that is moot. Takeaway: **logo-level evasion does not work against EMD; only global
degradation (strong blur) or the capture resolution itself moves it.**

Caveat: EMD is sensitive to source resolution (our 1920px `original` scores 47% vs the authors'
native-res `authors_clean` 23%), because the 100x100 downscale differs. So compare our variants to
our `original`, and the authors' variants to `authors_clean`; do not compare across sources.

### PhishIntention (authors' set done; generated set running)

Two signals per manipulation: **logo_match** = did the siamese still match the logo to its brand
(pure logo robustness, baseline-free), and **detect** = full pipeline (adds the login/CRP gate +
domain check). On the authors' manipulated images:

1. **The login gate, not the logo matcher, is the bottleneck.** Every non-detected image fails at
   `not_login`. Even manipulations that leave the logo fully matchable detect at only ~22–25%,
   because the CRP/login classifier rejects the rest. E.g. resize: logo_match 76% but detect 25%.
2. **What breaks the logo matcher** (logo_match, authors' set):
   - elimination -> 1%, omission -> 5%  (logo gone: total evasion of the matcher)
   - color/recolor -> 27%, replacement -> 35%, font -> 38%, case -> 43%, flip -> 45%,
     integration/decoy -> 50%, location -> 52%
   - rotation 69%, scaling 63%, blur 65%, resize 76%  (geometric/quality: barely dent it)
3. **Replacement destroys brand-ID specifically:** logo_match 35% but brand-ID ~1%, i.e. the matcher
   now confidently returns the *decoy* brand, not the true one.
4. Adversarial perturbations (FGSM/PGD/CW/ViT/Swin) leave logo_match high (61–67%): imperceptible
   pixel noise does NOT fool this siamese much; the visible manipulations are far stronger evasions.

Caveat: the authors' `visible_dataset2` ships no un-manipulated original, and its white-box `clean`
images are anomalously low (logo_match 2%), so they are not a valid baseline. Read the authors'
numbers as absolute logo_match per manipulation; the clean baseline/drop comes from our generated set
(same resolution, real `original`), reported next.

### PhishIntention on our generated set (baseline = original, `results/pi_all.csv`)

Baseline `original`: detect 25%, logo_match 67%, brand-ID 64%. (Detect is capped ~25% by the
login/CRP gate even with an intact logo; logo_match is the clean logo-robustness signal.)

**Logo-matcher evasion, by manipulation (logo_match, drop from 67%):**

| Effect on logo matcher | Manipulations (logo_match) |
|---|---|
| Total evasion (<=7%) | blur k>=9 (1-3%), downscale <=0.25 (1-6%), elimination (3%), replace (5%), rotate >=30deg (4-7%), case (6-15%), font (6-8%), text-as-logo (6%) |
| Strong (15-40%) | omission icon/text (15-17%), hue 90 (26%), invert (29%), hue 180 (35%), grayscale (38%), resize-shrink (39%), rotate 15deg (40%), blur k5 (20%), flip-vertical (42%) |
| Weak (>=60%) | rotate <=5deg (65-68%), scale up (71-73%), resize-stretch (73%), flip-horizontal (65%), jpeg q>=50 (63-65%), noise <=15 (63-65%), add_text (60%) |

**Dose-response (logo_match vs intensity) - the headline curves:**

```
blur        k3:53%  k5:20%  k9:3%   k15:1%      <- cliff between k3 and k9
rotate      1:68%   5:65%   15:40%  30:7%  45:4% <- robust <=5deg, collapses past 15deg
downscale   0.5:40% 0.25:6% 0.125:1%            <- resolution loss kills it
jpeg        10:41%  30:57%  50:63%  70:64% 90:65% <- only q10 hurts
hue         30:48%  90:26%  180:35%             <- mid-hue worst
scale       1.1:73% 1.3:72% 1.5:71%             <- flat: scaling irrelevant
noise       5:65%   15:63%  30:49%              <- only heavy noise
resize      shrink0.6:39%  stretch1.6:73%       <- shrinking hurts, stretching doesn't
```

**Structural findings:**
1. **Horizontal flip barely hurts (65%) but vertical flip does (42%)** - the siamese is far more
   tolerant of left-right mirroring than top-bottom.
2. **Replacement is a brand-ID attack:** logo_match 5% but brand-ID 2% - when it does match, it
   returns the decoy brand.
3. **Almost all evasions fail at the `not_login` gate**; only blur k15 fails at `no_boxes` (the whole
   image is so destroyed the detector finds no elements).
4. **brand-ID tracks logo_match** (~3 points below) everywhere except replacement.
5. Our sweep extends the authors' set: they only ship rotation +/-3deg (stays 69%); our sweep to 45deg
   exposes the collapse. Where both cover a manipulation the ranking agrees.

### v2: realistic, human-invisible attacks (grounded in LogoMorph; `results/pi_v2.csv`)

See REALISTIC_RESEARCH.md. These all preserve the brand's perceived identity to a victim (LogoMorph's
user study: humans caught such pages at 0.59, ~coin-flip), so a low logo-match = a realistic evasion.
Baseline original: logo_match 67%, detect 25%. PhishIntention logo-match after each attack:

| Attack (all human-invisible) | logo-match | note |
|---|---|---|
| **Font replacement** (8 plausible fonts) | **9-15%** | the killer attack: re-render the wordmark in any plausible font. LogoMorph's core method; real kits do it via web-font substitution. |
| **Letter spacing** | 9% | just change tracking |
| **Homoglyph** (Cyrillic lookalikes) | 11-16% | pixel-identical to a human; defeats the OCR/siamese |
| **Case** (upper/lower/title) | 15-16% | paper Fig 1 (facebook->FACEBOOK), seen in real data |
| **Bold / italic** | 14-19% | weight/slant |
| **Font+case / font+spacing combos** | 12-14% | stacking subtle changes |
| **Recolor within brand palette** | 39-44% | moderate: the logo shape survives, only hue changes |
| **Trust badge** (padlock + "Secure") | 45% | adds a cue; mildly disturbs the logo box |
| **Logo + tagline text** | 65% | barely hurts |
| **Same-brand alternate logo** | 73% | does NOT evade - it's a real brand logo the reference list knows (only truly out-of-reference "outdated" logos would evade; ours came from the reference set) |

**Headline:** the most invisible attacks are the most effective. Simply rendering the brand name in a
different plausible font drops PhishIntention's logo matcher from 67% to ~10% while a victim sees a
normal, legitimate-looking brand page. Homoglyph substitution (literally the same-looking text) is
nearly as strong. These beat every "aggressive" manipulation from v1 on the realism axis while matching
them on evasion. Full-pipeline detection falls from 25% to 4-8%. EMD stays flat ~45-50% throughout
(immune, but ~6% brand-ID + 26% FP, so not a usable backstop on its own).

Nuance worth reporting: **same-brand variant logos do not help the attacker** when the reference list
already contains that brand's logos - the siamese recognizes them (73%, above baseline). This is a
small argument FOR maintaining broad per-brand reference sets.

### v3: image-logo generative variants (LogoMorph image attack; `results/pi_v3.csv`)

For icon/image logos there is no font to swap, so LogoMorph trains a diffusion model against the
detector's feature space. We approximate with pretrained SD-Turbo img2img (no detector-aware training).
Result (PhishIntention logo-match, baseline 67%):
- `v3_diffusion_mild` (strength 0.45): **68%** - no evasion (logo preserved -> still matches).
- `v3_diffusion_strong` (strength 0.6): **61%** - marginal, and text starts to garble (less realistic).

Finding: a *generic* generative variant does not evade - it either keeps the logo (matches) or degrades
it (a human notices). Evasion needs LogoMorph's detector-aware training. Clean contrast with the text
attacks: wordmark brands fall to ~10% with a trivial font swap and no training, while icon-only brands
are robust to cheap generative variation. **Text-based brand logos are the soft target.**

### Cross-detector takeaway
EMD and PhishIntention fail on disjoint inputs: logo manipulations that destroy PhishIntention
(elimination, blur, rotation>30, recolor, replace) leave EMD flat ~45%, while nothing logo-level moves
EMD. This asymmetry is the concrete case for an aggregate, and specifically for making the login/CRP
check a soft signal (it caps PhishIntention at 25% even on intact logos).
