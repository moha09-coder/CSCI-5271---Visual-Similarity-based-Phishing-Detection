"""Generate manipulated screenshots for every manipulation x intensity on the 110-brand base.

Reads manifests/base.csv, applies each manipulation from manip_lib (VISIBLE + SWEPT) to all pages,
writes images to gen/<variant>/<folder>.png, and one manifest per variant at manifests/<variant>.csv
with columns (scr_path, domain, brand, html_path) understood by run_components.py and emd_fast.py.
Two URL conditions per variant: squatted (default, makes it register as phishing) is in the manifest;
the benign-URL manifest is written too for the domain-check comparison.

    python generate_manip.py            # all variants, both URL conditions
    python generate_manip.py --only elimination,rotate,blur --limit 5   # smoke test
"""
import argparse
import csv
import os
import re

from PIL import Image

import manip_lib as M


def pretty(folder):
    """Folder name -> human brand wordmark for text rendering (AlaskaUSAFederalCreditUnion -> spaced)."""
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", folder)        # camelCase -> camel Case
    s = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", " ", s)        # ABCd -> AB Cd
    return s.replace("_", " ").strip() or folder

HERE = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.join(HERE, "gen")
MAN = os.path.join(HERE, "manifests")
# system fonts for the font/text manipulations (fall back to PIL default if absent)
FONTS = [r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\times.ttf", r"C:\Windows\Fonts\comic.ttf",
         r"C:\Windows\Fonts\cour.ttf", r"C:\Windows\Fonts\verdana.ttf"]


def load_base():
    return list(csv.DictReader(open(os.path.join(MAN, "base.csv"))))


def box_of(r):
    return (float(r["x1"]), float(r["y1"]), float(r["x2"]), float(r["y2"]))


def decoy_logo(rows, i, by_folder):
    """A consistent, well-known decoy logo (PayPal; Facebook for the PayPal page itself)."""
    r = rows[i]
    src = by_folder.get("facebook" if r["folder"] == "paypal" else "paypal")
    if src is None:
        src = rows[(i + 37) % len(rows)]
    img = Image.open(src["png"]).convert("RGB")
    return img.crop(tuple(int(v) for v in box_of(src)))


def _load_scaled(png, box, max_width):
    """Load an image, cap its width (both detectors downscale internally), scale the box to match."""
    img = Image.open(png).convert("RGB")
    if max_width and img.width > max_width:
        s = max_width / img.width
        img = img.resize((max_width, max(1, round(img.height * s))), Image.LANCZOS)
        box = tuple(v * s for v in box)
    return img, box


def gen_variant(name, fn, kwargs, rows, limit, needs_brand, needs_decoy, by_folder, max_width):
    outdir = os.path.join(GEN, name)
    os.makedirs(outdir, exist_ok=True)
    want = len(rows[:limit] if limit else rows)
    done_imgs = len([f for f in os.listdir(outdir) if f.endswith(".png")])
    man_path = os.path.join(MAN, f"{name}.csv")
    if done_imgs >= want and os.path.exists(man_path):   # resume: variant already complete
        return done_imgs
    man = []
    for i, r in enumerate(rows[:limit] if limit else rows):
        img, box = _load_scaled(r["png"], box_of(r), max_width)
        kw = dict(kwargs)
        if "fonts" in fn.__code__.co_varnames:
            kw["fonts"] = FONTS
        if needs_brand:
            kw["brand"] = pretty(r["folder"])
        if needs_decoy:
            kw["other_logo"] = decoy_logo(rows, i, by_folder)  # pasted into the (scaled) box below
        try:
            out = fn(img, box, **kw)
        except Exception as e:
            print(f"  ! {name}/{r['folder']}: {e}")
            continue
        rel = f"{name}/{r['folder']}.png"
        out.convert("RGB").save(os.path.join(GEN, rel))
        html = os.path.relpath(os.path.join(os.path.dirname(r["png"].replace("/", os.sep)), "login.html"),
                               GEN).replace("\\", "/")
        man.append({"scr_path": rel, "brand": r["ref_brand"], "folder": r["folder"],
                    "squat_url": r["squat_url"], "benign_url": r["benign_url"], "html_path": html})
    # two manifests: squatted (phishing condition) and benign (domain-check baseline)
    for cond, urlcol in [("", "squat_url"), ("_benign", "benign_url")]:
        with open(os.path.join(MAN, f"{name}{cond}.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["scr_path", "domain", "brand", "html_path", "folder"])
            w.writeheader()
            for m in man:
                w.writerow({"scr_path": m["scr_path"], "domain": m[urlcol], "brand": m["brand"],
                            "html_path": m["html_path"], "folder": m["folder"]})
    return len(man)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma list of base names (e.g. elimination,rotate) to limit the run")
    ap.add_argument("--limit", type=int, help="first N brands only (smoke test)")
    ap.add_argument("--max_width", type=int, default=1920,
                    help="cap base width before manipulating (both detectors downscale internally); 0 = native")
    a = ap.parse_args()
    only = set(a.only.split(",")) if a.only else None
    rows = load_base()
    by_folder = {r["folder"]: r for r in rows}
    os.makedirs(GEN, exist_ok=True)

    variants = []  # (variant_name, fn, kwargs, needs_brand, needs_decoy)
    for name, (fn, kw, is_global, needs_brand, needs_decoy) in M.VISIBLE.items():
        if only and name not in only:
            continue
        variants.append((name, fn, kw, needs_brand, needs_decoy))
    for name, (fn, param, values, is_global, needs_brand) in M.SWEPT.items():
        if only and name not in only:
            continue
        for v in values:
            variants.append((f"{name}_{v}".replace(".", "p"), fn, {param: v}, needs_brand, False))

    total = 0
    for name, fn, kw, nb, nd in variants:
        n = gen_variant(name, fn, kw, rows, a.limit, nb, nd, by_folder, a.max_width)
        total += n
        print(f"{name:18s} {n} images")
    print(f"\n{len(variants)} variants, {total} images -> gen/, manifests/")


if __name__ == "__main__":
    main()
