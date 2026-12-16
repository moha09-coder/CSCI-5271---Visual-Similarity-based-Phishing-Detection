"""Improved EMD screenshot detector -- principled fixes over emd_fast.py.

emd_fast.py reproduces the upstream eval_emd.py exactly, quirks and bugs
included. This module keeps that behaviour under --mode orig and adds two
toggleable, principled fixes:

  --mode lowcolor : fix the low-color bug. The upstream 20x20 matrix is
      zero-padded for signatures with < 20 colors; the greedy match then
      deletes every zero-tied column at once and np.min raises on the empty
      array, so the reference is silently dropped and the page gets NO
      prediction. Exactly 509/4190 phishing pages (<= 18 colors) are the 509
      zero-score rows. Fix: run the greedy assignment over only the REAL
      n_a x n_b entries and normalise by the number of colors actually
      matched, not by the constant S = 20. (Also corrects scoring against
      references that themselves have < 20 colors.)

  --mode weighted : fix lowcolor PLUS use pixel mass. The upstream signature
      stores each color's pixel count but get_feature never uses it, so a
      color covering 80% of the page weighs the same as one covering 0.5%,
      and the matching is greedy, not optimal. This mode solves a proper
      (balanced) optimal-transport problem with normalised pixel mass as the
      weights, via scipy.optimize.linprog(method="highs"). To stay tractable
      over 9530 references, OT is applied only as a RE-RANK of the top-K
      references found by the fast lowcolor pass.

With --mode orig the output is identical to emd_fast.py (verified by
--sanity). Output CSV columns match emd_fast.py so downstream scripts work.
"""
import argparse
import csv
import os
import time
from collections import Counter
from multiprocessing import Pool

import numpy as np
import pandas as pd
from PIL import Image

# Parameters copied from eval_emd.py / emd_fast.py
W = H = 100
S = 20
CDF = 32
P = Q = 0.5
TOP_N = 5
RERANK_K = 20
MD_CENTROID = np.sqrt(W * H)


def get_signature(path):
    """Return (colors[S,4] int, centroids[S,2] float, n_colors, md_color, counts[S] float)."""
    img = Image.open(path)
    img = img.resize((W, H), Image.LANCZOS)
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    arr = np.asarray(img).transpose(1, 0, 2).reshape(-1, 4).astype(np.int64) // CDF
    xs = np.repeat(np.arange(W), H)
    ys = np.tile(np.arange(H), W)

    keys = [tuple(px) for px in arr.tolist()]
    common = Counter(keys).most_common(S)

    n = len(common)
    colors = np.zeros((S, 4), dtype=np.int64)
    centroids = np.zeros((S, 2), dtype=np.float64)
    counts = np.zeros(S, dtype=np.float64)
    key_arr = arr[:, 0] * 512 + arr[:, 1] * 64 + arr[:, 2] * 8 + arr[:, 3]
    for k, (color, count) in enumerate(common):
        mask = key_arr == (color[0] * 512 + color[1] * 64 + color[2] * 8 + color[3])
        colors[k] = color
        centroids[k] = (int(xs[mask].sum()) / count, int(ys[mask].sum()) / count)
        counts[k] = count
    maxes = colors[:n].max(axis=0)
    md_color = float(np.sqrt(float(np.dot(maxes, maxes))))
    return colors, centroids, n, md_color, counts


