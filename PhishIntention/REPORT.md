# PhishIntention — Detector Report

**Project:** PhishNet (CSCI 5271) · reproduction + hardening of PhishIntention from PhishingEval (Ji & Kim, USENIX Security 2025)
**Role in our pipeline:** the high-precision *confirmer* — when it fires, trust it; when it is silent, that is **not** proof a page is safe.

---

## 0. What PhishIntention is and how it works

PhishIntention (Liu et al., USENIX Security 2022) is a **reference-based visual** phishing detector: instead of learning "what phishing looks like," it checks whether a page *impersonates a known brand* on a domain that does not belong to that brand. It reports "phishing" only when **four checks all pass**, in order. The moment any check fails, the page is called benign and the run stops.

1. **Element detector (AWL).** A Faster R-CNN scans the screenshot and draws boxes around logos, input fields, buttons and text blocks. No elements → benign.
2. **Login-page check (CRP — Credential-Requiring Page).** First an HTML heuristic looks for a credential form; if inconclusive, a BiT-ResNet50 image classifier judges the screenshot plus the detected layout. Not a credential-entry page → benign.
3. **Logo matcher.** The first detected logo box is compared against **3,064 reference logos** (277 brands) by an OCR-aided Siamese network. The highest similarity must reach **0.83**; below that, benign.
4. **Domain check.** The URL's registrable name is compared with the matched brand's known domains. On the brand's own domain → benign (legitimate).

**How the data enters it:** the input is captured **automatically** by a crawler that renders each page in a browser and saves an upright **screenshot + URL + HTML**. So in normal operation the image is always right-side-up — this matters for §3.

### Baseline behavior (our reproduction, full datasets)

