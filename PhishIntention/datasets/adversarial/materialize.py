"""Materialize the adversarial image dataset we synthesized.

The adversarial pages are generated deterministically from the base phishing pages by the
transform libraries in ../../src/perturb.py (paper-style + whole-page transforms) and
../../src/perturb2.py (attacks the paper never ran). This script writes the attacked PNGs to
disk so you have a concrete image dataset, using the per-page logo boxes in
../attack_samples/*.csv (so logo-level attacks hit the detector's own logo region).

Usage:
    python materialize.py --samples ../attack_samples/phishintention_samples.csv \
                          --root /path/to/data/phishing4190 --out ./images
"""
import os, sys, argparse, cv2 as cv, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'src'))
import perturb, perturb2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--samples', required=True, help='CSV with scr_path,brand,logo_box')
    ap.add_argument('--root', required=True, help='dir the scr_path values are relative to')
    ap.add_argument('--out', default='images')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    df = pd.read_csv(a.samples)
    n = 0
    for _, r in df.iterrows():
        img = cv.imread(os.path.join(a.root, r['scr_path']))
        if img is None:
            continue
        box = eval(r['logo_box']) if isinstance(r.get('logo_box'), str) else None
        stem = os.path.basename(r['scr_path'])[:-4]
        jobs = {'clean': img}
        for name in perturb.GLOBAL:
            jobs[name] = perturb.apply(img, name)
        for name in perturb2.PAGE:
            jobs[name] = perturb2.apply(img, name)
        if box is not None:
            for name in perturb.LOGO:
                jobs[name] = perturb.apply(img, name, box)
            for name in perturb2.LOGO:
                jobs[name] = perturb2.apply(img, name, box)
            for name, fn in perturb2.COMBO.items():
                jobs[name] = fn(img, box)
        for name, im in jobs.items():
            if im is None:
                continue
            cv.imwrite(os.path.join(a.out, f'{stem}__{name}.png'), im)
            n += 1
    print(f'{n} adversarial images written to {a.out}/')


if __name__ == '__main__':
    main()
