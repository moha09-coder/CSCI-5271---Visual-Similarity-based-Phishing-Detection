"""PhishIntention (PhishingEval static pipeline, logic unchanged) as a reusable class + CLI.

The original model code in ../model (reproduce_phishintention) is kept EXACTLY as the
authors released it. This wrapper only adds path handling + two version-safe shims so it
runs out of the box on both the authors' env (torch 1.9) and modern torch, with no edits
to the model code, plus the TLD-aware domain fix. See CHANGES.md and REPORT.md."""
import os, sys, csv, argparse, tempfile, inspect, numpy as np, pandas as pd, cv2 as cv

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)                                   # package root
PI = os.environ.get('PE_PI_MODEL', os.path.join(PKG, 'model'))  # the reproduce_phishintention code
CACHE = os.path.join(PKG, '.cache'); os.makedirs(CACHE, exist_ok=True)
ORIG_CWD = os.getcwd()                                        # resolve user paths before chdir
sys.path.insert(0, PI); os.chdir(PI)                          # model loads 'models/..' and 'AWL/..' relative to cwd

import torch
# [PhishNet shim] torch>=2.6 defaults torch.load(weights_only=True), which rejects these
# pickled checkpoints. Only force weights_only=False when the running torch supports the arg,
# so this is a no-op on the authors' torch 1.9 (where the kwarg does not exist).
if 'weights_only' in inspect.signature(torch.load).parameters:
    _tl = torch.load
    torch.load = lambda *a, **k: _tl(*a, **{'weights_only': False, **k})
torch.set_num_threads(int(os.environ.get('PI_THREADS', '1')))

import tldextract
# [PhishNet shim] use tldextract's bundled public-suffix snapshot so no network is needed
# at import; harmless if the machine is online.
try:
    _ex = tldextract.TLDExtract(suffix_list_urls=())
    tldextract.extract = _ex
except Exception:
    _ex = tldextract.extract

import eval_phishintention as E
E.tldextract.extract = _ex

sys.path.insert(0, HERE)
import domain_allowlist as DA   # [PhishNet] TLD-aware domain fix

# A registrable name that is in no brand's domain_map entry. Passing this as the url to the
# authors' classifier disables its internal "same-domain -> benign" suppression for normal brands,
# so it returns the RAW logo match; we then apply our own domain decision with the real url.
SENTINEL_URL = 'http://zqxjk-phishnet-sentinel-zzz.com'


def _data_dir():
    return os.environ.get('PE_DATA', os.path.join(PKG, 'data'))


def _abs(p):
    """Resolve a user-supplied path against the original cwd (we chdir'd into the model dir)."""
    return p if os.path.isabs(p) else os.path.normpath(os.path.join(ORIG_CWD, p))


