"""
edit_logos.py - Make logo-edited copies of phishing screenshots, using the logo box Phishpedia found
in the clean run. URL (info.txt) and HTML (html.txt) are copied unchanged, so only the image differs.

Edits (based on the visible manipulations in the paper, Table 14):
    remove      fill the logo box with the surrounding background color ("Elimination")
    recolor     shift the logo's hue (or invert it if the logo is black/white/gray) ("ColorReplace")
    resize      shrink the logo to 60% in place ("Resizing")
    reposition  move the logo sideways ("Re-position")
    rotate      rotate the logo 15 degrees ("Rotation")
    add_text    write a short line of text across the lower part of the logo ("Adding Text")

Usage (needs only opencv-python and numpy, any Python environment):
    python edit_logos.py --results results.csv --out edited --edits remove recolor resize --preview 10

Output: edited/<edit>/<sample_id>/{shot.png, info.txt, html.txt}
        edited/preview/<edit>_<sample_id>.png   side-by-side before/after for checking by eye
"""
import argparse
import csv
import os
import shutil

import cv2
import numpy as np

ALL_EDITS = ["remove", "recolor", "resize", "reposition", "rotate", "add_text"]


def background_color(img, x1, y1, x2, y2, ring=4):
    """Median color of a thin ring just outside the box."""
    h, w = img.shape[:2]
    X1, Y1, X2, Y2 = max(x1 - ring, 0), max(y1 - ring, 0), min(x2 + ring, w), min(y2 + ring, h)
    outer = img[Y1:Y2, X1:X2].reshape(-1, 3)
    mask = np.ones((Y2 - Y1, X2 - X1), bool)
    mask[y1 - Y1:y2 - Y1, x1 - X1:x2 - X1] = False
    px = outer[mask.reshape(-1)]
    if len(px) == 0:
        px = outer
    return tuple(int(v) for v in np.median(px, axis=0))


def edit(img, box, kind):
    out = img.copy()
    h, w = img.shape[:2]
    x1, y1, x2, y2 = box
    x1, y1, x2, y2 = max(0, x1), max(0, y1), min(w, x2), min(h, y2)
    if x2 - x1 < 4 or y2 - y1 < 4:
        return None
    logo = img[y1:y2, x1:x2].copy()
    bw, bh = x2 - x1, y2 - y1
    bg = background_color(img, x1, y1, x2, y2)

    if kind == "remove":
        out[y1:y2, x1:x2] = bg

    elif kind == "recolor":
        hsv = cv2.cvtColor(logo, cv2.COLOR_BGR2HSV)
        if hsv[..., 1].mean() < 40:  # nearly colorless logo: hue shift does nothing, so invert instead
            out[y1:y2, x1:x2] = 255 - logo
        else:
            hsv[..., 0] = ((hsv[..., 0].astype(np.int16) + 60) % 180).astype(np.uint8)  # ~120 degree shift
            out[y1:y2, x1:x2] = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)

    elif kind == "resize":
        nw, nh = max(1, int(bw * 0.6)), max(1, int(bh * 0.6))
        out[y1:y2, x1:x2] = bg
        out[y1:y1 + nh, x1:x1 + nw] = cv2.resize(logo, (nw, nh), interpolation=cv2.INTER_AREA)

    elif kind == "reposition":
        shift = int(w * 0.25)
        nx1 = x1 + shift if x2 + shift <= w else max(0, x1 - shift)
        out[y1:y2, x1:x2] = bg
        out[y1:y2, nx1:nx1 + bw] = logo

    elif kind == "rotate":
        M = cv2.getRotationMatrix2D((bw / 2, bh / 2), 15, 1.0)
        out[y1:y2, x1:x2] = cv2.warpAffine(logo, M, (bw, bh), flags=cv2.INTER_LINEAR,
                                           borderMode=cv2.BORDER_CONSTANT, borderValue=bg)

    elif kind == "add_text":
        text = "Secure Login"
        scale = max(0.4, bh / 60)
        thick = max(1, int(scale * 2))
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, thick)
        if tw > bw:  # shrink text to fit the logo width
            scale *= bw / tw
            thick = max(1, int(scale * 2))
        ty = y1 + int(bh * 0.8)
        cv2.putText(out, text, (x1, ty), cv2.FONT_HERSHEY_SIMPLEX, scale, (40, 40, 40), thick, cv2.LINE_AA)
    else:
        raise ValueError(kind)
    return out


def preview(before, after, box, path, pad=60):
    h, w = before.shape[:2]
    x1, y1, x2, y2 = box
    X1, Y1, X2, Y2 = max(0, x1 - pad), max(0, y1 - pad), min(w, x2 + int(w * 0.3)), min(h, y2 + pad)
    a, b = before[Y1:Y2, X1:X2], after[Y1:Y2, X1:X2]
    sep = np.full((a.shape[0], 6, 3), 200, np.uint8)
    cv2.imwrite(path, np.hstack([a, sep, b]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True, help="CSV from run_phishpedia.py (uses the clean phishing rows)")
    ap.add_argument("--out", default="edited")
    ap.add_argument("--edits", nargs="+", default=["remove", "recolor", "resize"], choices=ALL_EDITS)
    ap.add_argument("--only_detected", action="store_true",
                    help="Only edit pages Phishpedia caught when clean (cleanest before/after comparison)")
    ap.add_argument("--preview", type=int, default=10, help="Save before/after previews for the first N pages")
    args = ap.parse_args()

    rows = []
    with open(args.results, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["label"] == "phish" and r["edit_type"] == "clean" and r["top_logo_box"]:
                if args.only_detected and r["prediction"] != "1":
                    continue
                rows.append(r)
    print(f"{len(rows)} clean phishing pages with a detected logo will be edited")

    prev_dir = os.path.join(args.out, "preview")
    os.makedirs(prev_dir, exist_ok=True)
    counts = {k: 0 for k in args.edits}

    for i, r in enumerate(rows):
        src = r["sample_dir"]
        img = cv2.imread(os.path.join(src, "shot.png"), cv2.IMREAD_COLOR)
        if img is None:
            continue
        box = [int(v) for v in r["top_logo_box"].split(",")]
        for kind in args.edits:
            new = edit(img, box, kind)
            if new is None:
                continue
            dst = os.path.join(args.out, kind, r["sample_id"])
            os.makedirs(dst, exist_ok=True)
            cv2.imwrite(os.path.join(dst, "shot.png"), new)
            for name in ("info.txt", "html.txt"):
                if os.path.exists(os.path.join(src, name)):
                    shutil.copy(os.path.join(src, name), os.path.join(dst, name))
            if i < args.preview:
                preview(img, new, box, os.path.join(prev_dir, f"{kind}_{r['sample_id']}.png"))
            counts[kind] += 1

    for k, n in counts.items():
        print(f"{k}: {n} pages written to {os.path.join(args.out, k)}")
    print(f"Check the before/after images in {prev_dir} before running Phishpedia on them.")


if __name__ == "__main__":
    main()
