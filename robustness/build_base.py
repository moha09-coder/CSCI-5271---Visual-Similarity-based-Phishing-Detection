"""Build the 110-brand base manifest for the robustness study, from crawl_benign.

For each brand folder it reads login.png, the YOLO logo box (class 1 in <id>-login.txt), the benign
URL, and fuzzy-maps the folder name to a reference brand in expand277 (for brand-ID scoring). It also
makes a squatted URL so the page registers as phishing under PhishIntention's domain check (the
paper's protocol). Output: manifests/base.csv with columns the runners and analysis use.

The fuzzy brand map is written to manifests/brand_map.csv for manual review; fix any wrong row there
and rerun with --use_map to apply the corrected mapping.
"""
import argparse
import csv
import os
import re

import tldextract
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(HERE, "..", "..", "PhishingEval", "data"))
BENIGN = os.path.join(DATA, "crawl_benign")
REF = os.path.join(DATA, "targetlist", "expand277")


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def best_ref_brand(folder, ref_brands, ref_norms):
    """Fuzzy match a crawl_benign folder name to a reference brand name."""
    fn = norm(folder)
    if fn in ref_norms:
        return ref_norms[fn], "exact"
    # longest reference whose normalized form is a prefix of, or contained in, the folder (and >=4)
    cands = []
    for rn, rname in ref_norms.items():
        if len(rn) < 4:
            continue
        if fn.startswith(rn) or rn.startswith(fn) or rn in fn or fn in rn:
            cands.append((len(os.path.commonprefix([fn, rn])), len(rn), rname))
    if cands:
        cands.sort(reverse=True)
        return cands[0][2], "fuzzy"
    return "", "none"


def logo_box(folder_path, W, H):
    for f in os.listdir(folder_path):
        if f.endswith("-login.txt"):
            for line in open(os.path.join(folder_path, f)):
                p = line.split()
                if len(p) == 5 and p[0] == "1":  # class 1 = Logo
                    cx, cy, w, h = map(float, p[1:])
                    x1, y1 = (cx - w / 2) * W, (cy - h / 2) * H
                    x2, y2 = (cx + w / 2) * W, (cy + h / 2) * H
                    return (max(0, x1), max(0, y1), min(W, x2), min(H, y2))
    return None


def squat(url):
    """Deterministic typo-squat: SLD -> SLD-login, so it is not in the brand's domain map."""
    ext = tldextract.extract(url)
    if not ext.domain:
        return url
    return f"https://www.{ext.domain}-login.{ext.suffix or 'com'}/"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--use_map", help="corrected brand_map.csv to apply instead of fuzzy matching")
    a = ap.parse_args()

    ref_brands = [d for d in os.listdir(REF) if os.path.isdir(os.path.join(REF, d))]
    ref_norms = {norm(b): b for b in ref_brands}

    override = {}
    if a.use_map and os.path.exists(a.use_map):
        for r in csv.DictReader(open(a.use_map)):
            override[r["folder"]] = r["ref_brand"]

    os.makedirs(os.path.join(HERE, "manifests"), exist_ok=True)
    rows, map_rows, skipped = [], [], []
    for folder in sorted(os.listdir(BENIGN)):
        fp = os.path.join(BENIGN, folder)
        png = os.path.join(fp, "login.png")
        if not os.path.isdir(fp) or not os.path.exists(png):
            continue
        try:
            W, H = Image.open(png).size
        except Exception as e:
            skipped.append((folder, f"image: {e}"))
            continue
        box = logo_box(fp, W, H)
        if box is None:
            skipped.append((folder, "no logo box"))
            continue
        url = ""
        if os.path.exists(os.path.join(fp, "login.txt")):
            url = open(os.path.join(fp, "login.txt")).read().strip().splitlines()[0]
        ref, how = (override.get(folder, ""), "override") if override else best_ref_brand(folder, ref_brands, ref_norms)
        if not override:
            ref, how = best_ref_brand(folder, ref_brands, ref_norms)
            ref = override.get(folder, ref)
        map_rows.append({"folder": folder, "ref_brand": ref, "match": how})
        rows.append({
            "folder": folder, "ref_brand": ref,
            "png": os.path.relpath(png, HERE).replace("\\", "/"),
            "W": W, "H": H,
            "x1": round(box[0], 1), "y1": round(box[1], 1), "x2": round(box[2], 1), "y2": round(box[3], 1),
            "benign_url": url, "squat_url": squat(url),
        })

    with open(os.path.join(HERE, "manifests", "base.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    if not a.use_map:
        with open(os.path.join(HERE, "manifests", "brand_map.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["folder", "ref_brand", "match"])
            w.writeheader()
            w.writerows(map_rows)

    nmatched = sum(1 for r in rows if r["ref_brand"])
    print(f"base pages: {len(rows)}  (skipped {len(skipped)})")
    print(f"brand mapped to a reference brand: {nmatched}/{len(rows)}")
    for folder, why in skipped:
        print(f"  skipped {folder}: {why}")
    nofuzz = [r["folder"] for r in rows if not r["ref_brand"]]
    if nofuzz:
        print("no reference brand found for:", ", ".join(nofuzz))
    print("-> manifests/base.csv" + ("" if a.use_map else ", manifests/brand_map.csv (review it)"))


if __name__ == "__main__":
    main()
