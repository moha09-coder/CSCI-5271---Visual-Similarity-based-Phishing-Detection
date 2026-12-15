# PhishIntention — Detector Report

**Project:** PhishNet (CSCI 5271) · reproduction + hardening of PhishIntention from PhishingEval (Ji & Kim, USENIX Security 2025)
**Role in our pipeline:** the high-precision *confirmer* — when it fires, trust it; when it is silent, that is **not** proof a page is safe.

---

## 0. What PhishIntention is and how it works

PhishIntention (Liu et al., USENIX Security 2022) is a **reference-based visual** phishing detector: instead of learning "what phishing looks like," it checks whether a page *impersonates a known brand* on a domain that does not belong to that brand. It reports "phishing" only when **four checks all pass**, in order. The moment any check fails, the page is called benign and the run stops.

1. **Element detector (AWL).** A Faster R-CNN ("Automatic Website Layout" detector) scans the screenshot and draws boxes around logos, input fields, buttons, and blocks of text. If it finds no elements, the page is benign.
2. **Login-page check (CRP — Credential-Requiring Page).** First an HTML heuristic looks for a `<form>`/password field; if that is inconclusive, a BiT-ResNet50 image classifier judges the screenshot plus the detected layout. If the page is not a credential-entry page, it is benign.
3. **Logo matcher.** The **first** detected logo box is cropped and compared against **3,064 reference logos** (277 brands) by an OCR-aided Siamese network. The highest similarity must reach **0.83**; below that, benign.
4. **Domain check.** The URL's registrable name is compared with the matched brand's known domains. If the page is on the brand's own domain, it is benign (legitimate). Matches for GoDaddy, Webmail Provider, and gov.uk are always ignored (parked/ambiguous).

Only the **static** pipeline is run (the original tool can also click through to reveal hidden login forms; PhishingEval omits that step, and so do we).

### Baseline behavior (our reproduction, full datasets)

