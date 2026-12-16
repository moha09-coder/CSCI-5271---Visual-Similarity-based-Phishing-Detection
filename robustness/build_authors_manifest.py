"""Build manifests for the authors' released manipulated datasets (visible_dataset2, perturbated).

Each manipulated screenshot is keyed by brand folder name (e.g. apple, AlaskaUSAFederalCreditUnion).
We reuse brand_map.csv (folder -> reference brand) and crawl_benign (login.html, login.txt URL ->
squatted) so the detectors see the same brand/URL/HTML context as our own generated set. Output
manifests go in manifests/authors/<variant>.csv in the standard runner format.

    python build_authors_manifest.py            # all available author variants
"""
import csv
import glob
import os
import re

import tldextract

VIS_NAMES = {"00": "elim", "01": "color", "02": "scaling", "03": "rotation", "04": "integration",
             "05": "location", "06": "flip", "07": "replace", "08": "blur", "09": "resize",
             "10": "omission", "11": "case", "12": "font"}


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(HERE, "..", "..", "PhishingEval", "data"))
BENIGN = os.path.join(DATA, "crawl_benign")
VIS = os.path.join(DATA, "visible_dataset2")
PERT = os.path.join(DATA, "perturbated_dataset")
GEN = os.path.join(HERE, "gen")      # author images are hardlinked under gen/<variant>/ like our own
OUT = os.path.join(HERE, "manifests")  # manifests sit beside our generated ones so combine picks them up


def squat(url):
    ext = tldextract.extract(url)
    return f"https://www.{ext.domain}-login.{ext.suffix or 'com'}/" if ext.domain else url


def load_ctx():
    bmap = {r["folder"]: r["ref_brand"] for r in csv.DictReader(open(os.path.join(HERE, "manifests", "brand_map.csv")))}
    ctx = {}
    for folder in os.listdir(BENIGN):
        fp = os.path.join(BENIGN, folder)
        if not os.path.isdir(fp):
            continue
        url = ""
        if os.path.exists(os.path.join(fp, "login.txt")):
            url = open(os.path.join(fp, "login.txt")).read().strip().splitlines()[0]
        # html path is given relative to GEN (the runner's input_folder), like our generated manifests
        ctx[folder] = {"brand": bmap.get(folder, ""), "squat": squat(url),
                       "html": os.path.relpath(os.path.join(fp, "login.html"), GEN).replace("\\", "/")}
    return ctx


def link_into_gen(variant, folder, src):
    """Hardlink (copy fallback) the author image to gen/<variant>/<folder>.png; return relative scr_path."""
    import shutil
    d = os.path.join(GEN, variant)
    os.makedirs(d, exist_ok=True)
    dst = os.path.join(d, f"{folder}.png")
    if not os.path.exists(dst):
        try:
            os.link(src, dst)
        except Exception:
            shutil.copyfile(src, dst)
    return f"{variant}/{folder}.png"


def folder_from(path, strip_suffixes):
    base = os.path.basename(path)
    name = os.path.splitext(base)[0]
    for s in strip_suffixes:
        if name.endswith(s):
            name = name[: -len(s)]
    return name


def write_manifest(variant, pairs, ctx):
    """pairs: list of (folder, abs_png_path). Hardlinks images into gen/<variant>/, writes manifest."""
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for folder, png in pairs:
        c = ctx.get(folder)
        if not c:
            continue
        rel = link_into_gen(variant, folder, png)
        rows.append({"scr_path": rel, "domain": c["squat"], "brand": c["brand"],
                     "html_path": c["html"], "folder": folder})
    with open(os.path.join(OUT, f"{variant}.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["scr_path", "domain", "brand", "html_path", "folder"])
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def main():
    ctx = load_ctx()
    total = 0

    # perturbated_dataset
    if os.path.isdir(PERT):
        for sub, suffixes in [("white_box_attack/clean", []), ("white_box_attack/fgm_screenshot", []),
                              ("white_box_attack/pgd_screenshot", []), ("white_box_attack/cw_screenshot", [])]:
            d = os.path.join(PERT, sub)
            if not os.path.isdir(d):
                continue
            pairs = [(folder_from(p, suffixes), p) for p in glob.glob(os.path.join(d, "*.png"))]
            name = "authors_" + sub.split("/")[-1].replace("_screenshot", "")
            n = write_manifest(name, pairs, ctx)
            total += n
            print(f"{name:26s} {n}")
        for attack in ["vit", "swin"]:
            pairs = []
            for folder in os.listdir(os.path.join(PERT, attack)):
                png = os.path.join(PERT, attack, folder, f"screenshot_{attack}.png")
                if os.path.exists(png):
                    pairs.append((folder, png))
            n = write_manifest(f"authors_{attack}", pairs, ctx)
            total += n
            print(f"authors_{attack:18s} {n}")
        srnet = os.path.join(PERT, "srnet", "text_screenshot")
        if os.path.isdir(srnet):
            pairs = [(folder_from(p, ["_srnet"]), p) for p in glob.glob(os.path.join(srnet, "*.png"))
                     if "crop" not in os.path.basename(p)]
            n = write_manifest("authors_srnet", pairs, ctx)
            total += n
            print(f"authors_srnet              {n}")

    # visible_dataset2: brand_<folder>/<NN>/<...>.png ; one representative (middle) per (brand, NN)
    if os.path.isdir(VIS):
        ctx_norm = {norm(k): k for k in ctx}  # match visible brand folder to a crawl_benign folder
        per_variant = {nn: [] for nn in VIS_NAMES}
        for bdir in sorted(os.listdir(VIS)):
            if not bdir.startswith("brand_"):
                continue
            folder_key = ctx_norm.get(norm(bdir[len("brand_"):]))
            if not folder_key:
                continue
            for nn, label in VIS_NAMES.items():
                sub = os.path.join(VIS, bdir, nn)
                if not os.path.isdir(sub):
                    continue
                imgs = sorted(p for p in glob.glob(os.path.join(sub, "*.png"))
                              if "crop" not in os.path.basename(p).lower())
                if imgs:
                    per_variant[nn].append((folder_key, imgs[len(imgs) // 2]))  # middle param = representative
        for nn, label in VIS_NAMES.items():
            n = write_manifest(f"authors_vis{nn}_{label}", per_variant[nn], ctx)
            total += n
            print(f"authors_vis{nn}_{label:12s} {n}")

    print(f"\ntotal authors' images: {total} -> manifests/authors/")


if __name__ == "__main__":
    main()
