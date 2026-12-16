"""Realistic, human-invisible logo manipulations (v2), grounded in REALISTIC_RESEARCH.md.

Governing rule (LogoMorph): preserve the brand's perceived identity to a human - keep spelling, colour
and position - while changing enough to evade the detector. These replace a wordmark with the same
text in a different font/style/colour, substitute confusable Unicode, or swap in a different *official*
logo of the same brand. No degradation (blur/pixelation/large rotation) - those alert users.

Each function is f(img, box, **kw) -> new image, like manip_lib. We reuse helpers from manip_lib.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from manip_lib import _box_bg_color, _crop, _fill_box, _paste_box, elimination

FONTS_DIR = r"C:\Windows\Fonts"
# realistic wordmark fonts (no novelty faces); regular weights for the font sweep
REALISTIC_FONTS = ["arial.ttf", "calibri.ttf", "cambria.ttc", "candara.ttf", "corbel.ttf",
                   "constan.ttf", "georgia.ttf", "segoeui.ttf", "tahoma.ttf", "times.ttf",
                   "trebuc.ttf", "verdana.ttf", "framd.ttf", "gadugi.ttf", "micross.ttf", "l_10646.ttf"]
BOLD_FONT, ITALIC_FONT = "arialbd.ttf", "ariali.ttf"

# Unicode confusables (UTS#39): Latin -> visually identical glyph from another script
CONFUSABLES = {"a": "\u0430", "c": "\u0441", "e": "\u0435", "i": "\u0456", "j": "\u0458",
               "o": "\u043E", "p": "\u0440", "s": "\u0455", "x": "\u0445", "y": "\u0443",
               "A": "\u0410", "B": "\u0412", "C": "\u0421", "E": "\u0415", "H": "\u041D",
               "K": "\u041A", "M": "\u041C", "O": "\u041E", "P": "\u0420", "T": "\u0422",
               "X": "\u0425", "y": "\u0443", "n": "\u03B7"}


def _font_path(name):
    import os
    p = os.path.join(FONTS_DIR, name)
    return p if os.path.exists(p) else None


def _logo_fg_color(img, box):
    """Dominant non-background colour inside the logo box = the wordmark's ink colour (LogoMorph keeps it)."""
    bg = np.array(_box_bg_color(img, box))
    arr = np.asarray(_crop(img, box).convert("RGB")).reshape(-1, 3)
    far = arr[np.abs(arr.astype(int) - bg).sum(1) > 90]  # pixels unlike the background
    if len(far) < 5:
        return (20, 20, 20)
    # darkest cluster (ink tends to be the strong colour); use median of the farthest third
    d = np.abs(far.astype(int) - bg).sum(1)
    pick = far[d >= np.percentile(d, 66)]
    return tuple(int(c) for c in np.median(pick, axis=0))


def _render_wordmark(img, box, text, font_name, color=None, spacing=0, size_scale=0.72):
    """Render `text` filling the logo box, preserving the original ink colour and background."""
    x1, y1, x2, y2 = [int(round(v)) for v in box]
    bw, bh = x2 - x1, y2 - y1
    bg = _box_bg_color(img, box)
    fg = color or _logo_fg_color(img, box)
    out = _fill_box(img, box, bg)
    d = ImageDraw.Draw(out)
    size = max(8, int(bh * size_scale))
    fp = _font_path(font_name) or _font_path("arial.ttf")

    def _fit(sz):
        f = ImageFont.truetype(fp, sz) if fp else ImageFont.load_default()
        w = sum(d.textlength(ch, font=f) + spacing for ch in text)
        return f, w
    font, w = _fit(size)
    for _ in range(14):
        if w <= bw * 0.98 or size <= 8:
            break
        size = int(size * 0.9)
        font, w = _fit(size)
    # draw char by char to control spacing
    cx = x1 + max(0, (bw - w) / 2)
    cy = (y1 + y2) / 2 - size / 2
    for ch in text:
        d.text((cx, cy), ch, font=font, fill=fg)
        cx += d.textlength(ch, font=font) + spacing
    return out


# ---- text-wordmark attacks ----

def font_replace(img, box, brand, font_name="calibri.ttf"):
    return _render_wordmark(img, box, brand, font_name)


def case_variant(img, box, brand, mode="upper", font_name="arial.ttf"):
    text = {"upper": brand.upper(), "lower": brand.lower(), "title": brand.title()}[mode]
    return _render_wordmark(img, box, text, font_name)


def bold(img, box, brand):
    return _render_wordmark(img, box, brand, BOLD_FONT)


def italic(img, box, brand):
    return _render_wordmark(img, box, brand, ITALIC_FONT)


def letterspacing(img, box, brand, spacing=6, font_name="arial.ttf"):
    return _render_wordmark(img, box, brand, brand, font_name=font_name, spacing=spacing) \
        if False else _render_wordmark(img, box, brand, font_name, spacing=spacing)


