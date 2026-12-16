# DynaPhish reproduction (offline core: PhishIntention components)

DynaPhish's offline core is PhishIntention (see the sibling `PhishIntention/` folder for that pipeline).

**What we run and why.** Full DynaPhish needs paid Google APIs (Custom Search, Cloud Vision, Safe
Browsing), and it fetches the *live* phishing URLs from 2021–23, which are now mostly dead or parked.
Its results would therefore be time-dependent and not comparable with the paper. Without the Google
services, DynaPhish behaves like PhishIntention: if the logo's brand is in the reference list it runs
PhishIntention, otherwise it returns benign. So we run that core **offline** and record **every
component's output for every page**. Those per-component outputs let us attribute, stage by stage, where detection is lost.

Upstream code `PhishingEval/code/reproduce_phishintention/` is imported **unmodified**.

## Files

| File | What |
|---|---|
| `setup_wsl.sh` | Builds the env in WSL2 Ubuntu without sudo: Miniforge, Python 3.10, torch 2.4.1 + CUDA 12.1, detectron2 from source |
| `run_components.py` | Runs components A–E on every page, replays the upstream cascade for validation, and resumes if interrupted |
| `results/` | Output CSVs, one row per page with all component scores |
| `logs/` | Setup and run logs; `logs/env_versions.txt` holds the exact package versions |

## Setup

Why not the upstream environment: it pins torch 1.9 + CUDA 11.1 (no support for RTX 40-series
GPUs) and detectron2 wheels that exist only for those versions. The README even says the authors
couldn't reinstall it.

```powershell
# from Windows PowerShell (Git Bash mangles /mnt paths)
wsl -d Ubuntu -- bash "/mnt/d/UNI/Fall 2026/CSCI 5271 Introduction to Computer Security/Project/experiments/dynaphish/setup_wsl.sh"
```

Data and models (from `experiments/tools/`):
`python zenodo_download.py expand277 expand277_new` plus `used_models` (trained weights, placed in
`PhishingEval/code/reproduce_phishintention/models/` exactly as upstream `download_model.sh` does).

## Run

```bash
# inside WSL
PY=~/miniforge3/envs/phishintention/bin/python
D=../../PhishingEval/data
$PY run_components.py --input_csv $D/data_test/data_test.csv --input_folder $D/data_test \
    --output_csv results/data_test_components.csv
$PY run_components.py --input_csv $D/phishing4190/phishing4190_2.csv --input_folder $D/phishing4190 \
    --output_csv results/phishing4190_components.csv --expand N     # Rbase = paper Table 3
```

## Findings so far

1. **The authors' run probably had the domain check switched off.** The `url` column of the
   shipped `eval_result_2025-03-10.csv` holds file paths
   (`/home/fujiao/check/PhishingEval/data/phishing4190/<domain>`), not domains. `tldextract` parses
   those as an **empty domain**, so the check `'' not in matched_domain` is always true and every
   logo match counts as phishing. (`models/domain_map.pkl` maps 292 brands to bare second-level names,
   e.g. `Apple -> ['apple', 'icloud']`, so a real domain *would* match. Only the empty one never does.) On a phishing-only set this barely changes the numbers, but it
   matters for false-positive evaluation. Our runner records both variants
   (`pi_phish` / `pi_phish_nodomain`).

2. **The live title filter explains DynaPhish's low score, and it is evadable.** DynaPhish opens
   each URL in headless Chrome and returns *benign* if the live page title contains the domain or
   matches a hosting keyword list. `analyze_title_filter.py` applies the same rule to each page's
   **saved** `<title>` (what it said when crawled): only **120 pages (2.86%)** would be filtered,
   versus **43.94%** in the paper's live run. So most of that cut comes from what the sites had
   become by the time they were revisited (dead, parked, re-registered), not from the phishing
   content. The filter also drops real phishing: Roundcube/webmail login kits, `"Domain Suspension"`
   lures, MetaMask (`"block"` in "blockchain"). The list is unanchored substrings (`host`, `domain`,
   `server`, `isp`, `azure`, `network`, …), and a missing `|` silently merges the `joomla`/`webnode`
   entries. An attacker can simply put their own domain or "webmail" in the `<title>`.

## Results: `phishing4190`, Rbase (`expand277`)

