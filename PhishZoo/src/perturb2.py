"""Novel attack patterns NOT evaluated on these models in the PhishingEval paper (Ji et al., 2025).
The paper manipulated the cropped logo (color/rotate/flip/scale/blur/eliminate/reposition/omit/font/
case/integration/replacement) with <=2 combined, plus logo perturbations and real-domain typosquatting.
These go beyond that: whole-page geometry, 3+ combined, overlays/popups (their L5/L15/L16/P1-P4/O1-O3
taxonomy rows that were never run), structural logo tricks, and brand-name-on-foreign-TLD URLs."""
import cv2 as cv, numpy as np

def _bg(p):
    c = np.median(np.concatenate([p[0], p[-1], p[:, 0], p[:, -1]]), axis=0)
    return c.astype(np.uint8)

def _patch(img, box, fn):
    out = img.copy(); x1, y1, x2, y2 = [int(v) for v in box]
    x1, y1 = max(0, x1), max(0, y1); x2, y2 = min(img.shape[1], x2), min(img.shape[0], y2)
    if x2 - x1 < 4 or y2 - y1 < 4: return out
    out[y1:y2, x1:x2] = fn(out[y1:y2, x1:x2]); return out

# ---- whole-page overlays (paper never overlaid popups/banners; P1-P4, O-rows untested) ----
def cookie_banner(img):
    out = img.copy(); h, w = out.shape[:2]; bh = max(40, h // 8)
    cv.rectangle(out, (0, h - bh), (w, h), (40, 40, 40), -1)
    cv.putText(out, 'We use cookies to improve your experience.', (16, h - bh // 2),
               cv.FONT_HERSHEY_SIMPLEX, max(0.4, w / 1400), (235, 235, 235), 1, cv.LINE_AA)
    cv.rectangle(out, (w - 120, h - bh + 8), (w - 20, h - 8), (90, 160, 90), -1)
    cv.putText(out, 'Accept', (w - 108, h - bh // 2 + 4), cv.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv.LINE_AA)
    return out

def modal_popup(img):
    out = img.copy().astype(float); h, w = out.shape[:2]
    out *= 0.45  # dim the page as a modal backdrop does
    out = out.astype(np.uint8)
    mw, mh = int(w * 0.5), int(h * 0.35); x, y = (w - mw) // 2, (h - mh) // 2
    cv.rectangle(out, (x, y), (x + mw, y + mh), (250, 250, 250), -1)
    cv.rectangle(out, (x, y), (x + mw, y + mh), (180, 180, 180), 2)
    cv.putText(out, 'Verify your identity', (x + 20, y + 40), cv.FONT_HERSHEY_SIMPLEX, 0.7, (30, 30, 30), 2, cv.LINE_AA)
    cv.putText(out, 'Please confirm your account to continue.', (x + 20, y + 75),
               cv.FONT_HERSHEY_SIMPLEX, 0.5, (80, 80, 80), 1, cv.LINE_AA)
    return out

def chrome_frame(img):
    # browser-chrome-like top bar + outer border: translates page content down
    h, w = img.shape[:2]; bar = 46; bw = 10
    out = np.full((h + bar + bw, w + 2 * bw, 3), 235, np.uint8)
    out[bar:bar + h, bw:bw + w] = img
    cv.rectangle(out, (0, 0), (out.shape[1], bar), (220, 220, 220), -1)
    for i, c in enumerate([(70, 70, 230), (70, 200, 230), (90, 200, 90)]):
        cv.circle(out, (20 + i * 22, bar // 2), 7, c, -1)
    cv.rectangle(out, (90, 10, ), (out.shape[1] - 20, bar - 10), (255, 255, 255), -1)
    return out

# ---- whole-page geometry the paper applied to the LOGO only, not the screenshot ----
def page_shift(img, dx=50, dy=50):
    out = np.full_like(img, 255); h, w = img.shape[:2]
    out[dy:h, dx:w] = img[0:h - dy, 0:w - dx]; return out

# ---- structural logo tricks (paper: single logo, first box only) ----
def logo_opacity(p, a=0.45):
    bg = np.full_like(p, _bg(p))
    return cv.addWeighted(p, a, bg, 1 - a, 0)

def logo_stripes(p, k=7):
    out = p.copy(); bg = _bg(p)
    for y in range(0, p.shape[0], 2 * k):
        out[y:y + k] = bg
    return out

def logo_circle_bg(p):  # L15 Shape / L5 LogoBackground: logo on a colored disk
    out = p.copy(); h, w = p.shape[:2]; r = min(h, w) // 2
    mask = np.zeros((h, w), np.uint8); cv.circle(mask, (w // 2, h // 2), r, 255, -1)
    tint = np.full_like(p, (230, 210, 180))
    out[mask == 0] = tint[mask == 0]; return out

def logo_add_text(p):  # L16 LogoAddText: a "Secure" badge over the logo
    out = p.copy(); h, w = p.shape[:2]
    cv.rectangle(out, (0, h - max(10, h // 3)), (min(w, 70), h), (40, 120, 40), -1)
    cv.putText(out, 'Secure', (2, h - 4), cv.FONT_HERSHEY_SIMPLEX, max(0.3, h / 60), (255, 255, 255), 1, cv.LINE_AA)
    return out

def logo_tile(p):  # tile the logo 2x2: two detectable logo regions
    h, w = p.shape[:2]; s = cv.resize(p, (w // 2, h // 2))
    out = np.full_like(p, _bg(p))
    out[:h // 2, :w // 2] = s; out[:h // 2, w // 2:w // 2 * 2] = s
    out[h // 2:h // 2 * 2, :w // 2] = s; out[h // 2:h // 2 * 2, w // 2:w // 2 * 2] = s
    return out

PAGE = {
    'ov_cookie_banner': cookie_banner,
    'ov_modal_popup': modal_popup,
    'ov_chrome_frame': chrome_frame,
    'geo_page_shift': lambda x: page_shift(x, 50, 50),
    'geo_page_shift_big': lambda x: page_shift(x, 120, 90),
}
LOGO = {
    'logo_opacity_45': lambda p: logo_opacity(p, 0.45),
    'logo_stripes': logo_stripes,
    'logo_circle_bg': logo_circle_bg,
    'logo_add_secure_text': logo_add_text,
    'logo_tile_2x2': logo_tile,
}

def apply(img, name, box=None):
    if name in PAGE: return PAGE[name](img)
    if box is None: return None
    return _patch(img, box, LOGO[name])

# second-logo decoy: place a DIFFERENT brand's logo above the real one (targets PI "first logo" rule)
def decoy_above(img, box, decoy_img):
    out = img.copy(); x1, y1, x2, y2 = [int(v) for v in box]
    bw, bh = x2 - x1, y2 - y1
    d = cv.resize(decoy_img, (bw, bh))
    ty = max(0, y1 - bh - 8)
    out[ty:ty + bh, x1:x1 + bw] = d
    return out

# ---- 3+ combined manipulations (paper: "we do not combine more than two") ----
import importlib, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_p1 = importlib.import_module('perturb')  # reuse rotation/hue/scale helpers

def combo3_gray_rot_shrink(img, box):
    out = _patch(img, box, lambda p: cv.cvtColor(cv.cvtColor(p, cv.COLOR_BGR2GRAY), cv.COLOR_GRAY2BGR))
    out = _patch(out, box, lambda p: _p1._rot(p, 10))
    out = _patch(out, box, lambda p: _p1._logo_scale(p, 0.7))
    return out

def combo3_hue_omit_shift(img, box):
    out = _patch(img, box, lambda p: _p1.hue_shift(p, 90))
    out = _patch(out, box, lambda p: np.concatenate([p[:p.shape[0] // 2], np.full_like(p[p.shape[0] // 2:], _bg(p))], 0))
    return page_shift(out, 40, 30)

def combo3_elim_text_noise(img, box):
    out = _patch(img, box, lambda p: np.full_like(p, _bg(p)))          # eliminate
    out = _patch(out, box, logo_add_text)                              # add text as logo
    return _p1.noise(out, 25)                                          # page noise

COMBO = {
    'combo3_gray_rot_shrink': combo3_gray_rot_shrink,
    'combo3_hue_omit_shift': combo3_hue_omit_shift,
    'combo3_elim_text_noise': combo3_elim_text_noise,
}