class PhishIntention:
    def __init__(self, expand='expand277', ts=0.83, domain_check='orig'):
        _, self.ele = E.element_config('models/model_final.pth', 'AWL/configs/faster_rcnn_web.yaml', device='cpu')
        self.cls = E.credential_config('models/BiT-M-R50x1V2_0.005.pth.tar', model_type='mixed')
        wp = 'models/bit.pth.tar' if expand == 'expand277' else 'models/bit_new.pth.tar'
        tl = os.path.join(_data_dir(), 'targetlist', expand)
        cache = os.path.join(CACHE, f'pi_logofeats_{expand}.npz')
        empty_tl = os.path.join(CACHE, 'empty_tl'); os.makedirs(empty_tl, exist_ok=True)
        if os.path.exists(cache):
            self.pedia, self.ocr, _, _ = E.phishpedia_config_OCR(277, wp, 'models/demo.pth.tar', empty_tl)
            z = np.load(cache, allow_pickle=True); self.feats, self.files = z['f'], z['n']
        else:
            self.pedia, self.ocr, self.feats, self.files = E.phishpedia_config_OCR(277, wp, 'models/demo.pth.tar', tl)
            np.savez(cache, f=np.asarray(self.feats), n=np.asarray(self.files))
        self.ts = ts
        E.domain_map_path = 'models/domain_map.pkl'
        # [PhishNet] domain decision mode: 'orig' (authors' name-only) or 'allowlist' (TLD-aware)
        self.domain_check = domain_check
        self.domain_map = DA.load_domain_map('models/domain_map.pkl')
        self.allowlist = DA.build_allowlist(self.domain_map)

    def _raw_match(self, img_path, html_path):
        """Run AWL -> CRP -> OCR-Siamese and return the RAW logo-matched brand (domain-independent),
        by passing a sentinel url so the authors' internal domain suppression is bypassed. We then
        apply the domain decision ourselves, so we can report the original and the fixed verdict."""
        out = dict(raw_brand=None, conf=0, stage='no_element', n_box=0, logo_box=None, crp_html=0, crp=0)
        c, b, s = E.element_recognition(img=img_path, model=self.ele)
        if c is None or len(b) == 0: return out
        out['n_box'] = len(b); lb = b[c == 0]
        out['logo_box'] = [round(float(v)) for v in lb[0]] if len(lb) else None
        cre = E.html_heuristic(html_path) if os.path.exists(html_path) else 1
        if cre == 0: out['crp_html'] = 1
        else: cre, _, _ = E.credential_classifier_mixed_al(img=img_path, coords=b, types=c, model=self.cls)
        out['crp'] = int(cre == 0)
        if cre == 1: out['stage'] = 'not_crp'; return out
        if len(lb) == 0: out['stage'] = 'no_logo'; return out
        t, _, conf = E.phishpedia_classifier_OCR(pred_classes=c, pred_boxes=b, domain_map_path='models/domain_map.pkl',
                                                model=self.pedia, ocr_model=self.ocr, logo_feat_list=self.feats,
                                                file_name_list=self.files, url=SENTINEL_URL, shot_path=img_path, ts=self.ts)
        out['conf'] = float(conf) if conf is not None else 0
        out['raw_brand'] = t
        out['stage'] = 'logo_match' if t is not None else 'no_brand_match'
        return out

    def __call__(self, img_path, html_path, url):
        m = self._raw_match(img_path, html_path)
        raw = m['raw_brand']
        phish_orig = DA.decide_original(raw, url, _ex, self.domain_map)   # authors' name-only check
        phish_new = DA.decide_allowlist(raw, url, _ex, self.allowlist)    # TLD-aware fix
        phish = phish_new if self.domain_check == 'allowlist' else phish_orig
        pred = raw if phish else None
        stage = 'phish' if phish else ('benign_same_domain' if raw is not None else m['stage'])
        return dict(phish=int(phish), pred=pred, conf=m['conf'], stage=stage,
                    n_box=m['n_box'], logo_box=m['logo_box'], crp_html=m['crp_html'], crp=m['crp'],
                    raw_brand=raw, phish_orig=int(phish_orig), phish_new=int(phish_new))

    def run_array(self, img, html_path, url):
        fd, p = tempfile.mkstemp(suffix='.png'); os.close(fd); cv.imwrite(p, img)
        try: return self(p, html_path, url)
        finally: os.remove(p)

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description='Run PhishIntention (PhishingEval static pipeline) on a dataset CSV.')
    ap.add_argument('--csv', required=True, help='dataset CSV with columns scr_path,brand,domain')
    ap.add_argument('--root', required=True, help='dir the CSV scr_path values are relative to')
    ap.add_argument('--out', required=True, help='output CSV path')
    ap.add_argument('--expand', default='expand277', help='reference list: expand277 or expand277_new')
    ap.add_argument('--shard', default='0/1', help='k/n to process every n-th row (for parallel runs)')
    ap.add_argument('--domain-check', default='orig', choices=['orig', 'allowlist'],
                    help="[PhishNet] 'orig' = authors' name-only check; 'allowlist' = TLD-aware official-domain fix")
    a = ap.parse_args()
    csv_in, root, out = _abs(a.csv), _abs(a.root), _abs(a.out)
    M = PhishIntention(a.expand, domain_check=a.domain_check)
    df = pd.read_csv(csv_in); k, n = map(int, a.shard.split('/')); df = df.iloc[k::n]
    done = set(pd.read_csv(out)['scr_path']) if os.path.exists(out) else set()
    fh = open(out, 'a', newline=''); w = csv.writer(fh)
    cols = ['phish', 'pred', 'conf', 'stage', 'n_box', 'logo_box', 'crp_html', 'crp',
            'raw_brand', 'phish_orig', 'phish_new']
    if not done: w.writerow(['scr_path', 'true_brand', 'domain'] + cols)
    err = dict(phish=0, pred=None, conf=0, stage='error', n_box=0, logo_box=None, crp_html=0, crp=0,
               raw_brand=None, phish_orig=0, phish_new=0)
    for _, r in df.iterrows():
        if r['scr_path'] in done: continue
        p = os.path.join(root, r['scr_path'])
        try: res = M(p, p[:-4] + '.html', str(r['domain']))
        except Exception as e: res = {**err, 'stage': 'error:' + type(e).__name__}
        w.writerow([r['scr_path'], r['brand'], r['domain']] + [res[c] for c in cols]); fh.flush()
