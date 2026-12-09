"""Run PhishZoo on perturbed versions of correctly-detected phishing pages."""
import os, sys, csv, argparse, numpy as np, pandas as pd, cv2 as cv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phishzoo, perturb
from phishzoo import Targets, decide, load_soup, cap, SIFT
from utils import brand_converter as bc

def locate_logo(img, brand_dir):
    """Find the true brand's logo in the page: best homography over reference logos -> bbox."""
    gray = cv.cvtColor(img, cv.COLOR_BGR2GRAY); kp, des = SIFT.detectAndCompute(gray, None)
    if des is None: return None
    bf = cv.BFMatcher(); best = None
    for f in os.listdir(brand_dir):
        if f.startswith(('loginpage', 'homepage')) or not f.lower().endswith(('png', 'jpg', 'jpeg')): continue
        L = cv.imread(os.path.join(brand_dir, f), 0)
        if L is None: continue
        L = cap(L); lk, ld = SIFT.detectAndCompute(L, None)
        if ld is None or len(lk) < 4: continue
        m = [x[0] for x in bf.knnMatch(ld, des, k=2) if len(x) == 2 and x[0].distance < 0.75 * x[1].distance]
        if len(m) < 6: continue
        src = np.float32([lk[x.queryIdx].pt for x in m]); dst = np.float32([kp[x.trainIdx].pt for x in m])
        H, inl = cv.findHomography(src, dst, cv.RANSAC, 5.0)
        if H is None or inl.sum() < 6: continue
        h, w = L.shape; c = cv.perspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]])[None], H)[0]
        x1, y1 = c.min(0); x2, y2 = c.max(0)
        bw, bh = x2 - x1, y2 - y1
        if bw < 8 or bh < 8 or bw > 0.8 * img.shape[1] or bh > 0.5 * img.shape[0]: continue
        if best is None or inl.sum() > best[0]: best = (int(inl.sum()), (x1, y1, x2, y2))
    return None if best is None else best[1]

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    for k in ['targetlist', 'domain_map', 'samples', 'root', 'out']: ap.add_argument('--' + k)
    ap.add_argument('--shard', default='0/1'); ap.add_argument('--awl_only', type=int, default=0)
    a = ap.parse_args()
    T = Targets(a.targetlist, a.domain_map); phishzoo.SEED = 0
    df = pd.read_csv(a.samples); k, n = map(int, a.shard.split('/')); df = df.iloc[k::n]
    done = set(map(tuple, pd.read_csv(a.out)[['scr_path', 'attack']].values)) if os.path.exists(a.out) else set()
    fh = open(a.out, 'a', newline=''); w = csv.writer(fh)
    if not done: w.writerow(['scr_path', 'true_brand', 'attack', 'phish', 'pred', 'sim', 'n_gate', 'correct', 'box'])
    for _, r in df.iterrows():
        p = os.path.join(a.root, r['scr_path']); img = cv.imread(p); soup = load_soup(p); url = str(r['domain'])
        tb = r['brand']
        tdirs = [os.path.join(a.targetlist, b) for b in T.brands if bc(b) == bc(tb)]
        box = None
        if 'logo_box' in r and isinstance(r['logo_box'], str):
            box = eval(r['logo_box'])  # AWL detector box (shared with PhishIntention)
        elif not a.awl_only:
            for tdir in tdirs:
                box = box or locate_logo(img, tdir)
        attacks = [('clean', img, soup, url)]
        if not a.awl_only: attacks += [(g, perturb.apply(img, g), soup, url) for g in perturb.GLOBAL]
        if box is not None:
            attacks += [(l, perturb.apply(img, l, box), soup, url) for l in perturb.LOGO]
        if not a.awl_only:
            attacks += [('html_removed', img, '', url), ('html_and_url_removed', img, '', 'x')]
            attacks += [(f'seed_{s}', img, soup, url) for s in (1, 2, 3, 4)]
        for name, im, sp, u in attacks:
            if (r['scr_path'], name) in done: continue
            if sp != '' and sp is soup: sp = load_soup(p)  # TokenSite mutates soup
            phishzoo.SEED = int(name.split('_')[1]) if name.startswith('seed_') else 0
            res = decide(im, sp, u, T, fast_extra=[pz2_brand for pz2_brand in T.brands if bc(pz2_brand) == bc(tb)])
            corr = int(res['phish'] == 1 and bc(str(res['pred'])) == bc(tb))
            w.writerow([r['scr_path'], tb, name, res['phish'], res['pred'], res['sim'], res['n_gate'], corr,
                        None if box is None else [int(v) for v in box]]); fh.flush()
            if name.startswith('logo_') or name in ('rot_15', 'hue_180', 'clean'):
                cv.imwrite(os.path.join(os.path.dirname(a.out), 'viz', f"{os.path.basename(p)[:-4]}__{name}.jpg"), im, [cv.IMWRITE_JPEG_QUALITY, 60]) if os.path.isdir(os.path.join(os.path.dirname(a.out), 'viz')) else None