def homoglyph(img, box, brand, font_name="arial.ttf"):
    swapped = "".join(CONFUSABLES.get(ch, ch) for ch in brand)
    return _render_wordmark(img, box, swapped, font_name)


def recolor_palette(img, box, brand=None, hue_deg=140):
    """Recolour the logo region to another plausible solid brand colour, keeping the shape/text.

    Works for both wordmark and image logos: rotate hue of the ink pixels only (background untouched),
    which looks like an intentional brand-colour variant, not damage.
    """
    x1, y1, x2, y2 = [int(round(v)) for v in box]
    bg = np.array(_box_bg_color(img, box))
    logo = _crop(img, box).convert("RGB")
    arr = np.asarray(logo).astype(int)
    ink = np.abs(arr - bg).sum(2) > 90
    hsv = np.asarray(logo.convert("HSV")).astype(int)
    hsv[..., 0] = np.where(ink, (hsv[..., 0] + int(hue_deg / 360 * 255)) % 256, hsv[..., 0])
    recol = Image.fromarray(hsv.astype("uint8"), "HSV").convert("RGB")
    return _paste_box(img, recol, box)


# ---- image / general attacks ----

def samebrand_variant(img, box, variant_logo):
    """Replace with a DIFFERENT official logo of the SAME brand (realistic outdated/variant)."""
    base = elimination(img, box)
    return _paste_box(base, variant_logo.convert("RGB"), box)


def trustbadge(img, box, brand=None):
    """Add a small padlock + 'Secure' badge just right of the logo (a real trust cue, not a competitor)."""
    x1, y1, x2, y2 = [int(round(v)) for v in box]
    bh = y2 - y1
    out = img.copy()
    d = ImageDraw.Draw(out)
    bx = min(img.width - bh * 3, x2 + max(6, bh // 3))
    by = y1
    s = int(bh * 0.6)
    # padlock: shackle + body
    d.rounded_rectangle([bx, by + s // 2, bx + s, by + s + s // 3], radius=3, fill=(40, 160, 70))
    d.arc([bx + s // 5, by, bx + s - s // 5, by + s], 180, 360, fill=(40, 160, 70), width=max(2, s // 8))
    fp = _font_path("arial.ttf")
    font = ImageFont.truetype(fp, max(10, int(bh * 0.4))) if fp else ImageFont.load_default()
    d.text((bx + s + 4, by + s // 4), "Secure", font=font, fill=(40, 160, 70))
    return out


def logo_addtext(img, box, brand=None, text="Official Login"):
    x1, y1, x2, y2 = [int(round(v)) for v in box]
    out = img.copy()
    d = ImageDraw.Draw(out)
    fp = _font_path("arial.ttf")
    size = max(9, int((y2 - y1) * 0.45))
    font = ImageFont.truetype(fp, size) if fp else ImageFont.load_default()
    d.text((x1, min(img.height - size - 1, y2 + 2)), text, font=font, fill=_logo_fg_color(img, box))
    return out


# ---- combos (what careful phishers stack) ----

def font_case(img, box, brand, font_name="georgia.ttf", mode="upper"):
    text = {"upper": brand.upper(), "lower": brand.lower(), "title": brand.title()}[mode]
    return _render_wordmark(img, box, text, font_name)


def font_spacing(img, box, brand, font_name="verdana.ttf", spacing=5):
    return _render_wordmark(img, box, brand, font_name, spacing=spacing)


def homoglyph_font(img, box, brand, font_name="georgia.ttf"):
    swapped = "".join(CONFUSABLES.get(ch, ch) for ch in brand)
    return _render_wordmark(img, box, swapped, font_name)


# registry for generation. kind: 'brand' needs pretty brand name; 'variant' needs same-brand logo;
# 'plain' needs neither. SWEEP entries expand over values.
SINGLE = {
    # name: (fn, kwargs, kind)
    "v2_bold": (bold, {}, "brand"),
    "v2_italic": (italic, {}, "brand"),
    "v2_letterspacing": (letterspacing, {}, "brand"),
    "v2_homoglyph": (homoglyph, {}, "brand"),
    "v2_trustbadge": (trustbadge, {}, "plain"),
    "v2_logo_addtext": (logo_addtext, {}, "plain"),
    "v2_samebrand_variant": (samebrand_variant, {}, "variant"),
    "v2_font_case": (font_case, {}, "brand"),
    "v2_font_spacing": (font_spacing, {}, "brand"),
    "v2_homoglyph_font": (homoglyph_font, {}, "brand"),
}
SWEEP = {
    # name: (fn, param, values, kind)
    "v2_font": (font_replace, "font_name", ["calibri.ttf", "georgia.ttf", "verdana.ttf", "trebuc.ttf",
                                            "constan.ttf", "corbel.ttf", "tahoma.ttf", "framd.ttf"], "brand"),
    "v2_case": (case_variant, "mode", ["upper", "lower", "title"], "brand"),
    "v2_recolor": (recolor_palette, "hue_deg", [60, 140, 220], "plain"),
}
