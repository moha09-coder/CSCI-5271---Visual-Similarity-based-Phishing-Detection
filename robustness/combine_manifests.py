"""Concatenate all per-variant manifests into one manifest per URL condition.

Lets each detector run once over every manipulated image instead of once per variant. The variant is
recoverable from scr_path (its first path segment). Writes manifests/all_squat.csv (phishing
condition) and manifests/all_benign.csv.
"""
import csv
import glob
import os

HERE = os.path.dirname(os.path.abspath(__file__))
MAN = os.path.join(HERE, "manifests")
SKIP = {"base.csv", "brand_map.csv", "all_squat.csv", "all_benign.csv", "authors_all.csv"}

for cond, suffix in [("all_squat.csv", ""), ("all_benign.csv", "_benign")]:
    rows = []
    for p in sorted(glob.glob(os.path.join(MAN, "*.csv"))):
        name = os.path.basename(p)
        if name in SKIP:
            continue
        is_benign = name.endswith("_benign.csv")
        if (suffix == "_benign") != is_benign:
            continue
        rows.extend(csv.DictReader(open(p)))
    with open(os.path.join(MAN, cond), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["scr_path", "domain", "brand", "html_path", "folder"])
        w.writeheader()
        w.writerows(rows)
    print(f"{cond}: {len(rows)} rows")