| Dataset | Pages | Flagged phishing | Correct brand | Reading |
|---|---|---|---|---|
| phishing4190 | 4,190 | **2,056 (49.1%)** | 1,975 (47.1%) | precise, but misses half |
| benign_ref (brands' own pages) | 289 | **0** | — | no false positives |
| benign_28 | 28 | 0 | — | no false positives |

When it fires, the brand is right **96%** of the time. Our 2,056 catches match the paper's number exactly. The misses break down by the stage that dropped them:

- **Not a login page — 1,031 pages (24.6%):** the single biggest leak. Parcel-fee pages, tracking lures, banner-only captures and prize pages ask for data without a classic sign-in box.
- **No element found — 542 (12.9%):** mostly tiny captures (a lone logo/icon instead of a full page).
- **No brand match ≥ 0.83 — 288 (6.9%):** redesigned/rare logos, or brands missing from the 277-brand list (Meta and Namecheap are never caught — Meta has no reference folder).
- **No logo box — 253 (6.0%):** the form is there but the brand appears only as text.
- **Domain check — 20 (0.5%):** includes real abuse like `itau.social` (passes because its registrable name is "itau").

The takeaway: PhishIntention is **conservative** — that is why it almost never false-alarms, and also why it misses half of real phishing.

---

## 1. How we tested it — new techniques (beyond the paper)

The paper's robustness set applies simple single transforms and caps attack *combinations* at two. We built a sharper battery on the **26 pages PhishIntention caught with the correct brand** (one page per brand, so no brand dominates), each attack designed to probe a **specific pipeline stage**:

- **URL / TLD swap** — rehost the identical page under the brand's name on another top-level domain (`paypal.top`), or as a subdomain (`paypal.secure-login.top`). Pixels unchanged; probes **stage 4 (domain check)**.
- **Whole-page rotation** — rotate the screenshot 45° / 90°. Probes **stage 1 (element detector)**.
- **Logo-level attacks** (inside the exact logo box the matcher uses) — logo on a colored disk, 2×2 tiled logo, occlusion bars, hue shift, grayscale, erase-and-replace-with-text, and **three combined edits at once** (erase + fake "Secure" text + page grain). Probe **stages 1 and 3**.
- **Page-level noise** — cookie banner, modal popup, whole-page shift, 45%-opacity logo. Controls that *should not* fool a robust detector.

Running these isolates which stage each attack breaks. Two of them disable the detector completely (0/26) and became the two weaknesses we fixed; the logo-level attacks confirmed the logo is a single point of failure (3-combined edits → 15% detected, a result the paper never measured).

---

## 2. Improvement 1 — Domain allowlist (TLD-aware)

### 1 · Attack
Host the identical phishing page on **`paypal.top`** — the real brand name on a different TLD. Nothing in the image changes; only the URL. (Variant: put the brand name in a subdomain, `paypal.secure-login.top`.)

### 2 · Why it works
The domain check calls `tldextract(url).domain`, which returns only the **registrable name** (`paypal`), and compares it to the brand's domain list — **ignoring the TLD**. So `paypal.com` (real) and `paypal.top` (attacker-owned) are indistinguishable to it. We confirmed this in the authors' own source: the TLD-aware comparison is present but **commented out** one line above the check they actually use.

### 3 · How the current detector behaves
It treats `paypal.top` as PayPal's own domain → benign. **0 of 26 caught.** (The subdomain variant does *not* work — there the registrable name is `secure-login`, not a brand — so 26/26 are still caught; a useful control.)

### 4 · Weakness we found
The domain check **trusts the brand name regardless of TLD**. Anyone can register `paypal.top`, `paypal.xyz`, etc.; only PayPal owns `paypal.com`. A reference-based detector that ignores the TLD throws away its single most reliable signal.

### 5 · What we changed
A TLD-aware **official-domain allowlist** (`src/domain_allowlist.py`):
- Build, per brand, a set of its **official registrable domains with the TLD** — from the model's own `domain_map` (default `<name>.com`) plus a curated table for multi-domain brands (Microsoft → office.com, outlook.com, microsoftonline.com, live.com, bing.com …). Extendable via `official_domains.json` without touching code.
- New verdict: logo matches brand *X* but the page's full domain (`name + TLD`) is **not** in *X*'s allowlist → **phish**.
- To measure both the old and new verdict in one pass, the wrapper calls the matcher with a **sentinel URL** so the authors' internal domain suppression is bypassed, recovers the *raw* logo match, then applies both the original name-only rule and the new allowlist rule. Every row reports `phish_orig` next to `phish_new`.
- **Additive:** the authors' model code in `model/` is unchanged; everything is in `src/`.

### 6 · How the improved system behaves

| Test (same data) | Before | After |
|---|---|---|
| `brand.top` bypass (26 pages) | 0/26 | **26/26** |
| Subdomain `brand.secure-login.top` (regression) | 26/26 | 26/26 |
| Benign false positives (289 real-hostname pages) | 0 | **0** |
| General detection, phishing4190 (4,190) | 49.1% (2,056) | 49.1% (2,057) |

On the natural phishing4190 the allowlist adds **one** real catch (`itau.social` — an Itau phish on a non-official TLD the old check had cleared).

### 7 · Conclusion
Closes a real, zero-effort bypass **at no cost**: false positives stay at 0 and general detection is unchanged. On the natural set the gain looks tiny (+1) only because real phishers in that corpus rarely used this exact trick — the value is that the vulnerability is now **closed** and demonstrably so on the attack set (0 → 26).

---

## 3. Improvement 2 — Rotation test-time augmentation (TTA)

### 1 · Attack
Rotate the whole screenshot **45°**.

### 2 · Why it works
The AWL element detector is trained on upright pages and expects axis-aligned boxes. On a tilted page it finds **no elements at all**, so the run ends benign at **stage 1** — the logo matcher never even runs. (At 45° the detector finds nothing on 12 of the 26 pages; at 90° only 1 of 26 survives.)

### 3 · How the current detector behaves
**0 of 26 caught** at 45°.

### 4 · Weakness we found
The detector stage has **no orientation robustness** — a single rotation disables the entire pipeline before any brand reasoning happens.

### 5 · What we changed
**Rotation test-time augmentation** (`src/phishintention.py`):
- When the normal upright pass finds no logo, re-run the element detector on **de-rotated copies** of the page at angles `[-45, 45, -15, 15, 90, 270, 180]°` (canvas expanded, white fill) and use the **first** angle that recovers a logo match.
- On the de-rotated (interpolated, messy) image the CRP login-page gate is **skipped**, because a logo box has already been found and the CRP classifier is unreliable on rotated pixels.
- The recovering angle is recorded per page (`tta_angle`), and TTA fires **only** when the upright pass found nothing, so upright pages are completely unaffected (no change to precision or speed on normal input).
- Additive.

### 6 · How the improved system behaves

| Test | Before | After |
|---|---|---|
| Page rotated 45° (26 pages) | 0/26 | **12/26** |

### 7 · Conclusion
Recovers **~46%** of the rotated pages. The other 14 are unrecoverable **by design of the attack, not of the fix**: the paper's rotation rotates *within a fixed canvas*, so the corner logo is rotated **off-screen and clipped** — those pixels are gone, and no de-rotation can bring them back. On pages whose logo stays on-canvas, TTA restores detection.

---

## 4. Strengths and weaknesses (after hardening)

| | Point | Evidence |
|---|---|---|
| Strength | Almost no false alarms | 0 of 289 brand pages, 0 of 28 benign_28 |
| Strength | Names the right brand when it fires | 96% of 2,056 flagged phishing pages |
| Strength | Explainable | every verdict names the deciding stage and the matched brand |
| Strength | Shrugs off mild image changes | mirrored logo, halved contrast, 5° tilt: 96–100% still caught |
| Strength (new) | Resists the TLD bypass | `brand.top`: 0 → 26 of 26 |
| Strength (new) | Partially resists rotation | 45°: 0 → 12 of 26 |
| Weakness | Misses half of real phishing | 49.1% of 4,190 caught |
| Weakness | Only sees sign-in pages | 1,031 pages (24.6%) dropped as not a login page |
| Weakness | Logo is a single point of failure | logo→text: 8% caught; 3 combined edits: 15% |
| Weakness | Color-sensitive matcher | 180° hue shift: 50%; grayscale costs 27 points |
| Weakness | Fixed brand list | Meta, Namecheap: 0 of 66 caught each |
| Weakness | Slow on CPU | ≈5 s/page, most of it in the Faster R-CNN |

---

## 5. Overall conclusion

PhishIntention is a precise but conservative confirmer: it misses half of real phishing but, when it fires, it is almost always right. We added **two additive components** that close the two cheapest evasions we found — the `brand.top` TLD bypass (0 → 26 of 26) and 45° rotation (0 → 12 of 26) — **without any cost** to its baseline (general detection stays 49.1%, false positives stay 0). In PhishNet it remains the **high-precision confirmer**, now also hardened against the TLD and rotation tricks.

---

## 6. Method notes

- **Code and weights.** PhishingEval `eval_phishintention.py`, unchanged, with the authors' released weights (`used_models.zip`, Zenodo 14668190) and the expand277 reference list. Two load-time fixes for PyTorch 2.x: `weights_only=False` for the old checkpoints, and tldextract reading its bundled public-suffix list offline. CPU only, ≈5 s/page.
- **Attack set.** 26 phishing4190 pages PhishIntention caught with the correct brand, one per brand. Logo attacks act inside the first logo box from its own AWL detector — the box its matcher uses. The same 33 image attacks were run on PhishZoo.
- **Benign set.** benign_ref = 289 login/home screenshots stored with expand277, given the URL `www.<brand domain>.com`. (A first pass with bare names wrongly flagged 17, because tldextract reads names like `.google`/`.dhl` as TLDs; real hostnames fix it.)
- **URL attacks.** Page unchanged, only the URL replaced: `<brand>.top` and `<brand>.secure-login.top`.
