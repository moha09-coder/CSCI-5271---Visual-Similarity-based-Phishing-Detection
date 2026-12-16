"""Offline test of DynaPhish's live "forbidden title" filter.

DynaPhish loads each URL live and returns BENIGN immediately if the page title
contains the domain name or matches OnlineForbiddenWord.WEBHOSTING_TEXT
(field_study_logo2brand/dynaphish_main.py). Live visits of 2021-23 phishing
sites are not reproducible, so this applies the same rule to the <title> of
each page's SAVED HTML, i.e. what the page said when it was crawled.

    python analyze_title_filter.py
"""
import ast
import os
import re
import warnings

import pandas as pd
import tldextract
from lxml import html as lhtml

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(HERE, "..", "..", "PhishingEval", "data", "phishing4190"))
UTILS = os.path.normpath(os.path.join(HERE, "..", "..", "PhishingEval", "code", "run_Dynaphish",
                                      "knowledge_expansion", "utils.py"))


def load_rule():
    """WEBHOSTING_TEXT read from the upstream source without importing it (it pulls in cv2/selenium)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)  # upstream's '\.' escapes
        tree = ast.parse(open(UTILS, encoding="utf-8").read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "WEBHOSTING_TEXT":
            return ast.literal_eval(node.value)
    raise RuntimeError("WEBHOSTING_TEXT not found")


RULE = load_rule()


def title_of(path):
    try:
        with open(path, "rb") as f:
            t = lhtml.fromstring(f.read()).findtext(".//title")
        return (t or "").strip()
    except Exception:
        return ""


def main():
    df = pd.read_csv(os.path.join(DATA, "phishing4190_2.csv"))
    rows = []
    for _, r in df.iterrows():
        t = title_of(os.path.join(DATA, r["html_path"]))
        ext = tldextract.extract(r["domain"])
        dom = f"{ext.domain}.{ext.suffix}"
        m = re.search(RULE, t, re.IGNORECASE) if t else None
        rows.append({"scr_path": r["scr_path"], "brand": r["brand"], "title": t,
                     "domain_in_title": bool(t) and dom in t.lower(),
                     "keyword": m.group(0) if m else None})
    d = pd.DataFrame(rows)
    d["filtered"] = d["domain_in_title"] | d["keyword"].notna()
    n = len(d)
    out = os.path.join(HERE, "results", "phishing4190_title_filter.csv")
    d.to_csv(out, index=False)

    print(f"pages: {n}, with a non-empty saved <title>: {(d.title != '').sum()}")
    print(f"would be returned BENIGN by the title filter: {d.filtered.sum()} ({d.filtered.mean():.2%})")
    print(f"  domain name in title: {d.domain_in_title.sum()}   keyword match: {d.keyword.notna().sum()}\n")
    kw = d.loc[d.keyword.notna(), "keyword"].str.lower().value_counts().head(12)
    print("most common matching keywords:\n" + kw.to_string())
    print("\nexamples (brand | title):")
    for _, r in d[d.keyword.notna()].sample(12, random_state=0).iterrows():
        print(f"  {r.brand[:22]:22s} | {r.title[:70]}   [{r.keyword}]")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
