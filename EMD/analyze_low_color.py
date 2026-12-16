"""Does the low-color bug explain the zero-score rows in the shipped EMD results?

Counts each test screenshot's quantized colors (len of its EMD signature) and
cross-tabulates "<= 18 colors" against "score == 0" in a result CSV.

    python analyze_low_color.py --input_csv .../phishing4190_2.csv --input_folder .../phishing4190 \
        --result_csv ../../PhishingEval/code/EMD/result.csv
"""
import argparse
import os
from multiprocessing import Pool

import pandas as pd

from emd_fast import get_signature

LOW = 18  # signatures with <= 18 colors fail against every reference


def n_colors(path):
    try:
        return get_signature(path)[2]
    except Exception:
        return -1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--input_csv", required=True)
    ap.add_argument("--input_folder", required=True)
    ap.add_argument("--result_csv", required=True)
    ap.add_argument("--out", default="results/phishing4190_color_counts.csv")
    a = ap.parse_args()

    df = pd.read_csv(a.input_csv)
    with Pool() as pool:
        df["n_colors"] = pool.map(n_colors, [os.path.join(a.input_folder, p) for p in df["scr_path"]], chunksize=32)
    res = pd.read_csv(a.result_csv)[["scr_path", "pred_score"]]
    m = df.merge(res, on="scr_path", how="left")
    m["low_color"] = m["n_colors"].between(0, LOW)
    m["zero_score"] = m["pred_score"] == 0
    m[["scr_path", "brand", "n_colors", "pred_score"]].to_csv(a.out, index=False)

    print(f"screenshots: {len(m)}, unreadable: {(m.n_colors < 0).sum()}")
    print(f"low-color (<= {LOW} colors): {m.low_color.sum()} ({m.low_color.mean():.2%})")
    print(f"zero score in {os.path.basename(a.result_csv)}: {m.zero_score.sum()}\n")
    print(pd.crosstab(m.low_color, m.zero_score, rownames=["low_color"], colnames=["zero_score"], margins=True))
    print(f"\nwrote {a.out}")
