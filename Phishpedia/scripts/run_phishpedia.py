"""
run_phishpedia.py - Run Phishpedia over a folder of saved pages and log one CSV row per page.

Each page must be a folder containing:
    shot.png   screenshot
    info.txt   the URL (one line)
    html.txt   page HTML (optional for Phishpedia, but needed later for red-flag checks)

Usage (from inside the Phishpedia repo folder, after ./setup.sh):
    pixi run python /path/to/run_phishpedia.py --pages data/phish --label phish  --out results.csv
    pixi run python /path/to/run_phishpedia.py --pages data/benign --label benign --out results.csv
    pixi run python /path/to/run_phishpedia.py --pages edited/remove --label phish --edit remove --out results.csv

All runs append to the same CSV. Re-running skips rows already done, so it is safe to stop and restart.
"""
import argparse
import ast
import csv
import re
import os
import sys
import time

FIELDS = [
    "sample_id", "label", "edit_type", "url", "prediction", "predicted_brand",
    "similarity", "threshold", "logo_detected", "num_logo_boxes", "top_logo_box",
    "runtime_sec", "sample_dir", "error",
]


def read_url(info_path):
    """info.txt is either a plain URL, or (in Phishpedia's dataset) a Python dict that holds the URL."""
    with open(info_path, encoding="utf-8", errors="ignore") as fh:
        text = fh.read().strip()
    if text.startswith("{"):
        try:
            return str(ast.literal_eval(text)["url"]).strip()
        except Exception:
            m = re.search(r"['\"]url['\"]\s*:\s*['\"]([^'\"]+)", text)
            if m:
                return m.group(1).strip()
    return text


def already_done(out_path):
    done = set()
    if os.path.exists(out_path):
        with open(out_path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                done.add((row["sample_id"], row["label"], row["edit_type"]))
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", required=True, help="Folder that holds one sub-folder per page")
    ap.add_argument("--label", required=True, choices=["phish", "benign"])
    ap.add_argument("--edit", default="clean", help="Edit type for these pages (clean, remove, recolor, ...)")
    ap.add_argument("--out", default="results.csv")
    ap.add_argument("--phishpedia_dir", default=".", help="Path to the Phishpedia repo (default: current folder)")
    ap.add_argument("--threshold", type=float, default=None,
                    help="Logo-match cutoff. Repo default is 0.87; the paper used 0.83. Pick one and keep it for every run.")
    ap.add_argument("--limit", type=int, default=None, help="Only process the first N pages (for a quick test)")
    ap.add_argument("--save_vis", type=int, default=0,
                    help="Save Phishpedia's annotated screenshot for the first N pages (for manually checking logo boxes)")
    args = ap.parse_args()

    sys.path.insert(0, os.path.abspath(args.phishpedia_dir))
    from phishpedia import PhishpediaWrapper  # noqa: E402  (needs the Phishpedia environment)
    import cv2  # noqa: E402

    model = PhishpediaWrapper()
    if args.threshold is not None:
        model.SIAMESE_THRE = args.threshold
    threshold = model.SIAMESE_THRE
    print(f"Logo-match threshold: {threshold}")

    done = already_done(args.out)
    new_file = not os.path.exists(args.out)
    vis_dir = os.path.join(os.path.dirname(os.path.abspath(args.out)), "vis", f"{args.label}_{args.edit}")

    folders = sorted(d for d in os.listdir(args.pages) if os.path.isdir(os.path.join(args.pages, d)))
    if args.limit:
        folders = folders[: args.limit]

    with open(args.out, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()

        for i, sid in enumerate(folders):
            if (sid, args.label, args.edit) in done:
                continue
            d = os.path.join(args.pages, sid)
            shot, info, html = (os.path.join(d, n) for n in ("shot.png", "info.txt", "html.txt"))
            if not (os.path.exists(shot) and os.path.exists(info)):
                print(f"skip {sid}: missing shot.png or info.txt")
                continue
            url = read_url(info)

            row = dict(sample_id=sid, label=args.label, edit_type=args.edit, url=url,
                       threshold=threshold, sample_dir=os.path.abspath(d), error="")
            t0 = time.time()
            try:
                (pred, brand, _dom, plotvis, conf, boxes, _t1, _t2) = model.test_orig_phishpedia(url, shot, html)
                n_boxes = 0 if boxes is None else len(boxes)
                top_box = "" if n_boxes == 0 else ",".join(str(int(round(float(v)))) for v in boxes[0])
                row.update(prediction=int(pred), predicted_brand=brand or "",
                           similarity="" if conf is None else round(float(conf), 4),
                           logo_detected=int(n_boxes > 0), num_logo_boxes=n_boxes, top_logo_box=top_box)
                if i < args.save_vis and plotvis is not None:
                    os.makedirs(vis_dir, exist_ok=True)
                    cv2.imwrite(os.path.join(vis_dir, f"{sid}.png"), plotvis)
            except Exception as e:  # keep going; one bad page should not stop the batch
                row.update(prediction="", predicted_brand="", similarity="", logo_detected="",
                           num_logo_boxes="", top_logo_box="", error=repr(e)[:200])
            row["runtime_sec"] = round(time.time() - t0, 2)
            writer.writerow(row)
            f.flush()

    print(f"Done. Results in {args.out}")


if __name__ == "__main__":
    main()