| Dataset | Pages | Flagged phishing | Correct brand | Reading |
|---|---|---|---|---|
| phishing4190 | 4,190 | **2,056 (49.1%)** | 1,975 (47.1%) | precise, but misses half |
| benign_ref (brands' own pages) | 289 | **0** | — | no false positives |
| benign_28 | 28 | 0 | — | no false positives |

When it fires, the brand is right **96%** of the time (our 2,056 catches match the paper exactly). The misses break down by the stage that dropped them: **not a login page — 1,031 (24.6%)** (the biggest leak), **no element — 542 (12.9%)**, **no brand match ≥ 0.83 — 288 (6.9%)**, **no logo box — 253 (6.0%)**, **domain check — 20 (0.5%)**. PhishIntention is **conservative**: that is why it almost never false-alarms, and also why it misses half of real phishing.

---

## 1. How we tested it — new techniques (beyond the paper)

The paper's robustness set applies simple single transforms and caps attack *combinations* at two. On the **26 pages PhishIntention caught with the correct brand** (one per brand), we built a sharper battery, each attack aimed at a **specific pipeline stage**:

- **URL / TLD swap** — rehost the identical page under the brand's name on another TLD (`paypal.top`), or as a subdomain (`paypal.secure-login.top`). Pixels unchanged; probes **stage 4 (domain check)**. *(This is the one that exposed the bug in §2.)*
- **Logo-level attacks** (inside the exact logo box the matcher uses) — logo on a colored disk, 2×2 tiled logo, occlusion bars, hue shift, grayscale, erase-and-replace-with-text, and **three combined edits at once**. Probe **stages 1 and 3**. Finding: the logo is a single point of failure — three combined edits drop detection to **15%**, which the paper never measured (it capped combinations at two).

We also ran whole-page rotation. It does break the detector (45° → 0/26, because the element detector expects upright pages), **but we do not treat it as a real threat and did not build a defense for it**: a phishing page rendered visibly tilted 45° would not fool a human victim into typing a password, and the normal crawler input is always upright (§0). We note it as a robustness limitation, not a vulnerability worth fixing.

---

## 2. The bug we found and fixed — TLD-blind domain check

The core contribution. This follows the Attack → Fix flow end to end.

### 1 · Attack
Host the identical phishing page on **`paypal.top`** — the real brand name on a different TLD. Nothing in the image changes; only the URL. (Variant: brand name in a subdomain, `paypal.secure-login.top`.)

### 2 · Why it works
The domain check calls `tldextract(url).domain`, which returns only the **registrable name** (`paypal`), and compares it to the brand's domain list — **ignoring the TLD**. So `paypal.com` (real) and `paypal.top` (attacker-owned) are indistinguishable to it. This is a genuine **bug in the released code**: the authors wrote the correct TLD-aware comparison and then **left it commented out**, shipping the name-only version instead (`model/eval_phishintention.py`):

```python
# if tldextract.extract(url).domain + '.' + tldextract.extract(url).suffix not in matched_domain:
  if tldextract.extract(url).domain not in matched_domain:
```

### 3 · How the current detector behaves
It treats `paypal.top` as PayPal's own domain → benign. **0 of 26 caught.** (The subdomain variant does *not* work — there the registrable name is `secure-login`, not a brand — so 26/26 are still caught; a useful control that shows the detector only trusts the registrable name.)

### 4 · Weakness we found
The domain check **trusts the brand name regardless of TLD**. Anyone can register `paypal.top`, `paypal.xyz`, etc.; only PayPal owns `paypal.com`. A reference-based detector that ignores the TLD throws away its single most reliable signal — and this is a realistic, zero-effort evasion a real attacker can use today.

### 5 · What we changed
We **fixed the bug** by making the domain check TLD-aware (`src/domain_allowlist.py`):
- Build, per brand, a set of its **official registrable domains with the TLD** — from the model's own `domain_map` (default `<name>.com`) plus a curated table for multi-domain brands (Microsoft → office.com, outlook.com, microsoftonline.com, live.com, bing.com …). Extendable via `official_domains.json` without touching code.
- New verdict: logo matches brand *X* but the page's full domain (`name + TLD`) is **not** in *X*'s allowlist → **phish**. This is the comparison the authors left commented out, generalized to each brand's real domains.
- To measure both the old and fixed verdict in one pass, the wrapper calls the matcher with a **sentinel URL** that bypasses the authors' internal domain suppression, recovers the *raw* logo match, then applies both the original name-only rule and the fixed rule. Every row reports `phish_orig` next to `phish_new`.
- **Additive:** the authors' model code in `model/` is unchanged; the fix lives in `src/`.

### 6 · How the improved system behaves

| Test (same data) | Before | After |
|---|---|---|
| `brand.top` bypass (26 pages) | 0/26 | **26/26** |
| Subdomain `brand.secure-login.top` (regression) | 26/26 | 26/26 |
| Benign false positives (289 real-hostname pages) | 0 | **0** |
| General detection, phishing4190 (4,190) | 49.1% (2,056) | 49.1% (2,057) |

On the natural phishing4190 the fix adds **one** real catch (`itau.social` — an Itau phish on a non-official TLD the old check had cleared).

### 7 · Conclusion
We fixed a real bug in the released code — a TLD-blind domain check the authors themselves had written correctly and left disabled — closing a zero-effort evasion **at no cost**: false positives stay at 0 and general detection is unchanged. On the natural set the gain looks tiny (+1) only because real phishers in that corpus rarely used this exact trick; the point is that the hole is now **closed and demonstrably so** on the attack set (0 → 26).

---

## 3. Strengths and weaknesses (after the fix)

| | Point | Evidence |
|---|---|---|
| Strength | Almost no false alarms | 0 of 289 brand pages, 0 of 28 benign_28 |
| Strength | Names the right brand when it fires | 96% of 2,056 flagged phishing pages |
| Strength | Explainable | every verdict names the deciding stage and the matched brand |
| Strength | Shrugs off mild image changes | mirrored logo, halved contrast, 5° tilt: 96–100% still caught |
| Strength (fixed) | No longer fooled by the TLD trick | `brand.top`: 0 → 26 of 26 |
| Weakness | Misses half of real phishing | 49.1% of 4,190 caught |
| Weakness | Only sees sign-in pages | 1,031 pages (24.6%) dropped as not a login page |
| Weakness | Logo is a single point of failure | logo→text: 8% caught; 3 combined edits: 15% |
| Weakness | Color-sensitive matcher | 180° hue shift: 50%; grayscale costs 27 points |
| Weakness | Fixed brand list | Meta, Namecheap: 0 of 66 caught each |
| Weakness | Not orientation-robust | 45° rotation → 0 (noted, not a realistic threat) |
| Weakness | Slow on CPU | ≈5 s/page, most of it in the Faster R-CNN |

---

## 4. Overall conclusion

PhishIntention is a precise but conservative confirmer: it misses half of real phishing but, when it fires, it is almost always right. Our contribution is to **find and fix a real bug** in the released detector — a domain check that ignored the TLD (the authors' own correct line, left commented out), which let any page evade detection by using the brand name on a foreign TLD. The fix closes that hole (0 → 26 of 26) **without any cost** to the baseline (general detection stays 49.1%, false positives stay 0). In PhishNet it remains the **high-precision confirmer**, now without the TLD blind spot.

---

## 5. Method notes

- **Code and weights.** PhishingEval `eval_phishintention.py`, unchanged, with the authors' released weights (`used_models.zip`, Zenodo 14668190) and the expand277 reference list. Two load-time shims for PyTorch 2.x: `weights_only=False` for the old checkpoints, and tldextract reading its bundled public-suffix list offline. CPU only, ≈5 s/page.
- **Attack set.** 26 phishing4190 pages PhishIntention caught with the correct brand, one per brand. Logo attacks act inside the first logo box from its own AWL detector — the box its matcher uses.
- **Benign set.** benign_ref = 289 login/home screenshots stored with expand277, given the URL `www.<brand domain>.com`. (A first pass with bare names wrongly flagged 17, because tldextract reads names like `.google`/`.dhl` as TLDs; real hostnames fix it.)
- **URL attacks.** Page unchanged, only the URL replaced: `<brand>.top` and `<brand>.secure-login.top`.
