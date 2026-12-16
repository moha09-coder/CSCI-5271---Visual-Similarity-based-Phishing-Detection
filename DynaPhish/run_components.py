"""Run PhishIntention (DynaPhish's offline core) and record EVERY component's output.

Upstream eval_phishintention.py is a short-circuiting cascade: it stops at the
first component that says "benign", so later components are never scored. For
component analysis we need every score for every page, so this runs
all components on all pages, imports the upstream functions unmodified, and
also replays the upstream cascade so its decision can be validated against the
authors' shipped results.

Components recorded per page:
  A  element detector     n_boxes, n_logo
  B  HTML CRP heuristic   html_crp           (1 = credential fields found)
  C  visual CRP classifier cls_crp_prob      (P[credential]), run even if B fired
  D  logo matcher          logo{k}_*         for the first K logo boxes (upstream only uses k=0)
  E  domain check          logo{k}_verdict   phish | own_domain | ignored_brand | no_match

Why offline == DynaPhish here: without Google APIs, DynaPhish reduces to running
PhishIntention when the logo's brand is already in the reference list and
returning benign otherwise, which PhishIntention already does. Its other
addition (title filter) needs a live fetch of 2021-23 phishing domains and is
not reproducible.

Run inside the WSL env built by setup_wsl.sh:
    python run_components.py --input_csv ... --input_folder ... --output_csv ... [--expand N|Y]
"""
import argparse
import csv
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PI_DIR = os.path.normpath(os.path.join(HERE, "..", "..", "PhishingEval", "code", "reproduce_phishintention"))
sys.path.insert(0, PI_DIR)

import pickle  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import tldextract  # noqa: E402
import torch  # noqa: E402
from PIL import Image  # noqa: E402

import eval_phishintention as pi  # noqa: E402  (upstream, unmodified)
from OCR_Siamese.inference import pred_siamese_OCR, siamese_inference_OCR  # noqa: E402

SIAMESE_TS = 0.83                      # paper / upstream threshold
IGNORED = {"GoDaddy", "Webmail Provider", "Government of the United Kingdom"}
K_LOGOS = 3                            # logo boxes scored per page (upstream: 1)


def _load_siamese_ocr(num_classes, weights_path, ocr_weights_path):
    """Load the siamese + OCR models WITHOUT embedding the targetlist (the ~45 min part).

    Replicates eval_phishintention.phishpedia_config_OCR lines 227-257 exactly, so the model is
    identical to the one that produced the cached embeddings.
    """
    from collections import OrderedDict
    from OCR_Siamese.demo import ocr_model_config
    from OCR_Siamese.models import KNOWN_MODELS
    device = "cuda" if torch.cuda.is_available() else "cpu"
    ocr_model = ocr_model_config(checkpoint=ocr_weights_path)
    model = KNOWN_MODELS["BiT-M-R50x1"](head_size=num_classes, zero_head=True)
    if weights_path:
        ckpt = torch.load(weights_path, map_location=device)
        del ckpt["model"]["additionalfc.conv_add.weight"]
        del ckpt["model"]["additionalfc.conv_add.bias"]
        model.load_state_dict(ckpt["model"], strict=False)
    weights = torch.load(weights_path, map_location=device)
    weights = weights["model"] if "model" in weights.keys() else weights
    nsd = OrderedDict()
    for k, v in weights.items():
        nsd[k.split("module.")[1] if k.startswith("module") else k] = v
    model.load_state_dict(nsd)
    model.to(device)
    model.eval()
    return model, ocr_model


def load_models(expand):
    m = os.path.join(PI_DIR, "models")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    _, ele_model = pi.element_config(rcnn_weights_path=os.path.join(m, "model_final.pth"),
                                     rcnn_cfg_path=os.path.join(PI_DIR, "AWL", "configs", "faster_rcnn_web.yaml"),
                                     device=device)
    cls_model = pi.credential_config(checkpoint=os.path.join(m, "BiT-M-R50x1V2_0.005.pth.tar"), model_type="mixed")
    weights, tl = ("bit_new.pth.tar", "expand277_new") if expand == "Y" else ("bit.pth.tar", "expand277")
    targetlist = os.path.normpath(os.path.join(PI_DIR, "..", "..", "data", "targetlist", tl))
    wpath, ocr_path = os.path.join(m, weights), os.path.join(m, "demo.pth.tar")
    # Embedding the 3064 reference logos over the /mnt filesystem takes ~45 min; cache it on local
    # disk so later runs start in seconds. First run (cache miss) runs the upstream path and saves.
    cache = os.path.join(os.path.expanduser("~"), ".cache", "pi_refs")
    os.makedirs(cache, exist_ok=True)
    fp = os.path.join(cache, f"{tl}__{weights}.npz")
    if os.path.exists(fp):
        pedia, ocr = _load_siamese_ocr(277, wpath, ocr_path)
        z = np.load(fp, allow_pickle=True)
        feats, files = z["feats"], z["files"]
        print(f"loaded cached reference embeddings from {fp}", flush=True)
    else:
        pedia, ocr, feats, files = pi.phishpedia_config_OCR(num_classes=277, weights_path=wpath,
                                                            ocr_weights_path=ocr_path, targetlist_path=targetlist)
        np.savez(fp, feats=feats, files=files)
        print(f"cached reference embeddings to {fp}", flush=True)
    with open(os.path.join(m, "domain_map.pkl"), "rb") as f:
        domain_map = pickle.load(f)
    print(f"device={device}  targetlist={tl}  reference logos={len(feats)}", flush=True)
    return dict(ele=ele_model, cls=cls_model, pedia=pedia, ocr=ocr, feats=feats, files=files, domain_map=domain_map)


