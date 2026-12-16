"""Generate the v2 realistic manipulation set (see REALISTIC_RESEARCH.md and manip_lib_v2.py).

Same base (110 brands), same 1920px cap, same manifest format as v1, so v2 variants flow through the
identical EMD/PhishIntention runners and analysis. Variant names are prefixed `v2_`.

    python generate_v2.py            # all v2 variants
    python generate_v2.py --limit 5  # smoke test
"""
import argparse
import csv
import os
import re

from PIL import Image

import manip_lib_v2 as V2

HERE = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.join(HERE, "gen")
MAN = os.path.join(HERE, "manifests")
REF = os.path.normpath(os.path.join(HERE, "..", "..", "PhishingEval", "data", "targetlist", "expand277"))


def pretty(folder):
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", folder)
    s = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", " ", s)
    return s.replace("_", " ").strip() or folder


def load_scaled(png, box, max_width=1920):
    img = Image.open(png).convert("RGB")
    if max_width and img.width > max_width:
        s = max_width / img.width
        img = img.resize((max_width, max(1, round(img.height * s))), Image.LANCZOS)
        box = tuple(v * s for v in box)
    return img, box


def variant_logo_for(ref_brand, box_wh):
    """A different official logo of the same brand, from its expand277 reference folder."""
    d = os.path.join(REF, ref_brand)
    if not os.path.isdir(d):
        return None
    imgs = sorted(f for f in os.listdir(d)
                  if f.lower().endswith((".png", ".jpg", ".jpeg")) and not f.startswith(("loginpage", "homepage")))
    if not imgs:
        return None
    pick = imgs[len(imgs) // 2]  # a stable middle one
    try:
        return Image.open(os.path.join(d, pick)).convert("RGB")
    except Exception:
        return None


def gen_variant(name, fn, kwargs, kind, rows, limit):
    outdir = os.path.join(GEN, name)
    os.makedirs(outdir, exist_ok=True)
    want = len(rows[:limit] if limit else rows)
    if len([f for f in os.listdir(outdir) if f.endswith(".png")]) >= want and os.path.exists(os.path.join(MAN, f"{name}.csv")):
        return want  # resume
    man = []
    for r in (rows[:limit] if limit else rows):
        img, box = load_scaled(r["png"], (float(r["x1"]), float(r["y1"]), float(r["x2"]), float(r["y2"])))
        kw = dict(kwargs)
        if kind == "brand":
            kw["brand"] = pretty(r["folder"])
        elif kind == "variant":
            vl = variant_logo_for(r["ref_brand"], None)
            if vl is None:
                continue
            kw["variant_logo"] = vl
        try:
            out = fn(img, box, **kw)
        except Exception as e:
            print(f"  ! {name}/{r['folder']}: {e}")
            continue
        rel = f"{name}/{r['folder']}.png"
        out.convert("RGB").save(os.path.join(GEN, rel))
        html = os.path.relpath(os.path.join(os.path.dirname(r["png"].replace("/", os.sep)), "login.html"), GEN).replace("\\", "/")
        man.append({"scr_path": rel, "brand": r["ref_brand"], "folder": r["folder"],
                    "squat_url": r["squat_url"], "benign_url": r["benign_url"], "html_path": html})
    for cond, col in [("", "squat_url"), ("_benign", "benign_url")]:
        with open(os.path.join(MAN, f"{name}{cond}.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["scr_path", "domain", "brand", "html_path", "folder"])
            w.writeheader()
            for m in man:
                w.writerow({"scr_path": m["scr_path"], "domain": m[col], "brand": m["brand"],
                            "html_path": m["html_path"], "folder": m["folder"]})
    return len(man)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    rows = list(csv.DictReader(open(os.path.join(MAN, "base.csv"))))
    os.makedirs(GEN, exist_ok=True)
    variants = []
    for name, (fn, kw, kind) in V2.SINGLE.items():
        variants.append((name, fn, kw, kind))
    for name, (fn, param, values, kind) in V2.SWEEP.items():
        for v in values:
            variants.append((f"{name}_{v}".replace(".ttf", "").replace(".", "p"), fn, {param: v}, kind))
    total = 0
    for name, fn, kw, kind in variants:
        n = gen_variant(name, fn, kw, kind, rows, a.limit)
        total += n
        print(f"{name:26s} {n} images")
    print(f"\n{len(variants)} v2 variants, {total} images")


if __name__ == "__main__":
    main()