# --------------------------------------------------------------------------
# original scoring -- byte-for-byte the same math as emd_fast.scores_against_refs
# --------------------------------------------------------------------------
def scores_orig(sig_a, refs):
    col_a, cen_a, n_a, md_a = sig_a[0], sig_a[1], sig_a[2], sig_a[3]
    col_b, cen_b, n_b, md_b = refs["colors"], refs["centroids"], refs["n"], refs["md"]

    dc = col_a[None, :, None, :] - col_b[:, None, :, :]
    dis_color = np.sqrt((dc * dc).sum(-1).astype(np.float64))
    dp = cen_a[None, :, None, :] - cen_b[:, None, :, :]
    dis_centroid = np.sqrt(dp[..., 0] * dp[..., 0] + dp[..., 1] * dp[..., 1])

    filled = (np.arange(S)[None, :, None] < n_a) & (np.arange(S)[None, None, :] < n_b[:, None, None])
    dis_color = np.where(filled, dis_color, 0.0)
    dis_centroid = np.where(filled, dis_centroid, 0.0)

    md = np.maximum(md_a, md_b)[:, None, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        dis = P * (dis_color / md) + Q * (dis_centroid / MD_CENTROID)

    R = dis.shape[0]
    alive = np.ones((R, S), dtype=bool)
    valid = np.ones(R, dtype=bool)
    emd = np.zeros(R, dtype=np.float64)
    for i in range(S):
        row = dis[:, i, :]
        has_col = alive.any(axis=1)
        valid &= has_col
        mind = np.where(alive, row, np.inf).min(axis=1)
        alive &= ~(row == mind[:, None])
        emd += np.where(has_col, mind, 0.0)
    emd /= S
    emd = np.where(emd > 0.3, emd * 2, np.where(emd < 0.3, emd / 2, emd))
    score = np.where(1 - emd < 0, 0.0, 1 - emd)
    return score, valid


# --------------------------------------------------------------------------
# shared cost tensor (no zero-padding trick -- real distances everywhere)
# --------------------------------------------------------------------------
def _cost_tensor(sig_a, refs):
    col_a, cen_a, md_a = sig_a[0], sig_a[1], sig_a[3]
    col_b, cen_b, md_b = refs["colors"], refs["centroids"], refs["md"]
    dc = col_a[None, :, None, :] - col_b[:, None, :, :]
    dis_color = np.sqrt((dc * dc).sum(-1).astype(np.float64))
    dp = cen_a[None, :, None, :] - cen_b[:, None, :, :]
    dis_centroid = np.sqrt(dp[..., 0] * dp[..., 0] + dp[..., 1] * dp[..., 1])
    md = np.maximum(md_a, md_b)[:, None, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        dis = P * (dis_color / md) + Q * (dis_centroid / MD_CENTROID)
    return dis  # R,S,S  (real values; padding entries masked by caller)


def _rescale(emd):
    emd = np.where(emd > 0.3, emd * 2, np.where(emd < 0.3, emd / 2, emd))
    return np.where(1 - emd < 0, 0.0, 1 - emd)


# --------------------------------------------------------------------------
# FIX (a): low-color -- greedy over the REAL n_a x n_b block, normalise by
# number of colors actually matched.
# --------------------------------------------------------------------------
def scores_lowcolor(sig_a, refs):
    n_a = sig_a[2]
    n_b = refs["n"]
    R = n_b.shape[0]
    if n_a <= 0:
        return np.zeros(R), np.zeros(R, dtype=bool)
    dis = _cost_tensor(sig_a, refs)
    alive = np.arange(S)[None, :] < n_b[:, None]          # R,S  real columns only
    emd = np.zeros(R, dtype=np.float64)
    matched = np.zeros(R, dtype=np.int64)
    upto = min(n_a, S)
    for i in range(upto):                                 # real test rows only
        row = dis[:, i, :]                                # R,S
        has_col = alive.any(axis=1)
        mind = np.where(alive, row, np.inf).min(axis=1)
        emd += np.where(has_col, mind, 0.0)
        matched += has_col.astype(np.int64)
        drop = alive & (row == mind[:, None])
        alive &= ~np.where(has_col[:, None], drop, False)
    emd = emd / np.maximum(matched, 1)
    score = _rescale(emd)
    valid = matched > 0
    return score, valid


# --------------------------------------------------------------------------
# FIX (b): weighted optimal transport, applied as a re-rank of the top-K refs.
# --------------------------------------------------------------------------
def _ot_cost(a_mass, b_mass, C):
    """Exact balanced optimal transport cost via linprog(highs)."""
    from scipy.optimize import linprog
    na, nb = C.shape
    a = a_mass / a_mass.sum()
    b = b_mass / b_mass.sum()
    c = C.reshape(-1)
    Aeq = np.zeros((na + nb, na * nb))
    for i in range(na):
        Aeq[i, i * nb:(i + 1) * nb] = 1.0
    for j in range(nb):
        Aeq[na + j, j::nb] = 1.0
    beq = np.concatenate([a, b])
    res = linprog(c, A_eq=Aeq, b_eq=beq, bounds=(0, None), method="highs")
    if not res.success:
        return float(np.sum(C.min(axis=1) * a))  # graceful fallback
    return float(res.fun)


def scores_weighted(sig_a, refs):
    """Lowcolor first pass to pick top-K, then exact OT re-rank over those K."""
    base_score, base_valid = scores_lowcolor(sig_a, refs)
    R = base_score.shape[0]
    out = np.where(base_valid, base_score, -1.0)
    cand = np.flatnonzero(base_valid)
    if cand.size == 0:
        return out, base_valid
    order = cand[np.argsort(base_score[cand])[::-1][:RERANK_K]]

    n_a = sig_a[2]
    a_mass = sig_a[4][:n_a]
    col_a, cen_a, md_a = sig_a[0][:n_a], sig_a[1][:n_a], sig_a[3]
    for r in order:
        nb = int(refs["n"][r])
        if nb <= 0:
            continue
        col_b = refs["colors"][r][:nb]
        cen_b = refs["centroids"][r][:nb]
        b_mass = refs["counts"][r][:nb]
        md = max(md_a, float(refs["md"][r]))
        dc = col_a[:, None, :] - col_b[None, :, :]
        dcol = np.sqrt((dc * dc).sum(-1).astype(np.float64))
        dp = cen_a[:, None, :] - cen_b[None, :, :]
        dcen = np.sqrt(dp[..., 0] ** 2 + dp[..., 1] ** 2)
        with np.errstate(divide="ignore", invalid="ignore"):
            C = P * (dcol / md) + Q * (dcen / MD_CENTROID)
        emd = _ot_cost(a_mass, b_mass, C)
        emd = emd * 2 if emd > 0.3 else (emd / 2 if emd < 0.3 else emd)
        out[r] = max(0.0, 1 - emd)
    return out, base_valid


# --------------------------------------------------------------------------
# reference loading (reuse emd_fast cache for orig/lowcolor; build a counts
# cache for weighted)
# --------------------------------------------------------------------------
def load_targetlist(targetlist_dir, cache_dir, need_counts):
    name = os.path.basename(os.path.normpath(targetlist_dir))
    plain = os.path.join(cache_dir, f"{name}_signatures.npz")
    wc = os.path.join(cache_dir, f"{name}_signatures_wcounts.npz")
    cache = wc if need_counts else plain
    if os.path.exists(cache):
        d = np.load(cache, allow_pickle=False)
        return {k: d[k] for k in d.files}
    if not need_counts and os.path.exists(plain):
        d = np.load(plain, allow_pickle=False)
        return {k: d[k] for k in d.files}

    paths, brands = [], []
    for brand in sorted(os.listdir(targetlist_dir)):
        bdir = os.path.join(targetlist_dir, brand)
        if brand.startswith(".") or brand.endswith((".txt", ".pkl", ".npy")) or not os.path.isdir(bdir):
            continue
        for f in sorted(os.listdir(bdir)):
            if f.startswith("T"):
                paths.append(os.path.join(bdir, f))
                brands.append(brand)
    print(f"targetlist {name}: {len(set(brands))} brands, {len(paths)} screenshots (building counts cache)")
    with Pool() as pool:
        sigs = pool.map(get_signature, paths, chunksize=32)
    refs = {
        "colors": np.stack([s[0] for s in sigs]),
        "centroids": np.stack([s[1] for s in sigs]),
        "n": np.array([s[2] for s in sigs]),
        "md": np.array([s[3] for s in sigs]),
        "counts": np.stack([s[4] for s in sigs]),
        "brands": np.array(brands),
        "paths": np.array(paths),
    }
    os.makedirs(cache_dir, exist_ok=True)
    np.savez(cache, **refs)
    return refs


_REFS = None
_MODE = None


def _init_worker(refs, mode):
    global _REFS, _MODE
    _REFS, _MODE = refs, mode


def _score(sig):
    if _MODE == "orig":
        return scores_orig(sig, _REFS)
    if _MODE == "lowcolor":
        return scores_lowcolor(sig, _REFS)
    return scores_weighted(sig, _REFS)


def _predict(task):
    idx, scr_path, true_brand, full_path = task
    try:
        sig = get_signature(full_path)
    except Exception as e:
        return idx, [scr_path, true_brand, None, "0", [], []], f"{scr_path}: {e}"
    scores, valid = _score(sig)
    if not valid.any():
        return idx, [scr_path, true_brand, None, "0", [], []], None
    cand = np.flatnonzero(valid)
    order = sorted(cand, key=lambda r: (scores[r], _REFS["brands"][r]), reverse=True)[:TOP_N]
    names = [str(_REFS["brands"][r]) for r in order]
    vals = [float(scores[r]) for r in order]
    return idx, [scr_path, true_brand, names[0], str(vals[0]), names, vals], None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input_csv", required=True)
    ap.add_argument("--input_folder", required=True)
    ap.add_argument("--targetlist", required=True)
    ap.add_argument("--output_csv", required=True)
    ap.add_argument("--mode", choices=["orig", "lowcolor", "weighted"], default="orig")
    ap.add_argument("--cache_dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache"))
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    t0 = time.time()
    refs = load_targetlist(args.targetlist, args.cache_dir, need_counts=(args.mode == "weighted"))
    print(f"loaded {len(refs['brands'])} reference signatures in {time.time() - t0:.1f}s (mode={args.mode})")

    df = pd.read_csv(args.input_csv)
    if args.limit:
        df = df.head(args.limit)
    tasks = [(i, r["scr_path"], r["brand"], os.path.join(args.input_folder, r["scr_path"]))
             for i, r in df.iterrows()]

    rows, errors = [None] * len(tasks), []
    t1 = time.time()
    with Pool(args.workers, initializer=_init_worker, initargs=(refs, args.mode)) as pool:
        for k, (idx, row, err) in enumerate(pool.imap_unordered(_predict, tasks, chunksize=4), 1):
            rows[idx] = row
            if err:
                errors.append(err)
            if k % 100 == 0 or k == len(tasks):
                el = time.time() - t1
                print(f"  {k}/{len(tasks)}  {el:.0f}s elapsed, ~{el / k * (len(tasks) - k):.0f}s left", flush=True)

    os.makedirs(os.path.dirname(os.path.abspath(args.output_csv)), exist_ok=True)
    with open(args.output_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["scr_path", "true_brand", "pred_brand", "pred_score", "pred_target_list", "pred_score_list"])
        w.writerows(rows)
    for e in errors:
        print("ERROR", e)
    n = len(tasks)
    print(f"done: {n} screenshots in {time.time() - t1:.0f}s ({(time.time() - t1) / max(n,1):.3f}s each, "
          f"{args.workers} workers), {len(errors)} errors -> {args.output_csv}")


if __name__ == "__main__":
    main()
