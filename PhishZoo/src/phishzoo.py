"""PhishZoo (PhishingEval logic) with one FLANN index per page instead of one per logo.
Decision: brands gated by TF-IDF top-5 tokens ∩ (HTML text + URL tokens); per-logo score =
#good matches (Lowe ratio 0.9) * 100 / #logo keypoints; brand score = max over logos;
phish if best gated brand score > 40. Also records ungated visual best and domain consistency."""
import os, sys, csv, pickle, argparse
import numpy as np, pandas as pd, cv2 as cv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from eval_phishzoo import TokenSite, dict_construct, get_content
from utils import brand_converter
import domain_check as DC   # [PhishNet component]
cv.setNumThreads(1)
SIFT = cv.SIFT_create()

SEED = None  # set to an int for deterministic FLANN trees
MAXSIDE = 1024
def cap(img):
    # deviation from original: reference images larger than 1024px (up to 6916x6823) are downscaled to avoid OOM
    h, w = img.shape[:2]; f = MAXSIDE / max(h, w)
    return cv.resize(img, (int(w * f), int(h * f)), interpolation=cv.INTER_AREA) if f < 1 else img

class Targets:
    def __init__(self, root, domain_map):
        if not os.path.exists(os.path.join(root, 'PayPal', 'tfidf.csv')):
            dict_construct(root, domain_map)
        self.dm = pickle.load(open(domain_map, 'rb'))
        D, owner, nkp, self.tok = [], [], [], {}
        self.brands = []
        for b in sorted(os.listdir(root)):
            p = os.path.join(root, b)
            if b.startswith('.') or not os.path.isdir(p): continue
            self.brands.append(b)
            for f in sorted(os.listdir(p)):
                if f.startswith(('loginpage', 'homepage')) or not f.lower().endswith(('png', 'jpg', 'jpeg')): continue
                img = cv.imread(os.path.join(p, f), cv.IMREAD_GRAYSCALE)
                if img is None: continue
                img = cap(img)
                kp, des = SIFT.detectAndCompute(img, None)
                if des is None or len(kp) < 2: continue
                D.append(des); owner.append((b, f)); nkp.append(len(kp))
            try: self.tok[b] = set(t.lower() for t in pd.read_csv(os.path.join(p, 'tfidf.csv')).iloc[:, 0])
            except Exception: self.tok[b] = set()
        self.D = np.vstack(D).astype(np.float32)
        self.logo_id = np.concatenate([np.full(len(d), i) for i, d in enumerate(D)])
        self.owner, self.nkp = owner, np.array(nkp)
    def domains(self, b):
        try: return [d.lower() for d in self.dm[brand_converter(b)]]
        except Exception: return []

def visual_scores(gray, T, only=None):
    kp, des = SIFT.detectAndCompute(gray, None)
    if des is None or len(kp) < 2: return {}, 0
    if SEED is not None: cv.setRNGSeed(SEED)
    idx = cv.flann_Index(des.astype(np.float32), dict(algorithm=1, trees=5))
    if only is not None:
        logos = [i for i, (b, f) in enumerate(T.owner) if b in only]
        rows = np.isin(T.logo_id, logos)
    else:
        rows = np.ones(len(T.D), bool)
    if rows.sum() == 0: return {}, len(kp)
    _, dist = idx.knnSearch(T.D[rows], 2, params=dict(checks=50))
    dist = np.sqrt(np.maximum(dist, 0))  # FLANN returns squared L2
    good = dist[:, 0] < 0.9 * dist[:, 1]
    per_logo = np.bincount(T.logo_id[rows][good], minlength=len(T.owner)) * 100.0 / T.nkp
    s = {}
    for i, (b, f) in enumerate(T.owner):
        if only is not None and b not in only: continue
        if per_logo[i] > s.get(b, -1): s[b] = per_logo[i]
    return s, len(kp)

def gate(soup, url, T):
    toks = set(w.lower() for w in TokenSite(soup, url).output().split())
    return [b for b in T.brands if T.tok[b] & toks]