def domain_verdict(target, matched_domain, domain):
    """Upstream phishpedia_classifier_OCR's domain logic, as a label."""
    if target is None:
        return "no_match"
    if domain not in matched_domain:
        return "ignored_brand" if target in IGNORED else "phish"
    return "own_domain"


def score_page(M, img_path, html_path, url):
    rec = {}
    domain = tldextract.extract(url).domain

    # A: element detector
    classes, boxes, _ = pi.element_recognition(img=img_path, model=M["ele"])
    if boxes is None or len(boxes) == 0:
        classes, boxes = np.zeros(0), np.zeros((0, 4))
    else:
        classes, boxes = classes.cpu().numpy(), boxes.cpu().numpy()
    logo_boxes = boxes[classes == 0]
    rec.update(n_boxes=len(boxes), n_logo=len(logo_boxes))

    # B: HTML heuristic (upstream: 0 = CRP, 1 = non-CRP)
    html_pred = pi.html_heuristic(html_path)
    rec["html_crp"] = int(html_pred == 0)

    # C: visual CRP classifier (needs at least one box for its layout channels)
    cls_pred, cls_prob = None, None
    if len(boxes):
        cls_pred, conf, _ = pi.credential_classifier_mixed_al(img=img_path, coords=boxes, types=classes, model=M["cls"])
        cls_prob = float(conf[0][0])            # P(credential)
    rec.update(cls_crp=None if cls_pred is None else int(cls_pred == 0), cls_crp_prob=cls_prob)

    # D + E: logo matcher and domain check on the first K logo boxes
    for k in range(K_LOGOS):
        p = f"logo{k}_"
        if k >= len(logo_boxes):
            rec.update({p + "brand": None, p + "sim": None, p + "top1_brand": None, p + "top1_sim": None,
                        p + "verdict": None})
            continue
        bbox = [float(v) for v in logo_boxes[k]]
        target, matched_domain, sim = siamese_inference_OCR(M["pedia"], M["ocr"], M["domain_map"], M["feats"],
                                                            M["files"], img_path, bbox, t_s=SIAMESE_TS)
        target = pi.brand_converter(target) if target is not None else None
        # raw nearest reference logo, before the top-3 / aspect-ratio rules
        crop = Image.open(img_path).crop(bbox)
        raw = M["feats"] @ pred_siamese_OCR(crop, M["pedia"], M["ocr"])
        top = int(np.argmax(raw))
        rec.update({
            p + "brand": target,
            p + "sim": None if sim is None else float(sim),
            p + "top1_brand": pi.brand_converter(os.path.basename(os.path.dirname(M["files"][top]))),
            p + "top1_sim": float(raw[top]),
            p + "verdict": domain_verdict(target, matched_domain or [], domain),
        })

    # Replay the upstream cascade (first logo only) for validation
    is_crp = rec["html_crp"] == 1 or rec["cls_crp"] == 1
    pi_target = rec["logo0_brand"] if rec.get("logo0_verdict") == "phish" else None
    rec["pi_phish"] = int(len(boxes) > 0 and is_crp and pi_target is not None)
    rec["pi_brand"] = pi_target if rec["pi_phish"] else None
    # same cascade with the domain check disabled (what an empty parsed domain does)
    nodom = rec["logo0_brand"] if rec.get("logo0_verdict") in ("phish", "own_domain") else None
    rec["pi_phish_nodomain"] = int(len(boxes) > 0 and is_crp and nodom is not None)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input_csv", required=True)
    ap.add_argument("--input_folder", required=True)
    ap.add_argument("--output_csv", required=True)
    ap.add_argument("--expand", default="N", choices=["N", "Y"], help="N=expand277 (Rbase, Table 3), Y=expand277_new")
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()

    M = load_models(a.expand)
    df = pd.read_csv(a.input_csv)
    if a.limit:
        df = df.head(a.limit)

    done = set()
    if os.path.exists(a.output_csv):                    # resume
        done = set(pd.read_csv(a.output_csv)["scr_path"])
    os.makedirs(os.path.dirname(os.path.abspath(a.output_csv)), exist_ok=True)
    f = open(a.output_csv, "a", newline="", encoding="utf-8")
    writer = None

    t0 = time.time()
    todo = df[~df["scr_path"].isin(done)]
    print(f"{len(df)} pages, {len(done)} already done, {len(todo)} to run", flush=True)
    for n, (_, row) in enumerate(todo.iterrows(), 1):
        img = os.path.join(a.input_folder, row["scr_path"])
        # html_path column (robustness manifests) points at the real login HTML; else derive from png
        if "html_path" in row and isinstance(row["html_path"], str) and row["html_path"]:
            html = os.path.join(a.input_folder, row["html_path"])
        else:
            html = img.replace(".png", ".html")
        t = time.time()
        try:
            rec = score_page(M, img, html, row["domain"])
            err = ""
        except Exception as e:
            rec, err = {}, f"{type(e).__name__}: {e}"
            print(f"ERROR {row['scr_path']}: {err}", flush=True)
        out = {"scr_path": row["scr_path"], "domain": row["domain"], "true_brand": row["brand"],
               **rec, "seconds": round(time.time() - t, 3), "error": err}
        if writer is None:
            cols = list(out.keys()) if rec else None
            if cols is None:
                continue
            writer = csv.DictWriter(f, fieldnames=cols)
            if not done:
                writer.writeheader()
        writer.writerow({k: out.get(k) for k in writer.fieldnames})
        f.flush()
        if n % 100 == 0 or n == len(todo):
            el = time.time() - t0
            print(f"  {n}/{len(todo)}  {el:.0f}s elapsed, ~{el / n * (len(todo) - n):.0f}s left", flush=True)
    f.close()
    print(f"done in {time.time() - t0:.0f}s -> {a.output_csv}")


if __name__ == "__main__":
    main()
