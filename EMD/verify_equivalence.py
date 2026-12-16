"""Check emd_fast.py against the original (unmodified) PhishingEval EMD code.

For a sample of (test, reference) screenshot pairs, compute the score with the
original get_signature/get_feature and with the vectorized version, and report
any mismatch. "Skipped" means the original raised and would drop that pair.

    python verify_equivalence.py --tests <img dir or csv+folder> --refs <targetlist dir>
"""
import argparse
import glob
import os
import random
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ORIG_DIR = os.path.normpath(os.path.join(HERE, "..", "..", "PhishingEval", "code", "EMD"))
sys.path.insert(0, ORIG_DIR)
import eval_emd as orig  # noqa: E402  (original implementation)

sys.path.insert(0, HERE)
import emd_fast as fast  # noqa: E402


def collect(path, pattern):
    if os.path.isfile(path):
        return [path]
    return sorted(glob.glob(os.path.join(path, "**", pattern), recursive=True))


def orig_score(a, b):
    try:
        return float(orig.get_feature(a[0], b[0], a[1], b[1]))
    except Exception:
        return None  # original would skip this reference


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tests", required=True, help="dir (searched recursively for *.png) or a single image")
    ap.add_argument("--refs", required=True, help="dir (searched recursively for T*.png/T*.jpg etc.)")
    ap.add_argument("--n_tests", type=int, default=10)
    ap.add_argument("--n_refs", type=int, default=300)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    rng = random.Random(args.seed)
    tests = collect(args.tests, "*.png")
    refs = [p for p in collect(args.refs, "*") if os.path.basename(p).startswith("T")] or collect(args.refs, "*.png")
    tests = rng.sample(tests, min(args.n_tests, len(tests)))
    refs = rng.sample(refs, min(args.n_refs, len(refs)))
    print(f"{len(tests)} test images x {len(refs)} reference images")

    t0 = time.time()
    o_refs = [orig.get_signature(p) for p in refs]
    f_sigs = [fast.get_signature(p) for p in refs]
    f_refs = {
        "colors": np.stack([s[0] for s in f_sigs]),
        "centroids": np.stack([s[1] for s in f_sigs]),
        "n": np.array([s[2] for s in f_sigs]),
        "md": np.array([s[3] for s in f_sigs]),
    }

    # Signatures must agree exactly.
    sig_bad = 0
    for (o_sig, o_md), (col, cen, n, md) in zip(o_refs, f_sigs):
        o_col = np.array([s[0][0] for s in o_sig])
        o_cen = np.array([s[0][1] for s in o_sig])
        if not (len(o_sig) == n and np.array_equal(o_col, col[:n]) and np.allclose(o_cen, cen[:n], rtol=0, atol=0)
                and o_md == md):
            sig_bad += 1
    print(f"reference signatures: {len(refs) - sig_bad}/{len(refs)} identical")

    pairs = mismatches = skipped_agree = 0
    max_diff = 0.0
    t_orig = t_fast = 0.0
    for tp in tests:
        a_o = orig.get_signature(tp)
        a_f = fast.get_signature(tp)
        s = time.time()
        o = [orig_score(a_o, b) for b in o_refs]
        t_orig += time.time() - s
        s = time.time()
        f, valid = fast.scores_against_refs(a_f, f_refs)
        t_fast += time.time() - s
        for k, ov in enumerate(o):
            pairs += 1
            if ov is None or not valid[k]:
                if ov is None and not valid[k]:
                    skipped_agree += 1
                else:
                    mismatches += 1
                    print(f"  skip mismatch: {tp} vs {refs[k]} orig={ov} fast_valid={valid[k]}")
                continue
            d = abs(ov - f[k])
            max_diff = max(max_diff, d)
            if d > 1e-12:
                mismatches += 1
                print(f"  score mismatch: {tp} vs {refs[k]} orig={ov!r} fast={f[k]!r}")

    print(f"pairs compared: {pairs}, mismatches: {mismatches}, both-skipped: {skipped_agree}, "
          f"max |diff|: {max_diff:.2e}")
    print(f"scoring time  original: {t_orig:.2f}s   fast: {t_fast:.3f}s   (total {time.time() - t0:.1f}s)")
    print("RESULT:", "EQUIVALENT" if mismatches == 0 and sig_bad == 0 else "DIFFERENT")


if __name__ == "__main__":
    main()