def decide(img, soup, url, T, ts=40, fast_extra=None, allowlist=None, extract=None):
    gray = img if img.ndim == 2 else cv.cvtColor(img, cv.COLOR_BGR2GRAY)
    gated = gate(soup, url, T)
    only = None if fast_extra is None else set(gated) | set(fast_extra)
    s, nkp = visual_scores(gray, T, only)
    g = sorted(((s.get(b, 0), b) for b in gated), reverse=True)
    g = [x for x in g if x[0] > ts]
    v = max(((sc, b) for b, sc in s.items()), default=(0, None))
    pred = g[0][1] if g else None
    host = str(url).lower()
    dom_ok = bool(pred) and any(d.split('.')[0] in host for d in T.domains(pred) if d)
    phish_orig = int(bool(g))
    # [PhishNet component] domain check: a page served on ANY protected brand's official domain is a
    # real brand site, so don't flag it -- this clears PhishZoo's wrong-brand false positives while
    # leaving phishing pages (on attacker domains) flagged.
    official = phish_orig and allowlist is not None and extract is not None and \
        DC.on_any_official(url, extract, allowlist)
    phish_new = int(phish_orig and not official)
    return dict(phish=phish_orig, phish_orig=phish_orig, phish_new=phish_new, on_official=int(official),
                pred=pred, sim=round(g[0][0], 2) if g else 0, n_gate=len(gated),
                vis_pred=v[1], vis_sim=round(float(v[0]), 2), vis_phish=int(v[0] > ts), dom_match=int(dom_ok), n_kp=nkp)

def load_soup(png):
    h = png[:-4] + '.html'
    return get_content(h) if os.path.exists(h) else ''

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description='Run PhishZoo (PhishingEval logic) on a dataset CSV.')
    HERE = os.path.dirname(os.path.abspath(__file__))
    DATA = os.environ.get('PE_DATA', os.path.join(os.path.dirname(HERE), 'data'))
    ap.add_argument('--targetlist', default=os.path.join(DATA, 'targetlist', 'expand277'),
                    help='brand reference list dir (default: $PE_DATA/targetlist/expand277)')
    ap.add_argument('--domain_map', default=os.path.join(HERE, 'domain_map.pkl'),
                    help='brand->domains pickle (default: bundled domain_map.pkl)')
    ap.add_argument('--csv', required=True, help='dataset CSV with columns scr_path,brand,domain')
    ap.add_argument('--root', required=True, help='dir the CSV scr_path values are relative to')
    ap.add_argument('--out', required=True, help='output CSV path')
    ap.add_argument('--shard', default='0/1'); ap.add_argument('--limit', type=int, default=0); ap.add_argument('--fast', type=int, default=1)
    ap.add_argument('--domain-check', action='store_true',
                    help='[PhishNet] clear a match that is on the brand official domain (reduces false positives)')
    a = ap.parse_args()
    T = Targets(a.targetlist, a.domain_map)
    allow = extract = None
    if a.domain_check:
        allow = DC.global_official_set(DC.build_allowlist(DC.load_domain_map(a.domain_map)))
        extract = DC.make_extract()
    df = pd.read_csv(a.csv); k, n = map(int, a.shard.split('/')); df = df.iloc[k::n]
    if a.limit: df = df.iloc[:a.limit]
    done = set(pd.read_csv(a.out)['scr_path']) if os.path.exists(a.out) else set()
    fh = open(a.out, 'a', newline=''); w = csv.writer(fh)
    cols = ['phish', 'phish_orig', 'phish_new', 'on_official', 'pred', 'sim', 'n_gate', 'vis_pred', 'vis_sim', 'vis_phish', 'dom_match', 'n_kp']
    if not done: w.writerow(['scr_path', 'true_brand', 'domain'] + cols)
    for _, r in df.iterrows():
        if r['scr_path'] in done: continue
        p = os.path.join(a.root, r['scr_path']); img = cv.imread(p)
        if img is None: continue
        res = decide(img, load_soup(p), str(r['domain']), T, fast_extra=[] if a.fast else None,
                     allowlist=allow, extract=extract)
        w.writerow([r['scr_path'], r['brand'], r['domain']] + [res[c] for c in cols]); fh.flush()
