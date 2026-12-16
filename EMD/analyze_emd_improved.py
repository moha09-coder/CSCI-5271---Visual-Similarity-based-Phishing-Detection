"""Compare original EMD vs the improved variants on detection, FP and ranking.

Positives = phishing4190 (phishing pages). Negatives = crawl_benign (110 legit).
Low-color subset = pages with n_colors <= 18 (the 509 the upstream bug drops).
"""
import argparse
import numpy as np
import pandas as pd


def auc(pos, neg):
    """ROC AUC via the Mann-Whitney U statistic (ties counted as 0.5)."""
    pos = np.asarray(pos, float)
    neg = np.asarray(neg, float)
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    allv = np.concatenate([pos, neg])
    order = allv.argsort(kind="mergesort")
    ranks = np.empty(len(allv), float)
    i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[order[j + 1]] == allv[order[i]]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2.0 + 1.0
        i = j + 1
    rank_pos = ranks[:len(pos)].sum()
    u = rank_pos - len(pos) * (len(pos) + 1) / 2.0
    return u / (len(pos) * len(neg))


def load(path):
    df = pd.read_csv(path)
    df["pred_score"] = pd.to_numeric(df["pred_score"], errors="coerce").fillna(0.0)
    return df.set_index("scr_path")["pred_score"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--colorcounts", required=True)
    ap.add_argument("--phish_orig", required=True)
    ap.add_argument("--phish_improved", required=True)
    ap.add_argument("--benign_orig", required=True)
    ap.add_argument("--benign_improved", required=True)
    ap.add_argument("--phish_weighted")
    ap.add_argument("--benign_weighted")
    ap.add_argument("--tau", type=float, default=0.94)
    args = ap.parse_args()
    tau = args.tau

    cc = pd.read_csv(args.colorcounts).set_index("scr_path")
    low = set(cc.index[cc["n_colors"] <= 18])

    po, pi_ = load(args.phish_orig), load(args.phish_improved)
    bo, bi = load(args.benign_orig), load(args.benign_improved)
    variants = [("original", po, bo), ("lowcolor-fix", pi_, bi)]
    if args.phish_weighted and args.benign_weighted:
        variants.append(("weighted-OT", load(args.phish_weighted), load(args.benign_weighted)))

    nP, nB = len(po), len(bo)
    base_fp = float((bo.values >= tau).mean())  # original FP@tau = the matched FP budget
    print(f"phishing pages={nP}  benign pages={nB}  low-color(<=18)={len(low)}")
    print(f"matched-FP budget = original FP@{tau} = {base_fp*100:.2f}%\n")
    hdr = (f"{'variant':<14}{'det@tau':>9}{'FP@tau':>9}{'det_low':>9}{'low_scored':>12}"
           f"{'AUC':>8}{'pileup':>9}{'t@matchFP':>11}{'det@matchFP':>12}")
    print(hdr)
    print("-" * len(hdr))
    for name, ps, bs in variants:
        det = float((ps.values >= tau).mean())
        lowdet = float((ps[ps.index.isin(low)].values >= tau).mean())
        low_scored = int((ps[ps.index.isin(low)].values > 0).sum())
        fp = float((bs.values >= tau).mean())
        a = auc(ps.values, bs.values)
        pile = float(((ps.values >= 0.90) & (ps.values < tau)).mean())
        # detection at the threshold that holds benign FP to the original's budget
        t_match = float(np.quantile(bs.values, 1.0 - base_fp)) if base_fp > 0 else float(bs.values.max())
        det_match = float((ps.values >= t_match).mean())
        print(f"{name:<14}{det*100:>8.2f}%{fp*100:>8.2f}%{lowdet*100:>8.2f}%{low_scored:>8}/{len(low):<3}"
              f"{a:>8.4f}{pile*100:>8.1f}%{t_match:>11.4f}{det_match*100:>11.2f}%")

    print(f"\n(det@tau/FP@tau at tau={tau}; det_low = detection on the {len(low)} low-color pages; "
          f"low_scored = low-color pages that get any score; AUC over phishing-vs-benign (threshold-free); "
          f"pileup = phishing scores in [0.90,tau); t@matchFP = threshold giving the same benign FP as the "
          f"original ({base_fp*100:.1f}%); det@matchFP = detection there, the apples-to-apples comparison.)")


if __name__ == "__main__":
    main()
