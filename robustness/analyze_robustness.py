"""Aggregate robustness results per manipulation for EMD and PhishIntention.

Reads results/emd_all.csv and/or results/pi_all.csv (each row is one manipulated image; the variant is
the first path segment of scr_path), plus manifests/all_squat.csv for the ground-truth brand. Reports,
per variant: detection rate, brand-ID rate, brand-flip-vs-original, mean score, and the drop from the
'original' baseline. Also groups the swept families into dose-response tables.

    python analyze_robustness.py                 # text tables
    python analyze_robustness.py --csv out.csv   # also write a tidy CSV
"""
import argparse
import csv
import os
import re
from collections import defaultdict

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, "results")
EMD_THR = 0.94

# group a variant name into its family and numeric level (for dose-response)
SWEEP_RE = re.compile(r"^(hue|rotate|scale|resize|blur|downscale|jpeg|noise|font)_(\d+p?\d*)$")


def variant_of(scr):
    return scr.split("/")[0]


def family_level(v):
    m = SWEEP_RE.match(v)
    if not m:
        return v, None
    return m.group(1), float(m.group(2).replace("p", "."))


def load_brand(manifest):
    man = pd.read_csv(manifest)
    man["variant"] = man["scr_path"].map(variant_of)
    man["key"] = man["scr_path"]
    return man.set_index("key")[["variant", "folder", "brand"]]


def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def brand_match(pred, truth):
    p, t = norm(pred), norm(truth)
    if not p or not t:
        return False
    return p == t or (len(t) >= 4 and (p.startswith(t) or t.startswith(p) or t in p or p in t))


def analyze_emd(man, path):
    if not os.path.exists(path):
        return None
    d = pd.read_csv(path)
    d["variant"] = d["scr_path"].map(variant_of)
    d["detect"] = pd.to_numeric(d["pred_score"], errors="coerce").fillna(0) >= EMD_THR
    # brand-flip vs the same folder's baseline prediction
    d["folder"] = d["scr_path"].map(lambda s: s.split("/")[1])
    ob = d[d.variant == BASELINE[0]]
    orig_brand = ob.set_index("folder")["pred_brand"].to_dict()
    d["flip"] = d.apply(lambda r: str(r["pred_brand"]) != str(orig_brand.get(r["folder"], "\0")), axis=1)
    g = d.groupby("variant").agg(n=("detect", "size"), detect=("detect", "mean"),
                                 mean_score=("pred_score", "mean"), flip=("flip", "mean"))
    return g


def analyze_pi(man, path):
    if not os.path.exists(path):
        return None
    d = pd.read_csv(path)
    d["variant"] = d["scr_path"].map(variant_of)
    d["folder"] = d["scr_path"].map(lambda s: s.split("/")[1])
    d["detect"] = d["pi_phish"] == 1
    # pure logo-matcher signal, independent of the CRP gate: did the siamese match the logo to a brand
    d["logo_match"] = d["logo0_brand"].notna()
    truth = man["brand"].to_dict()  # key = scr_path
    d["truth"] = d["scr_path"].map(truth)
    d["brand_correct"] = d.apply(lambda r: r["logo_match"] and brand_match(r.get("logo0_brand"), r["truth"]), axis=1)
    orig = d[d.variant == BASELINE[0]].set_index("folder")["logo0_brand"].to_dict()
    d["flip"] = d.apply(lambda r: str(r.get("logo0_brand")) != str(orig.get(r["folder"], "\0")), axis=1)
    # which component stopped the non-detected ones
    def stage(r):
        if r["detect"]:
            return "detected"
        if r.get("n_boxes", 0) == 0:
            return "no_boxes"
        if not ((r.get("html_crp") == 1) or (r.get("cls_crp") == 1)):
            return "not_login"
        if r.get("n_logo", 0) == 0:
            return "no_logo"
        if pd.isna(r.get("logo0_brand")):
            return "logo_unmatched"
        return "domain_or_ignored"
    d["stage"] = d.apply(stage, axis=1)
    g = d.groupby("variant").agg(n=("detect", "size"), detect=("detect", "mean"),
                                 logo_match=("logo_match", "mean"), brandID=("brand_correct", "mean"),
                                 flip=("flip", "mean"), mean_logo_sim=("logo0_top1_sim", "mean"))
    # dominant failure stage per variant
    dom = d[~d.detect].groupby("variant")["stage"].agg(lambda s: s.value_counts().idxmax() if len(s) else "")
    g["top_fail"] = dom
    return g, d


def dose_response(title, g, metric):
    """Print swept families (blur, rotate, jpeg, ...) as intensity -> metric curves."""
    if g is None or metric not in g.columns:
        return
    fams = {}
    for v in g.index:
        fam, lvl = family_level(v)
        if lvl is not None:
            fams.setdefault(fam, []).append((lvl, g.loc[v][metric]))
    if not fams:
        return
    print(f"\n----- {title}: {metric} vs intensity -----")
    for fam in sorted(fams):
        pts = sorted(fams[fam])
        curve = "  ".join(f"{lvl:g}:{val:.0%}" for lvl, val in pts)
        print(f"  {fam:10s} {curve}")


def show(title, g, baseline="original", cols=("detect", "brandID", "flip")):
    print(f"\n===== {title} =====")
    if g is None:
        print("  (results not available yet)")
        return
    base = g.loc[baseline] if baseline in g.index else None
    order = [baseline] + [v for v in g.index if v != baseline]
    for v in order:
        if v not in g.index:
            continue
        row = g.loc[v]
        parts = [f"n={int(row['n'])}"]
        for c in cols:
            if c in g.columns:
                val = row[c]
                drop = f" ({(val - base[c]) * 100:+.0f})" if base is not None and v != baseline else ""
                parts.append(f"{c}={val:.0%}{drop}")
        extra = ""
        if "mean_logo_sim" in g.columns and not pd.isna(row.get("mean_logo_sim")):
            extra += f" sim={row['mean_logo_sim']:.2f}"
        if "mean_score" in g.columns:
            extra += f" score={row['mean_score']:.3f}"
        if "top_fail" in g.columns and v != baseline:
            extra += f" fail={row['top_fail']}"
        print(f"  {v:16s} {'  '.join(parts)}{extra}")


BASELINE = ["original"]  # module-level so the analyze_* helpers see the chosen baseline


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=os.path.join(HERE, "manifests", "all_squat.csv"))
    ap.add_argument("--emd", default=os.path.join(R, "emd_all.csv"))
    ap.add_argument("--pi", default=os.path.join(R, "pi_all.csv"))
    ap.add_argument("--baseline", default="original")
    ap.add_argument("--csv")
    a = ap.parse_args()
    BASELINE[0] = a.baseline
    man = load_brand(a.manifest)

    emd = analyze_emd(man, a.emd)
    show("EMD (screenshot): detection + brand-flip vs baseline", emd, baseline=a.baseline, cols=("detect", "flip"))

    pi_out = analyze_pi(man, a.pi)
    pi = pi_out[0] if pi_out else None
    show("PhishIntention: full detection, logo-match, brand-ID, brand-flip", pi, baseline=a.baseline,
         cols=("detect", "logo_match", "brandID", "flip"))

    dose_response("EMD", emd, "detect")
    dose_response("PhishIntention", pi, "logo_match")

    if a.csv:
        frames = []
        if emd is not None:
            e = emd.add_prefix("emd_")
            frames.append(e)
        if pi is not None:
            frames.append(pi.add_prefix("pi_"))
        if frames:
            out = pd.concat(frames, axis=1)
            out.to_csv(a.csv)
            print(f"\nwrote {a.csv}")


if __name__ == "__main__":
    main()
