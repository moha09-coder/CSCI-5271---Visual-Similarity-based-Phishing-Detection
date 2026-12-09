import os, sys, csv, argparse, numpy as np, pandas as pd, cv2 as cv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import perturb2
from brandmatch import same
from phishintention import PhishIntention
ap = argparse.ArgumentParser()
for k in ['samples', 'root', 'out']: ap.add_argument('--' + k)
a = ap.parse_args()
M = PhishIntention('expand277')
df = pd.read_csv(a.samples)
done = set(map(tuple, pd.read_csv(a.out)[['scr_path', 'attack']].values)) if os.path.exists(a.out) else set()
fh = open(a.out, 'a', newline=''); w = csv.writer(fh)
if not done: w.writerow(['scr_path', 'true_brand', 'attack', 'phish', 'pred', 'conf', 'stage', 'correct'])
for _, r in df.iterrows():
    p = os.path.join(a.root, r['scr_path']); html = p[:-4] + '.html'; url = str(r['domain']); img = cv.imread(p)
    box = eval(r['logo_box']) if isinstance(r.get('logo_box'), str) else None
    jobs = [('clean', img, html, url)]
    jobs += [(n, perturb2.apply(img, n), html, url) for n in perturb2.PAGE]
    if box is not None:
        jobs += [(n, perturb2.apply(img, n, box), html, url) for n in perturb2.LOGO]
        jobs += [(n, f(img, box), html, url) for n, f in perturb2.COMBO.items()]
    for name, im, h, u in jobs:
        if (r['scr_path'], name) in done: continue
        res = M.run_array(im, h, u)
        corr = int(res['phish'] == 1 and same(res['pred'], r['brand']))
        w.writerow([r['scr_path'], r['brand'], name, res['phish'], res['pred'], round(res['conf'], 3), res['stage'], corr]); fh.flush()
