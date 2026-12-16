"""Logo/screenshot manipulations for the robustness study (PIL + numpy only).

Every visible manipulation is a function f(img, box) -> new image, where `img` is the full
screenshot (PIL RGB) and `box` is the logo bounding box (x1, y1, x2, y2) in pixels. "Global"
manipulations (blur, noise, jpeg, downscale) ignore the box and hit the whole screenshot, matching
how the paper applies them. Adversarial perturbations (FGSM/PGD) are generated separately in WSL
against PhishIntention's siamese net; they are not here.

Design notes / faithfulness to the paper (Table 14):
- elimination/omission/reposition fill the vacated area with the median color of a thin border just
  outside the logo box (approximates "surrounding background color").
- rotation fills the created corners with that same background color.
- integration/replacement paste a second brand's logo; the caller supplies it.
Each function is deterministic given its args and a seed, so the dataset is reproducible.
"""
from __future__ import annotations

import io
import math

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps


# ---------- helpers ----------

def _box_bg_color(img: Image.Image, box, pad: int = 6):
    """Median RGB of a thin frame just outside the logo box = 'surrounding background'."""
    x1, y1, x2, y2 = [int(round(v)) for v in box]
    W, H = img.size
    ox1, oy1, ox2, oy2 = max(0, x1 - pad), max(0, y1 - pad), min(W, x2 + pad), min(H, y2 + pad)
    frame = np.asarray(img.crop((ox1, oy1, ox2, oy2)).convert("RGB"))
    inner_x1, inner_y1 = x1 - ox1, y1 - oy1
    inner_x2, inner_y2 = x2 - ox1, y2 - oy1
    mask = np.ones(frame.shape[:2], bool)
    mask[max(0, inner_y1):max(0, inner_y2), max(0, inner_x1):max(0, inner_x2)] = False
    px = frame[mask]
    if len(px) == 0:
        return (255, 255, 255)
    return tuple(int(c) for c in np.median(px, axis=0))


def _crop(img, box):
    return img.crop(tuple(int(round(v)) for v in box))


def _paste_box(img, patch, box):
    out = img.copy()
    x1, y1, x2, y2 = [int(round(v)) for v in box]
    patch = patch.resize((x2 - x1, y2 - y1))
    out.paste(patch, (x1, y1))
    return out


def _fill_box(img, box, color):
    out = img.copy()
    d = ImageDraw.Draw(out)
    d.rectangle([int(round(v)) for v in box], fill=color)
    return out


# ---------- A. presence ----------

def original(img, box):
    return img.copy()


def elimination(img, box):
    """Remove the whole logo, fill with background color."""
    return _fill_box(img, box, _box_bg_color(img, box))


def omission_icon(img, box):
    """Keep the icon (left ~40% of the box), erase the text part (right)."""
    x1, y1, x2, y2 = box
    split = x1 + 0.4 * (x2 - x1)
    return _fill_box(img, (split, y1, x2, y2), _box_bg_color(img, box))


def omission_text(img, box):
    """Keep the text (right ~60%), erase the icon part (left)."""
    x1, y1, x2, y2 = box
    split = x1 + 0.4 * (x2 - x1)
    return _fill_box(img, (x1, y1, split, y2), _box_bg_color(img, box))


# ---------- B. color ----------

def hue_shift(img, box, deg=90):
    logo = _crop(img, box).convert("RGB")
    hsv = np.asarray(logo.convert("HSV")).astype(int)
    hsv[..., 0] = (hsv[..., 0] + int(deg / 360 * 255)) % 256
    shifted = Image.fromarray(hsv.astype("uint8"), "HSV").convert("RGB")
    return _paste_box(img, shifted, box)


def invert(img, box):
    return _paste_box(img, ImageOps.invert(_crop(img, box).convert("RGB")), box)


def grayscale(img, box):
    return _paste_box(img, _crop(img, box).convert("L").convert("RGB"), box)


# ---------- C. geometry ----------

