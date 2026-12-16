"""Vectorized re-implementation of PhishingEval/code/EMD/eval_emd.py.

The original computes each (test, reference) EMD score with nested Python
loops (~23 s per test screenshot). This version computes the same score for
all references at once with numpy and fans test screenshots out over worker
processes. It reproduces the original's behaviour exactly, quirks included:

  * signatures keep only the s=20 most common quantized RGBA colors, with
    Counter.most_common tie-breaking (first occurrence in x-major scan);
  * the 20x20 distance matrix is zero-padded when a signature has < 20 colors;
  * the greedy matching deletes *every* column tied for the row minimum, and a
    reference whose columns run out raises in the original (and is silently
    skipped) -- here it is marked invalid and skipped the same way;
  * the final score is 1 - emd after the original's x2 / /2 rescaling.

verify_equivalence.py checks the scores against the original functions.

Output CSV has the same columns as the original so the upstream analysis
notebook (code/analyze/analyze_emd.ipynb) and evaluate.py both work on it.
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

# Parameters copied from eval_emd.py
W = H = 100
S = 20
CDF = 32
P = Q = 0.5
TOP_N = 5
MD_CENTROID = np.sqrt(W * H)


def get_signature(path):
    """Return (colors[S,4] int, centroids[S,2] float, n_colors, md_color)."""
    img = Image.open(path)
    img = img.resize((W, H), Image.LANCZOS)
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    # Original iterates x (width) in the outer loop, y in the inner loop.
    arr = np.asarray(img).transpose(1, 0, 2).reshape(-1, 4).astype(np.int64) // CDF
    xs = np.repeat(np.arange(W), H)
    ys = np.tile(np.arange(H), W)

    keys = [tuple(px) for px in arr.tolist()]
    common = Counter(keys).most_common(S)

    n = len(common)
    colors = np.zeros((S, 4), dtype=np.int64)
    centroids = np.zeros((S, 2), dtype=np.float64)
    key_arr = arr[:, 0] * 512 + arr[:, 1] * 64 + arr[:, 2] * 8 + arr[:, 3]
    for k, (color, count) in enumerate(common):
        mask = key_arr == (color[0] * 512 + color[1] * 64 + color[2] * 8 + color[3])
        colors[k] = color
        centroids[k] = (int(xs[mask].sum()) / count, int(ys[mask].sum()) / count)
    maxes = colors[:n].max(axis=0)
    md_color = float(np.sqrt(float(np.dot(maxes, maxes))))
    return colors, centroids, n, md_color


def scores_against_refs(sig_a, refs):
    """EMD similarity of one test signature against every reference.

    Returns (scores[R], valid[R]); invalid entries are references the original
    code would have skipped because its greedy matching raised.
    """
    col_a, cen_a, n_a, md_a = sig_a
    col_b, cen_b, n_b, md_b = refs["colors"], refs["centroids"], refs["n"], refs["md"]

    dc = col_a[None, :, None, :] - col_b[:, None, :, :]            # R,S,S,4
    dis_color = np.sqrt((dc * dc).sum(-1).astype(np.float64))
    dp = cen_a[None, :, None, :] - cen_b[:, None, :, :]            # R,S,S,2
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
        valid &= has_col                    # original: np.min on empty array raises
        mind = np.where(alive, row, np.inf).min(axis=1)
        alive &= ~(row == mind[:, None])    # drop every column tied for the min
        emd += np.where(has_col, mind, 0.0)
    emd /= S
    emd = np.where(emd > 0.3, emd * 2, np.where(emd < 0.3, emd / 2, emd))
    score = np.where(1 - emd < 0, 0.0, 1 - emd)
    return score, valid


def load_targetlist(targetlist_dir, cache_dir):
    """Signatures of every reference screenshot (files starting with 'T')."""
    name = os.path.basename(os.path.normpath(targetlist_dir))
    cache = os.path.join(cache_dir, f"{name}_signatures.npz")
    if os.path.exists(cache):
        d = np.load(cache, allow_pickle=False)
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
    print(f"targetlist {name}: {len(set(brands))} brands, {len(paths)} screenshots")

    with Pool() as pool:
        sigs = pool.map(get_signature, paths, chunksize=32)
    refs = {
        "colors": np.stack([s[0] for s in sigs]),
        "centroids": np.stack([s[1] for s in sigs]),
        "n": np.array([s[2] for s in sigs]),
        "md": np.array([s[3] for s in sigs]),
        "brands": np.array(brands),
        "paths": np.array(paths),
    }
    os.makedirs(cache_dir, exist_ok=True)
    np.savez(cache, **refs)
    return refs


_REFS = None


def _init_worker(refs):
    global _REFS
    _REFS = refs


def _predict(task):
    idx, scr_path, true_brand, full_path = task
    try:
        sig = get_signature(full_path)
    except Exception as e:  # missing / unreadable screenshot
        return idx, [scr_path, true_brand, None, "0", [], []], f"{scr_path}: {e}"
    scores, valid = scores_against_refs(sig, _REFS)
    if not valid.any():
        return idx, [scr_path, true_brand, None, "0", [], []], None
    cand = np.flatnonzero(valid)
    # original: sort by (score, brand) descending, keep top 5
    order = sorted(cand, key=lambda r: (scores[r], _REFS["brands"][r]), reverse=True)[:TOP_N]
    names = [str(_REFS["brands"][r]) for r in order]
    vals = [float(scores[r]) for r in order]
    return idx, [scr_path, true_brand, names[0], str(vals[0]), names, vals], None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input_csv", required=True)
    ap.add_argument("--input_folder", required=True)
    ap.add_argument("--targetlist", required=True, help="e.g. PhishingEval/data/targetlist/merge277")
    ap.add_argument("--output_csv", required=True)
    ap.add_argument("--cache_dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache"))
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--limit", type=int, default=None, help="only the first N rows (smoke tests)")
    args = ap.parse_args()

    t0 = time.time()
    refs = load_targetlist(args.targetlist, args.cache_dir)
    print(f"loaded {len(refs['brands'])} reference signatures in {time.time() - t0:.1f}s")

    df = pd.read_csv(args.input_csv)
    if args.limit:
        df = df.head(args.limit)
    tasks = [(i, r["scr_path"], r["brand"], os.path.join(args.input_folder, r["scr_path"]))
             for i, r in df.iterrows()]

    rows, errors = [None] * len(tasks), []
    t1 = time.time()
    with Pool(args.workers, initializer=_init_worker, initargs=(refs,)) as pool:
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
    print(f"done: {n} screenshots in {time.time() - t1:.0f}s ({(time.time() - t1) / max(n, 1):.3f}s each, "
          f"{args.workers} workers), {len(errors)} errors -> {args.output_csv}")


if __name__ == "__main__":
    main()