40 min on the RTX 4070 (0.57 s/page), 0 errors. Logs: `logs/phishing4190_components.log`,
`logs/evaluate_phishing4190.log`.

| | Detected | Brand identified (Itp/Ntp) |
|---|---|---|
| Paper Table 3 | 2,056 (49.07%) | 2,027 (98.56%) |
| Authors' `eval_result_2025-03-10.csv` | 2,060 (49.16%) | 2,029 (98.50%) |
| Ours, domain check **off** (as in the authors' run) | 2,058 (49.12%) | 2,027 (98.49%) |
| Ours, domain check on (code as intended) | 2,054 (49.02%) | 2,023 (98.49%) |

**Agreement with the authors, page by page:** final decision 99.95% (domain off) vs 99.86% (domain on);
boxes found 100%; credential page 99.84%; HTML check 98.90% (likely an lxml version difference).

**The domain-check bug is confirmed.** On the 4 pages where the domain check changes the verdict,
the authors flagged all 4 as phishing, which only happens with the check off. Those 4 pages are a
finding in themselves:
- 3 × `www.linkedin.com` labelled LinkedIn phishing (phishing reached via LinkedIn's own domain,
  e.g. redirect abuse). A domain check can never flag these.
- 1 × `itau.social` labelled Itau. The check compares only the second-level label (`itau`) and
  ignores the TLD, so a squatted TLD passes as Itau's own domain (the paper's `capitalone.aaa`
  case, found in the real data).

### Where pages drop out of the AND chain (first component that said "benign")

| Stage | Pages |
|---|---|
| Detected | 2,054 (49.0%) |
| B + C: not a credential page | **1,037 (24.7%)** |
| A: no boxes found | 542 (12.9%) |
| D: logo not matched | 290 (6.9%) |
| A: boxes but no logo | 252 (6.0%) |
| E: domain check / ignored brand | 15 (0.4%) |

- **The login gate is the biggest loss.** A 12-page sample of the "not a credential page" group was
  mostly logo-only captures, harmless-looking pages (likely cloaking) and parked domains. Only a
  minority were real misses (a multi-step DHL lure, a Desjardins login page).
- **Logo misses are not near-misses.** Of the 290 unmatched logos, 78% score below 0.75 and only
  10 (3.4%) fall between 0.80 and 0.83; 5 scored ≥ 0.83 but failed the top-3 or aspect-ratio rules. For
  calibration, even non-logo crops score about 0.6 in this embedding, so a 0.6–0.83 "near threshold"
  band (as in paper Table 6) overstates how close these are. Lowering the threshold is a weak lever.
- **Checking every logo, not just the first, adds only 24 detections** (+0.6 points).
- **Hard-coded blind spot.** Matches to GoDaddy, Webmail Provider and GOV.UK are always ignored (to
  avoid flagging parked domains), but all 35 such matches were real phishing against those brands.

---

## Brand-Lookup (Track 1): false-positive suppression via search index

A small, dependency-light component that attacks the domain-check's false positives with the signal
Prof. Stephen suggested: **a real brand's site ranks at the top of a search engine for its own name; a
lookalike domain does not.** When the logo pipeline wants to flag a page (logo matches brand X, but the
page's domain is not on X's known-domain list), Brand-Lookup searches the brand name and asks whether the
page's own registrable domain is among the top results. If yes → legit site we didn't have on file →
**suppress the flag**; if no → flag stands; if search can't be reached → **unknown → do not suppress**
(fail safe). Files: `brand_lookup.py`, `demo_brand_lookup.py`, cache in `cache/brand_lookup.json`.

Deliberately simple (see `../ROADMAP.md`): keyless DuckDuckGo via `ddgs`, reusing the brand name the logo
matcher already produced. No Google Cloud Vision, no Selenium, no Safe Browsing, no whois/age checks, no
reference-list expansion — those are the heavy upstream parts and we skip them.

**Demo result** (`demo_brand_lookup.py`, 12 hand-built cases):

| | Result |
|---|---|
| Legit domains kept (false positives suppressed) | **7 / 7** |
| Phishing still flagged (true positives kept) | **5 / 5** |

