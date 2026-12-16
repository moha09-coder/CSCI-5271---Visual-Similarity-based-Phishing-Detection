"""Benign false-positive evaluation: static domain check vs Brand-Lookup.

On the 110 benign pages (crawl_benign, each on its REAL domain), a PhishIntention flag is a FALSE POSITIVE
by definition (the pages are legitimate). We compare three ways of deciding whether a logo+CRP match is a
false positive, on the same candidate pages:

  1. no domain verification         -> pi_phish_nodomain == 1   (logo matched + credential page)
  2. static domain list (current)   -> pi_phish == 1            (domain_map, hand-maintained)
  3. Brand-Lookup (ours)            -> candidate AND search does NOT say the domain is the brand's home

Brand-Lookup and the static list are two ways to answer the same question ("does this domain legitimately
own this brand?"). The interesting output is the head-to-head: which false positives each one suppresses.

    python fp_eval_brand_lookup.py
"""
import os

import pandas as pd

import brand_lookup as bl

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "results", "crawl_benign_components.csv")
OUT = os.path.join(HERE, "results", "crawl_benign_fp_eval.csv")
K = 5


def rate(x, n):
    return f"{x}/{n} ({x / n:.1%})"


def main():
    d = pd.read_csv(CSV)
    n = len(d)
    cand = d[(d["pi_phish_nodomain"] == 1) & d["logo0_brand"].notna()].copy()

    brands = sorted(cand["logo0_brand"].unique())
    print(f"{n} benign pages; {len(cand)} flagged by logo+CRP (candidates); "
          f"{len(brands)} distinct matched brands to look up", flush=True)
    for i, b in enumerate(brands, 1):
        r = bl.lookup(b, "example.com", k=K)
        print(f"  [{i}/{len(brands)}] {b!r}: {r['source']}, {len(r['top_domains'])} domains", flush=True)

    recs = []
    for _, row in cand.iterrows():
        r = bl.lookup(row["logo0_brand"], str(row["domain"]), k=K)
        static_fp = row["pi_phish"] == 1                 # static list did NOT suppress -> FP under static
        bl_suppress = r["verdict"] == "legit"            # Brand-Lookup says legit -> not an FP under BL
        bl_fp = not bl_suppress                          # BL did not suppress -> FP under BL
        recs.append({"scr_path": row["scr_path"], "brand": row["logo0_brand"], "domain": r["domain"],
                     "logo0_verdict": row["logo0_verdict"], "bl_verdict": r["verdict"], "bl_rank": r["rank"],
                     "static_fp": static_fp, "bl_fp": bl_fp})
    out = pd.DataFrame(recs)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    out.to_csv(OUT, index=False)

    no_check = len(cand)
    fp_static = int(out["static_fp"].sum())
    fp_bl = int(out["bl_fp"].sum())
    unk = int((out["bl_verdict"] == "unknown").sum())

    print("\n== Benign false positives on crawl_benign (110 legit pages) ==")
    print(f"  no domain verification      : {rate(no_check, n)}")
    print(f"  static domain list (current): {rate(fp_static, n)}")
    print(f"  Brand-Lookup (ours)         : {rate(fp_bl, n)}   [{unk} unknown -> counted as FP, fail safe]")

    both = out[(out.static_fp) & (out.bl_fp)]
    bl_wins = out[(out.static_fp) & (~out.bl_fp)]      # static flags FP, BL correctly suppresses
    static_wins = out[(~out.static_fp) & (out.bl_fp)]  # static suppresses, BL flags (BL miss)
    print("\n== head-to-head on the candidates ==")
    print(f"  both still FP           : {len(both)}")
    print(f"  Brand-Lookup suppresses, static does NOT (BL wins): {len(bl_wins)}")
    print(f"  static suppresses, Brand-Lookup does NOT (BL miss): {len(static_wins)}")
    if len(bl_wins):
        print("\n  BL wins (brand | real domain | bl_rank) -- FPs the static list missed but search caught:")
        for _, r in bl_wins.iterrows():
            print(f"    {str(r.brand)[:24]:24} | {str(r.domain)[:34]:34} | #{r.bl_rank}")
    if len(static_wins):
        print("\n  BL misses (brand | real domain | bl_verdict) -- legit the static list knew but search didn't:")
        for _, r in static_wins.iterrows():
            print(f"    {str(r.brand)[:24]:24} | {str(r.domain)[:34]:34} | {r.bl_verdict}")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
