"""Helper: run only PhishIntention's AWL logo detector over a CSV and write the first
logo bounding box per page. Used to build attack-sample lists (logo_box column) so that
logo-level attacks hit the same region PhishIntention's matcher uses.

Usage: python src/awl_boxes.py <in.csv> <images_root> <out.csv>
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import phishintention as PI
from phishintention import E, _abs

_, ele = E.element_config('models/model_final.pth', 'AWL/configs/faster_rcnn_web.yaml', device='cpu')


def main():
    in_csv, root, out = _abs(sys.argv[1]), _abs(sys.argv[2]), _abs(sys.argv[3])
    df = pd.read_csv(in_csv)
    boxes = []
    for _, r in df.iterrows():
        c, b, s = E.element_recognition(img=os.path.join(root, r['scr_path']), model=ele)
        lb = b[c == 0] if b is not None else []
        boxes.append(str([round(float(v)) for v in lb[0]]) if len(lb) else None)
    df['logo_box'] = boxes
    df.to_csv(out, index=False)
    print(f'{df.logo_box.notna().sum()}/{len(df)} logo boxes written to {out}')


if __name__ == '__main__':
    main()
