"""Revisit the phishing4190 PhishIntention results with Brand-Lookup applied as a FP-suppressor.

Brand-Lookup can only turn a 'phish' verdict into 'benign'. phishing4190 is phishing-ONLY, so any
suppression here is a lost TRUE detection (a false negative). This script therefore measures the COST
of adding Brand-Lookup: how many of PhishIntention's current detections does it wrongly suppress?
(The BENEFIT -- fewer false positives -- can only be measured on a benign set, which we don't have yet.)

We do NOT re-run PhishIntention. We post-process results/phishing4190_components.csv and do one cached
search per distinct matched brand (resumable: the brand cache persists after each fetch).

    python revisit_with_brand_lookup.py
"""
import os

import pandas as pd

import brand_lookup as bl

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "results", "phishing4190_components.csv")
OUT = os.path.join(HERE, "results", "phishing4190_brandlookup.csv")
K = 5


def main():
    d = pd.read_csv(CSV)
    det = d[d["pi_phish"] == 1].copy()
    det = det[det["pi_brand"].notna()]
    brands = sorted(det["pi_brand"].unique())
    n = len(d)
    before = len(det)
    print(f"{n} pages, {before} detected by PhishIntention, {len(brands)} distinct brands to look up",
          flush=True)

    # One search per distinct brand (cached). domain arg is irrelevant to the fetch.
    for i, b in enumerate(brands, 1):
        r = bl.lookup(b, "example.com", k=K)
        print(f"  [{i}/{len(brands)}] {b!r}: {r['source']}, {len(r['top_domains'])} domains", flush=True)

    # Apply per detected page (all cached now -> instant).
    recs = []
    for _, row in det.iterrows():
        r = bl.lookup(row["pi_brand"], str(row["domain"]), k=K)
        recs.append({"scr_path": row["scr_path"], "brand": row["pi_brand"], "domain": r["domain"],
                     "true_brand": row["true_brand"], "verdict": r["verdict"], "rank": r["rank"],
                     "suppressed": r["verdict"] == "legit"})
    out = pd.DataFrame(recs)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    out.to_csv(OUT, index=False)

    sup = out[out["suppressed"]]
    unk = out[out["verdict"] == "unknown"]
    after = before - len(sup)
    print("\n== Brand-Lookup applied to phishing4190 (phishing-only set) ==")
    print(f"detections before Brand-Lookup : {before} ({before / n:.2%})")
    print(f"suppressed (lost TRUE detections): {len(sup)} ({len(sup) / before:.2%} of detections)")
    print(f"detections after Brand-Lookup  : {after} ({after / n:.2%})")
    print(f"pages whose brand could not be searched (unknown -> kept flagged): {len(unk)}")
    if len(sup):
        print("\nsuppressed detections (brand | matched domain | rank | labelled brand):")
        for _, r in sup.sort_values("brand").iterrows():
            print(f"  {str(r.brand)[:22]:22} | {str(r.domain)[:42]:42} | #{r['rank']} | {r.true_brand}")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
