import os, sys, csv, argparse, numpy as np, pandas as pd, cv2 as cv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import phishzoo, perturb2
from phishzoo import Targets, decide, load_soup; from brandmatch import same
cv.setNumThreads(1)
ap = argparse.ArgumentParser()
for k in ['targetlist', 'domain_map', 'samples', 'root', 'out']: ap.add_argument('--' + k)
a = ap.parse_args()
T = Targets(a.targetlist, a.domain_map); phishzoo.SEED = 0
from utils import brand_converter as bc
df = pd.read_csv(a.samples)
done = set(map(tuple, pd.read_csv(a.out)[['scr_path', 'attack']].values)) if os.path.exists(a.out) else set()
fh = open(a.out, 'a', newline=''); w = csv.writer(fh)
if not done: w.writerow(['scr_path', 'true_brand', 'attack', 'phish', 'pred', 'sim', 'correct'])
for _, r in df.iterrows():
    p = os.path.join(a.root, r['scr_path']); img = cv.imread(p); soup = load_soup(p); url = str(r['domain'])
    box = eval(r['logo_box']) if isinstance(r.get('logo_box'), str) else None
    extra = [b for b in T.brands if bc(b) == bc(r['brand'])]
    jobs = [('clean', img, soup, url)]
    jobs += [(n, perturb2.apply(img, n), soup, url) for n in perturb2.PAGE]
    if box is not None:
        jobs += [(n, perturb2.apply(img, n, box), soup, url) for n in perturb2.LOGO]
        jobs += [(n, f(img, box), soup, url) for n, f in perturb2.COMBO.items()]
    for name, im, sp, u in jobs:
        if (r['scr_path'], name) in done: continue
        res = decide(im, load_soup(p), u, T, fast_extra=extra)
        corr = int(res['phish'] == 1 and same(res['pred'], r['brand']))
        w.writerow([r['scr_path'], r['brand'], name, res['phish'], res['pred'], res['sim'], corr]); fh.flush()