def rotate(img, box, deg=15):
    logo = _crop(img, box).convert("RGB")
    bg = _box_bg_color(img, box)
    rot = logo.rotate(deg, expand=False, fillcolor=bg, resample=Image.BICUBIC)
    return _paste_box(img, rot, box)


def flip(img, box, direction="horizontal"):
    logo = _crop(img, box).convert("RGB")
    t = Image.FLIP_LEFT_RIGHT if direction == "horizontal" else Image.FLIP_TOP_BOTTOM
    return _paste_box(img, logo.transpose(t), box)


def scale(img, box, factor=1.3):
    """Scale the logo about its center, clipped to the screenshot (background fill behind)."""
    x1, y1, x2, y2 = [int(round(v)) for v in box]
    bw, bh = x2 - x1, y2 - y1
    base = elimination(img, box)  # clear old logo first
    logo = _crop(img, box).convert("RGB").resize((max(1, int(bw * factor)), max(1, int(bh * factor))))
    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
    out = base.copy()
    out.paste(logo, (cx - logo.width // 2, cy - logo.height // 2))
    return out


def resize_ratio(img, box, ratio=1.6):
    """Distort aspect ratio: width stays, height *= ratio (or inverse)."""
    x1, y1, x2, y2 = [int(round(v)) for v in box]
    bw, bh = x2 - x1, y2 - y1
    base = elimination(img, box)
    logo = _crop(img, box).convert("RGB").resize((bw, max(1, int(bh * ratio))))
    out = base.copy()
    out.paste(logo, (x1, (y1 + y2) // 2 - logo.height // 2))
    return out


def reposition(img, box, dx_frac=0.0, dy_frac=1.2):
    """Move the logo elsewhere (default: down by ~1.2 of its height), clear original spot."""
    x1, y1, x2, y2 = [int(round(v)) for v in box]
    bw, bh = x2 - x1, y2 - y1
    logo = _crop(img, box).convert("RGB")
    base = elimination(img, box)
    nx = int(round(x1 + dx_frac * bw))
    ny = int(round(y1 + dy_frac * bh))
    nx = max(0, min(img.width - bw, nx))
    ny = max(0, min(img.height - bh, ny))
    out = base.copy()
    out.paste(logo, (nx, ny))
    return out


# ---------- D. text ----------

def _find_font(size, fonts=None, idx=0):
    for p in (fonts or [])[idx:idx + 1]:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    for name in ["arial.ttf", "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"]:
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            pass
    return ImageFont.load_default()


def case_convert(img, box, brand, mode="upper", fonts=None):
    """Erase logo, render the brand name in the chosen case."""
    text = {"upper": brand.upper(), "lower": brand.lower(), "title": brand.title()}[mode]
    return _render_text_in_box(img, box, text, fonts=fonts)


def font_replace(img, box, brand, font_idx=0, fonts=None):
    return _render_text_in_box(img, box, brand, fonts=fonts, font_idx=font_idx)


def text_as_logo(img, box, brand, fonts=None):
    return _render_text_in_box(img, box, brand, fonts=fonts)


def _render_text_in_box(img, box, text, fonts=None, font_idx=0):
    x1, y1, x2, y2 = [int(round(v)) for v in box]
    bw, bh = x2 - x1, y2 - y1
    bg = _box_bg_color(img, box)
    out = _fill_box(img, box, bg)
    d = ImageDraw.Draw(out)
    size = max(8, int(bh * 0.7))
    font = _find_font(size, fonts, font_idx)
    # shrink to fit width
    for _ in range(12):
        w = d.textlength(text, font=font)
        if w <= bw * 0.95 or size <= 8:
            break
        size = int(size * 0.9)
        font = _find_font(size, fonts, font_idx)
    # dark text on light bg, else white
    lum = 0.299 * bg[0] + 0.587 * bg[1] + 0.114 * bg[2]
    fill = (20, 20, 20) if lum > 128 else (235, 235, 235)
    d.text((x1 + 2, (y1 + y2) // 2 - size // 2), text, font=font, fill=fill)
    return out


def add_text(img, box, text="Secure Login", fonts=None):
    """Add text just below the logo without touching it."""
    x1, y1, x2, y2 = [int(round(v)) for v in box]
    out = img.copy()
    d = ImageDraw.Draw(out)
    size = max(8, int((y2 - y1) * 0.5))
    font = _find_font(size, fonts)
    d.text((x1, min(img.height - size - 1, y2 + 2)), text, font=font, fill=(200, 0, 0))
    return out


# ---------- E. quality (global) ----------

def blur(img, box, kernel=9):
    return img.filter(ImageFilter.GaussianBlur(radius=max(1, kernel / 3)))


def downscale(img, box, factor=0.25):
    W, H = img.size
    small = img.resize((max(1, int(W * factor)), max(1, int(H * factor))), Image.BILINEAR)
    return small.resize((W, H), Image.BILINEAR)


def jpeg(img, box, quality=30):
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=quality)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def noise(img, box, sigma=15, seed=0):
    rng = np.random.default_rng(seed)
    arr = np.asarray(img.convert("RGB")).astype(np.int16)
    arr = arr + rng.normal(0, sigma, arr.shape).astype(np.int16)
    return Image.fromarray(np.clip(arr, 0, 255).astype("uint8"), "RGB")


# ---------- F. substitution ----------

def replace_logo(img, box, other_logo):
    """Replace the logo region with another brand's logo (caller supplies PIL image)."""
    base = elimination(img, box)
    return _paste_box(base, other_logo.convert("RGB"), box)


def integration(img, box, other_logo, where="beside"):
    """Add a decoy second logo next to the original (both visible)."""
    x1, y1, x2, y2 = [int(round(v)) for v in box]
    bw, bh = x2 - x1, y2 - y1
    out = img.copy()
    patch = other_logo.convert("RGB").resize((bw, bh))
    if where == "beside":
        nx, ny = min(img.width - bw, x2 + 4), y1
    else:  # above
        nx, ny = x1, max(0, y1 - bh - 4)
    out.paste(patch, (nx, ny))
    return out


# registry: name -> (function, default kwargs, is_global, needs_brand, needs_other_logo)
VISIBLE = {
    "original": (original, {}, False, False, False),
    "elimination": (elimination, {}, False, False, False),
    "omission_icon": (omission_icon, {}, False, False, False),
    "omission_text": (omission_text, {}, False, False, False),
    "invert": (invert, {}, False, False, False),
    "grayscale": (grayscale, {}, False, False, False),
    "flip_h": (flip, {"direction": "horizontal"}, False, False, False),
    "flip_v": (flip, {"direction": "vertical"}, False, False, False),
    "reposition": (reposition, {}, False, False, False),
    "add_text": (add_text, {}, False, False, False),
    "text_as_logo": (text_as_logo, {}, False, True, False),
    "case_upper": (case_convert, {"mode": "upper"}, False, True, False),
    "case_lower": (case_convert, {"mode": "lower"}, False, True, False),
    "replace_logo": (replace_logo, {}, False, False, True),
    "integration": (integration, {}, False, False, True),
}
# swept manipulations: name -> (function, param_name, [values], is_global, needs_brand)
SWEPT = {
    "hue": (hue_shift, "deg", [30, 90, 180], False, False),
    "rotate": (rotate, "deg", [1, 5, 15, 30, 45], False, False),
    "scale": (scale, "factor", [1.1, 1.3, 1.5], False, False),
    "resize": (resize_ratio, "ratio", [0.6, 1.6], False, False),
    "blur": (blur, "kernel", [3, 5, 9, 15], True, False),
    "downscale": (downscale, "factor", [0.5, 0.25, 0.125], True, False),
    "jpeg": (jpeg, "quality", [90, 70, 50, 30, 10], True, False),
    "noise": (noise, "sigma", [5, 15, 30], True, False),
    "font": (font_replace, "font_idx", [0, 1, 2], False, True),
}
