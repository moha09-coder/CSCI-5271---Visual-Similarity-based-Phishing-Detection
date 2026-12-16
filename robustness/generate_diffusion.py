"""LogoMorph-style image-logo variants via Stable Diffusion img2img (run in the WSL `sddiff` env).

For icon/image logos there is no font to swap, so LogoMorph uses a diffusion model to produce a variant
that looks different pixel-wise but keeps the logo's style/semantics (so a human still recognizes the
brand). We approximate their trained model with a pretrained img2img model (SD-Turbo) at low strength:
the crop is regenerated keeping overall shape and colour. We do NOT train against the detector, so this
is a conservative lower bound on the attack (a trained model like LogoMorph's would be stronger).

    python generate_diffusion.py --strength 0.45 --name v3_diffusion [--limit 5]
"""
import argparse
import csv
import os

import torch
from diffusers import AutoPipelineForImage2Image
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.join(HERE, "gen")
MAN = os.path.join(HERE, "manifests")


def load_scaled(png, box, max_width=1920):
    img = Image.open(png).convert("RGB")
    if img.width > max_width:
        s = max_width / img.width
        img = img.resize((max_width, max(1, round(img.height * s))), Image.LANCZOS)
        box = tuple(v * s for v in box)
    return img, box


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strength", type=float, default=0.45)
    ap.add_argument("--steps", type=int, default=4)
    ap.add_argument("--name", default="v3_diffusion")
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()

    pipe = AutoPipelineForImage2Image.from_pretrained("stabilityai/sd-turbo", torch_dtype=torch.float16)
    pipe = pipe.to("cuda")
    pipe.set_progress_bar_config(disable=True)
    gen = torch.Generator("cuda").manual_seed(0)

    rows = list(csv.DictReader(open(os.path.join(MAN, "base.csv"))))
    if a.limit:
        rows = rows[:a.limit]
    outdir = os.path.join(GEN, a.name)
    os.makedirs(outdir, exist_ok=True)
    man = []
    for i, r in enumerate(rows):
        img, box = load_scaled(r["png"], (float(r["x1"]), float(r["y1"]), float(r["x2"]), float(r["y2"])))
        x1, y1, x2, y2 = [int(round(v)) for v in box]
        crop = img.crop((x1, y1, x2, y2))
        # SD works at 512; upscale the small logo crop, regenerate, downscale back
        side = 512
        up = crop.resize((side, side), Image.LANCZOS)
        out = pipe(prompt="a clean company brand logo, flat, centered, white background",
                   image=up, strength=a.strength, guidance_scale=0.0,
                   num_inference_steps=a.steps, generator=gen).images[0]
        variant = out.resize((x2 - x1, y2 - y1), Image.LANCZOS)
        comp = img.copy()
        comp.paste(variant, (x1, y1))
        rel = f"{a.name}/{r['folder']}.png"
        comp.save(os.path.join(GEN, rel))
        html = os.path.relpath(os.path.join(os.path.dirname(r["png"].replace("/", os.sep)), "login.html"), GEN).replace("\\", "/")
        man.append({"scr_path": rel, "domain": r["squat_url"], "brand": r["ref_brand"],
                    "html_path": html, "folder": r["folder"]})
        if (i + 1) % 20 == 0:
            print(f"  {i + 1}/{len(rows)}", flush=True)
    with open(os.path.join(MAN, f"{a.name}.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["scr_path", "domain", "brand", "html_path", "folder"])
        w.writeheader()
        w.writerows(man)
    print(f"{a.name}: {len(man)} images -> gen/{a.name}/")


if __name__ == "__main__":
    main()
