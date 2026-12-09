"""Rebuild the benign_ref dataset (synthesized by us).

benign_ref is a benign control set: every protected brand's OWN login and home page,
taken from the loginpage.png / homepage.png screenshots shipped inside the expand277
reference list, scored against the brand's own domain. A detector should call all of
these legitimate -> they measure false positives.

Those screenshots are NOT used as reference logos by either detector, so using them as a
benign test set is fair. This script copies them out of expand277 into ./images and writes
benign_ref.csv (brand, domain, scr_path). benign_ref.csv is already included; run this only
if you want the image files too.

Usage:
    python build_benign_ref.py --expand /path/to/targetlist/expand277 \
                               --domain_map /path/to/phishzoo/src/domain_map.pkl \
                               --out_dir ./images --out_csv ./benign_ref.csv
"""
import os, sys, csv, pickle, argparse, shutil, re


def brand_key(b):
    return re.sub(r'[^a-z0-9]+', '', str(b).lower())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--expand', required=True, help='targetlist/expand277 dir')
    ap.add_argument('--domain_map', required=True, help='domain_map.pkl (brand -> [domains])')
    ap.add_argument('--out_dir', default='images')
    ap.add_argument('--out_csv', default='benign_ref.csv')
    a = ap.parse_args()

    dm = pickle.load(open(a.domain_map, 'rb'))
    dm_by_key = {brand_key(k): v for k, v in dm.items()}
    os.makedirs(a.out_dir, exist_ok=True)
    rows = []
    for b in sorted(os.listdir(a.expand)):
        bdir = os.path.join(a.expand, b)
        if not os.path.isdir(bdir):
            continue
        doms = dm_by_key.get(brand_key(b))
        if not doms:
            continue
        for kind in ('loginpage', 'homepage'):
            png = os.path.join(bdir, kind + '.png')
            if not os.path.exists(png):
                continue
            name = f"{b.replace('/', '_')}__{kind}.png"
            shutil.copy(png, os.path.join(a.out_dir, name))
            html_src = os.path.join(bdir, kind.replace('page', '') + '_html.txt')
            if os.path.exists(html_src):
                shutil.copy(html_src, os.path.join(a.out_dir, name[:-4] + '.html'))
            rows.append(dict(brand=b, domain=doms[0], scr_path=name))

    with open(a.out_csv, 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=['brand', 'domain', 'scr_path'])
        w.writeheader(); w.writerows(rows)
    print(f'{len(rows)} benign pages -> {a.out_csv}; images in {a.out_dir}/')


if __name__ == '__main__':
    main()
