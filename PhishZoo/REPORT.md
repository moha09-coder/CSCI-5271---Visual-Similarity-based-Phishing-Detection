# PhishZoo — Detector Report

**Project:** PhishNet (CSCI 5271) · reproduction + hardening of PhishZoo from PhishingEval (Ji & Kim, USENIX Security 2025)
**Role in our pipeline:** a high-recall *booster* — a weak "looks like brand X" signal that must never decide alone.

---

## 0. What PhishZoo is and how it works

PhishZoo (Afroz & Greenstadt, 2011) is a **reference-based** detector that predates deep learning: it matches brand logos with classic computer-vision keypoints, gated by page text. It decides in **four steps**:

1. **Tokenize.** Take the page's visible HTML text plus the URL tokens.
2. **TF-IDF gate.** Each of the 277 brands has **5 keywords**, extracted from that brand's own saved HTML. A brand becomes a *candidate* only if at least one of its keywords appears on the page. This is meant to narrow 277 brands down to a plausible few before the expensive image step.
3. **SIFT match.** For every candidate brand, each of its reference logos is matched against the **whole screenshot** (grayscale SIFT keypoints, FLANN matcher, Lowe ratio 0.9). Score = good matches ÷ the logo's keypoint count × 100. The brand's score is its best logo.
4. **Decide.** The page is phishing if **any candidate scores above 40**; the top scorer is the predicted brand. **There is no domain check** — the URL is used only as gate text, never to ask whether the page is actually on the brand's own site.

### Baseline behavior (our reproduction, full datasets)