Every canonical domain (`paypal.com`, `chase.com`, …) and a legit domain whose known-domain list is noted
incomplete (`santander.com`) ranked for its brand and was suppressed; every squat/homoglyph lookalike
(`paypal-account-verify.com`, `micros0ft-login.com`, …) did not rank and stayed flagged.

**Revisit on the real `phishing4190` set** (`revisit_with_brand_lookup.py`, post-processing the component
CSV — no PhishIntention re-run; one cached search per the 92 distinct matched brands). Brand-Lookup can
only *suppress* a flag, and this set is phishing-only, so this measures the **cost**: of PhishIntention's
2,054 detections (49.02%), Brand-Lookup suppressed **0** — detection stays **49.02%**.

| | Detections | Rate |
|---|---|---|
| PhishIntention (domain check on) | 2,054 | 49.02% |
| + Brand-Lookup | 2,054 | 49.02% |
| suppressed (lost true detections) | **0** | — |

Every phishing domain (squats, raw IPs, `trycloudflare.com`, `repl.co`, `wixsite.com`, …) failed to rank
for the brand it impersonated, so every flag stood; 1 page's brand could not be searched and was kept
flagged (fail-safe). So Brand-Lookup is **free of detection cost on real phishing** — its only effect is on
the benign (false-positive) side. Per-page verdicts: `results/phishing4190_brandlookup.csv`.

### Benign false-positive evaluation (`crawl_benign`, 110 legit pages — the honest test)

`fp_eval_brand_lookup.py` runs PhishIntention on the 110 benign pages (each on its REAL domain,
`benign110.csv`) and compares three ways to decide whether a logo+CRP match is a false positive, on the
same 28 flagged candidates. Output: `results/crawl_benign_fp_eval.csv`.

| FP decision | False positives |
|---|---|
| no domain check (logo+CRP alone) | 28/110 (25.5%) |
| static `domain_map` (current PhishIntention) | **2/110 (1.8%)** |
| Brand-Lookup (ours) | 8/110 (7.3%) |

The 8/110 row tests Brand-Lookup as a *replacement* for the domain check (it decides on every candidate).
Used that way it is **worse (7.3% vs 1.8%) — a real, expected negative result**: head to head it suppressed
**0** false positives the static list missed and itself wrongly flagged **6** legitimate canonical domains
(`wellsfargo.com`, `bankofamerica.com`, `linkedin.com`, `lloydsbank.co.uk`, `mtb.com`, `yahoo.com`). Why:
the matched brand's *verbose legal name* ("Wells Fargo & Company", "LinkedIn Corporation", "M & T Bank
Coporation", "Yahoo!") returns mostly encyclopedias (`wikipedia.org`, `grokipedia.com`) and not the brand's
own domain in the top 5; and `lloydsbank.co.uk` lost to the `lloydsbank.com` the search returned, under
strict full-domain matching (we refuse label-only matching on purpose — it is the `itau.social` bug).

But Brand-Lookup is meant as a **fallback**, consulted only when the
static list has no matching domain — not as a replacement. Those 6 wrongly-flagged pages all had the static
list suppress them correctly (`pi_phish == 0`), so the fallback never runs on them. Used that way the number
stays at the static **1.8%** on this set: **no harm, but also no benefit**, because every brand here is
already curated.

**The lesson (it reshapes how we pitch Track 1):** for a brand already in a curated list with correct
domains, a hand-maintained `domain_map` beats noisy web search, and on a set of *known* brands Brand-Lookup
can at best *tie* it, never beat it. Search-name cleaning and aggregator filtering would only move the
replacement number *toward* 1.8%, not below it, so tuning is not worth it. Brand-Lookup's value is **only in
the open-world case this set cannot show**: a brand (or a rebranded / regional domain) **not in `domain_map`
at all** — DynaPhish's unknown-brand premise. It is a fallback for what the curated list doesn't cover, not a
replacement for it.

**Other caveats:**
- Only as reliable as the free search endpoint. From this machine the backends threw repeated TLS drops;
  the clean-URL ones (`yandex`, `mullvad_brave`) worked, others returned redirect stubs we filter out. For
  a robust version, Google Custom Search (paid) is the upgrade path.
- It only helps when the legit domain actually ranks for the brand name; the 6 misses above are exactly
  this failure, and it is left flagged (fail-safe, but a false positive).
