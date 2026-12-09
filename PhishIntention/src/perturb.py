"""Adversarial / evasive transformations applied to a screenshot (BGR np.ndarray).
Global ones act on the whole page; logo-level ones act inside a logo bbox (x1,y1,x2,y2)."""
import cv2 as cv, numpy as np

def _rot(img, deg):
    h, w = img.shape[:2]
    M = cv.getRotationMatrix2D((w / 2, h / 2), deg, 1.0)
    return cv.warpAffine(img, M, (w, h), borderValue=(255, 255, 255))

def hue_shift(img, d):
    hsv = cv.cvtColor(img, cv.COLOR_BGR2HSV); hsv[..., 0] = (hsv[..., 0].astype(int) + d) % 180
    return cv.cvtColor(hsv, cv.COLOR_HSV2BGR)

def jpeg(img, q):
    return cv.imdecode(cv.imencode('.jpg', img, [cv.IMWRITE_JPEG_QUALITY, q])[1], 1)

def noise(img, s, seed=0):
    r = np.random.default_rng(seed).normal(0, s, img.shape)
    return np.clip(img.astype(float) + r, 0, 255).astype(np.uint8)

def scale(img, f):
    h, w = img.shape[:2]
    return cv.resize(cv.resize(img, (int(w * f), int(h * f))), (w, h))

GLOBAL = {
    'rot_5': lambda x: _rot(x, 5), 'rot_15': lambda x: _rot(x, 15), 'rot_45': lambda x: _rot(x, 45),
    'rot_90': lambda x: cv.rotate(x, cv.ROTATE_90_CLOCKWISE),
    'hflip': lambda x: cv.flip(x, 1), 'invert': lambda x: 255 - x,
    'gray': lambda x: cv.cvtColor(cv.cvtColor(x, cv.COLOR_BGR2GRAY), cv.COLOR_GRAY2BGR),
    'hue_60': lambda x: hue_shift(x, 30), 'hue_180': lambda x: hue_shift(x, 90),
    'blur_5': lambda x: cv.GaussianBlur(x, (5, 5), 0), 'blur_15': lambda x: cv.GaussianBlur(x, (15, 15), 0),
    'jpeg_10': lambda x: jpeg(x, 10), 'noise_15': lambda x: noise(x, 15), 'noise_40': lambda x: noise(x, 40),
    'down_0.5': lambda x: scale(x, 0.5), 'down_0.25': lambda x: scale(x, 0.25),
    'bright_+60': lambda x: cv.convertScaleAbs(x, alpha=1, beta=60), 'contrast_0.5': lambda x: cv.convertScaleAbs(x, alpha=0.5, beta=64),
}

def _patch(img, box, fn):
    out = img.copy(); x1, y1, x2, y2 = [int(v) for v in box]
    x1, y1 = max(0, x1), max(0, y1); x2, y2 = min(img.shape[1], x2), min(img.shape[0], y2)
    if x2 - x1 < 4 or y2 - y1 < 4: return out
    out[y1:y2, x1:x2] = fn(out[y1:y2, x1:x2]); return out

def _bg(p):
    c = np.median(np.concatenate([p[0], p[-1], p[:, 0], p[:, -1]]), axis=0)
    return np.full_like(p, c.astype(np.uint8))

def _logo_scale(p, f):
    h, w = p.shape[:2]; bg = _bg(p); s = cv.resize(p, (max(1, int(w * f)), max(1, int(h * f))))
    if f <= 1: bg[:s.shape[0], :s.shape[1]] = s; return bg
    return s[:h, :w]

def _logo_text(p):
    out = _bg(p); h, w = p.shape[:2]
    cv.putText(out, 'Sign in', (2, int(h * 0.7)), cv.FONT_HERSHEY_SIMPLEX, max(0.3, h / 40), (40, 40, 40), 1)
    return out

def _mosaic(p, k=8):
    h, w = p.shape[:2]
    return cv.resize(cv.resize(p, (max(1, w // k), max(1, h // k))), (w, h), interpolation=cv.INTER_NEAREST)

LOGO = {
    'logo_remove': _bg, 'logo_text_only': _logo_text,
    'logo_rot_15': lambda p: _rot(p, 15), 'logo_rot_90': lambda p: cv.resize(cv.rotate(p, cv.ROTATE_90_CLOCKWISE), (p.shape[1], p.shape[0])),
    'logo_hflip': lambda p: cv.flip(p, 1), 'logo_invert': lambda p: 255 - p,
    'logo_hue_180': lambda p: hue_shift(p, 90), 'logo_gray': lambda p: cv.cvtColor(cv.cvtColor(p, cv.COLOR_BGR2GRAY), cv.COLOR_GRAY2BGR),
    'logo_blur': lambda p: cv.GaussianBlur(p, (9, 9), 0), 'logo_mosaic': _mosaic,
    'logo_shrink_0.5': lambda p: _logo_scale(p, 0.5), 'logo_zoom_1.5': lambda p: _logo_scale(p, 1.5),
    'logo_stretch_x': lambda p: cv.resize(cv.resize(p, (p.shape[1], max(1, p.shape[0] // 2))), (p.shape[1], p.shape[0])),
    'logo_noise_40': lambda p: noise(p, 40), 'logo_half_cut': lambda p: np.concatenate([p[:, :p.shape[1] // 2], _bg(p)[:, p.shape[1] // 2:]], 1),
}

def apply(img, name, box=None):
    if name in GLOBAL: return GLOBAL[name](img)
    if box is None: return None
    return _patch(img, box, LOGO[name])