| Dataset | Pages | Flagged phishing | Correct brand | Reading |
|---|---|---|---|---|
| phishing4190 | 4,190 | **3,678 (87.8%)** | ~24% | high recall, brand mostly wrong |
| benign_ref (brands' own pages) | 289 | **238 (82.4%)** | — | flags legitimate pages too |
| benign_28 | 28 | 28 (100%) | — | every legitimate page flagged |

PhishZoo catches **87.8%** of real phishing — but it also flags **82.4%** of legitimate brand pages and names the right brand only ~24% of the time. A "phishing" verdict from it therefore carries almost no information. The failures have four structural causes:

- **The gate is nearly always open.** The 5-keyword sets include stop words ("and" is a keyword for 81 brands, "the" for 41), and some brands' saved HTML was a proxy error page (keywords "proxy", "settings", "server"). The median phishing page opens **42** brands; the median legitimate page opens **122**.
- **Tiny reference logos win.** The score divides by the logo's keypoint count, so a logo with very few keypoints (90 of the 3,064 logos have < 20; some have 0–3) scores ~100% on two or three chance matches. Luno, typeform and National Bank of Canada get predicted on pages that have nothing to do with them.
- **No domain check.** A brand's own login page on its real domain is flagged whenever any logo matches.
- **No text, no candidates.** 283 phishing pages (6.8%) open no brand at all and are missed.

The score is also **not repeatable**: FLANN builds randomized trees, so re-running the same pages with different seeds changes the predicted brand on up to 8%.

---

## 1. How we tested it — new techniques (beyond the paper)

We ran the same sharpened attack battery as on PhishIntention (logo on a colored disk, 2×2 tiling, occlusion bars, three combined edits, rotation, hue/grayscale) on the **24 pages PhishZoo caught with the correct brand** (one per brand). Two findings shaped the fix — and both are things the paper's robustness set does not surface:

- **The verdict is not tied to the logo.** Erasing or replacing the logo leaves **83%** of pages still flagged, and 26% still get the right brand from *other* page elements. The decision is driven by the **text gate**, not the image. (Removing the HTML text, by contrast, drops detection from 100% to **17%** — that is the real evasion.)
- **The false positives are WRONG-brand matches.** On legitimate pages PhishZoo does not flag the page's *own* brand; it flags some *other* brand whose tiny logo matched by chance (a legitimate Ionos page → "Square"; an AOL page → "Mastercard"; 185 of the 238 benign false positives name a different brand). This is decisive for the fix: because the predicted brand is usually wrong, a check of the form "is the page on the *predicted* brand's domain?" cannot help.

---

## 2. Improvement — Domain check

### 1 · Attack / problem
Any page on which *some* reference logo matches gets flagged — including a brand's own real login page, and ordinary legitimate sites. Result: **82.4% of legitimate brand pages are flagged** as phishing (100% of benign_28).

### 2 · Why it works (why it fails)
Two reasons compound: (a) PhishZoo has **no domain awareness** at all — the URL is only gate text; and (b) its matches are frequently the **wrong brand**, because tiny reference logos score ~100% on chance keypoint matches. So the detector can neither tell "a real brand site" from "a phishing page," nor even name the site's real brand.

### 3 · How the current detector behaves
82.4% false positives on benign pages; because the matched brand is usually wrong, the verdict is close to noise.

### 4 · Weakness we found
No domain awareness **plus** wrong-brand matches. A brand-specific domain check ("is this page on the *predicted brand's* domain?") would clear almost nothing, because the predicted brand rarely matches the site's real owner.

### 5 · What we changed
A domain check (`src/domain_check.py`) built around the wrong-brand finding:
- Suppress a flag when the page is served on **any** protected brand's official domain. The idea is: a page on a **known brand's real domain is a legitimate site**, whatever the logo matcher guessed. A phishing page cannot be hosted on an official domain, so recall is preserved.
- The official-domain list is the **union** of every brand's real domains (`name + TLD`), built from `domain_map` (default `<name>.com`) plus curated multi-domain brands — the **same allowlist idea** used for PhishIntention, so both detectors share one notion of "official domain."
- Implemented as a pure post-decision filter on the page's domain (`--domain-check`), recording `phish_orig` and `phish_new` per page. **Additive:** the authors' decision logic is unchanged (the one-line sklearn API fix is documented separately in CHANGES.md).

### 6 · How the improved system behaves

| Test (same data) | Before | After |
|---|---|---|
| Benign false positives (289 real-hostname pages) | 82.4% (238) | **0.0% (0)** |
| General detection, phishing4190 (4,190) | 87.8% (3,678) | 87.7% (3,673) |

### 7 · Conclusion
The check removes **essentially all** false positives on the brand-page benign set (238 → 0) while detection barely moves (−5 pages, which happened to be served on an official domain). A "phishing" verdict now means the page matched a brand **and** is not on that or any other brand's real domain — enough to make PhishZoo usable as a signal instead of noise.

---

## 3. Strengths and weaknesses (after hardening)

| | Point | Evidence |
|---|---|---|
| Strength | Rarely misses a phishing page | 87.8% of 4,190 flagged |
| Strength | No training, nothing to retrain | a new brand needs only a folder of logos |
| Strength | Not fooled by color or ML perturbations | grayscale changes nothing; 4 of 7 perturbed_7 still caught |
| Strength | Cheap and explainable | CPU only; each verdict names the logo file that matched |
| Strength (new) | No false positives on brand-own-domain pages | 82.4% → 0% with the domain check |
| Weakness | Names the wrong brand | right on ~27% of flagged phishing pages |
| Weakness | Text gate is leaky and easy to evade | stop words open 81 brands; removing HTML text misses 83% |
| Weakness | Tiny reference logos dominate | logos with 0–10 keypoints score 100% on random pages |
| Weakness | Not repeatable | randomized FLANN changes the brand on up to 8% of re-runs |
| Weakness | Sensitive to mirroring and blur | right brand falls to 21% and 12% |

---

## 4. Overall conclusion

One additive component turns PhishZoo from too-noisy-to-use into a usable signal **on the brand-page benign set**: false positives **82.4% → 0%**, recall essentially unchanged (**87.8% → 87.7%**). Its verdict is still weak on its own — the brand it names is usually wrong, and the text gate is easy to strip — so in PhishNet it is the **high-recall booster**, sitting behind a shared domain gate and paired with PhishIntention, the high-precision confirmer. The combination plays to each detector's strength: PhishZoo rarely misses, PhishIntention is rarely wrong.

---

## 5. Method notes

- **Code.** Decision logic of PhishingEval `eval_phishzoo.py`, unchanged except one sklearn API rename (`get_feature_names` → `get_feature_names_out`), documented in CHANGES.md. One FLANN index per page instead of per logo; identical decision on 30/30 test pages. Reference images over 1,024 px are downscaled.
- **Benign set.** benign_ref = 289 login/home screenshots stored with expand277, scored with the brand's own domain. A real-world benign set of *unrelated* sites would show false positives this one cannot (the domain check only clears official-domain pages).
- **Attacks.** 24 phishing pages PhishZoo detected with the correct brand, one per brand. Logo attacks act inside the logo box found by PhishIntention's AWL detector, so both models are attacked on the same region. FLANN is seeded so a clean re-run is repeatable.
