"""Run PhishIntention on perturbed versions of pages it detects correctly; also records AWL logo box."""
import os, sys, csv, argparse, pickle, numpy as np, pandas as pd, cv2 as cv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perturb
from brandmatch import same
from phishintention import PhishIntention

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    for k in ['samples', 'root', 'out']: ap.add_argument('--' + k)
    ap.add_argument('--shard', default='0/1')
    a = ap.parse_args()
    M = PhishIntention('expand277')
    dm = pickle.load(open('models/domain_map.pkl', 'rb'))
    df = pd.read_csv(a.samples); k, n = map(int, a.shard.split('/')); df = df.iloc[k::n]
    done = set(map(tuple, pd.read_csv(a.out)[['scr_path', 'attack']].values)) if os.path.exists(a.out) else set()
    fh = open(a.out, 'a', newline=''); w = csv.writer(fh)
    if not done: w.writerow(['scr_path', 'true_brand', 'attack', 'phish', 'pred', 'conf', 'stage', 'correct', 'box'])
    import tempfile
    empty = os.path.join(tempfile.gettempdir(), 'pe_empty.html'); open(empty, 'w').write('<html><body></body></html>')
    for _, r in df.iterrows():
        p = os.path.join(a.root, r['scr_path']); html = p[:-4] + '.html'; url = str(r['domain'])
        img = cv.imread(p)
        box = eval(r['logo_box']) if isinstance(r.get('logo_box'), str) else None
        pred = r['pred']
        dlabel = (dm.get(pred) or [str(pred).lower().split()[0]])[0]
        jobs = [('clean', img, html, url)]
        jobs += [(g, perturb.apply(img, g), html, url) for g in perturb.GLOBAL]
        if box is not None:
            jobs += [(l, perturb.apply(img, l, box), html, url) for l in perturb.LOGO]
        jobs += [('html_removed', img, empty, url),
                 ('url_brand_label_other_tld', img, html, f'{dlabel}.top'),
                 ('url_brand_subdomain', img, html, f'{dlabel}.secure-login.top')]
        for name, im, h, u in jobs:
            if (r['scr_path'], name) in done: continue
            res = M.run_array(im, h, u)
            corr = int(res['phish'] == 1 and same(res['pred'], r['brand']))
            w.writerow([r['scr_path'], r['brand'], name, res['phish'], res['pred'], round(res['conf'], 3), res['stage'], corr, box]); fh.flush()
