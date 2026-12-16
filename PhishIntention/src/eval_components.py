"""[PhishNet] Before/after evaluation of the TLD-aware domain fix for PhishIntention.

Reproduces the TLD attack on the 26 pages PhishIntention originally caught, and reports the
authors' decision (phish_orig, name-only check) vs the fixed decision (phish_new, TLD-aware):
  - url_brand_label_other_tld : url = <brand>.top             -> the bug (brand name on a foreign TLD)
  - url_brand_subdomain       : url = <brand>.secure-login.top -> regression (must stay caught)
"""
import os, sys, re, pickle, argparse, cv2 as cv, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import phishintention as PIW

_ALIAS = {'meta': 'facebook', 'outlook': 'microsoft', 'office365': 'microsoft',
          'hotmail': 'microsoft', 'bing': 'microsoft', 'office': 'microsoft'}

def _key(b):
    w = re.findall(r'[a-z0-9]+', str(b).lower())
    if not w: return ''
    return _ALIAS.get(w[0], w[0])

def same(a, b):
    return a is not None and str(a) not in ('nan', 'None', '') and _key(a) == _key(b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--samples', required=True)
    ap.add_argument('--root', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()

    M = PIW.PhishIntention(domain_check='allowlist')
    dm = pickle.load(open('models/domain_map.pkl', 'rb'))
    df = pd.read_csv(a.samples)
    rows = []
    for _, r in df.iterrows():
        p = os.path.join(a.root, r['scr_path']); html = p[:-4] + '.html'
        img = cv.imread(p)
        if img is None:
            continue
        pred = r.get('pred', r['brand'])
        dlabel = (dm.get(pred) or [str(pred).lower().split()[0]])[0]

        # --- the bug: brand name on a foreign TLD (paypal.top) ---
        res = M.run_array(img, html, f'{dlabel}.top')
        rows.append(dict(scr_path=r['scr_path'], brand=r['brand'], attack='url_brand_label_other_tld',
                         phish_orig=res['phish_orig'], phish_new=res['phish_new'],
                         raw_brand=res['raw_brand'], correct_new=int(res['phish_new'] == 1 and same(res['raw_brand'], r['brand']))))

        # --- regression: brand only in subdomain (secure-login.top) ---
        res = M.run_array(img, html, f'{dlabel}.secure-login.top')
        rows.append(dict(scr_path=r['scr_path'], brand=r['brand'], attack='url_brand_subdomain',
                         phish_orig=res['phish_orig'], phish_new=res['phish_new'],
                         raw_brand=res['raw_brand'], correct_new=int(res['phish_new'] == 1 and same(res['raw_brand'], r['brand']))))
        print('.', end='', flush=True)
    print()
    out = pd.DataFrame(rows)
    out.to_csv(a.out, index=False)
    print('\n=== before/after (flagged as phish) ===')
    for atk, g in out.groupby('attack'):
        n = len(g)
        print(f'{atk:26} orig {int(g.phish_orig.sum()):2}/{n}  ->  new {int(g.phish_new.sum()):2}/{n}'
              f'   (correct brand: {int(g.correct_new.sum())}/{n})')


if __name__ == '__main__':
    main()
