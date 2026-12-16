"""Metrics and component analysis for run_components.py output.

1. Detection / identification exactly as code/analyze/analyze_phishintention.ipynb
   (same brand mappings), for our run (domain check on / off) and the authors' CSV.
2. Row-level and component-level agreement with the authors' shipped results.
3. Where each missed page drops out of the AND chain, how close the logo
   similarities were, and what "check every logo" would add.

    python evaluate.py results/phishing4190_components.csv
"""
import argparse
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
AUTHORS = os.path.normpath(os.path.join(HERE, "..", "..", "PhishingEval", "code", "reproduce_phishintention",
                                        "eval_result_2025-03-10.csv"))
TS = 0.83

# Copied verbatim from analyze_phishintention.ipynb
DICT_PRED_TRUE = {
    "Raiffeisen Bank S.A.": "Raiffeisen Bank", "Itau Unibanco S.A": "Itau", "LinkedIn Corporation": "LinkedIn",
    "IRS": "Internal Revenue Service", "Chase Personal Banking": "Chase Bank", "Grupo Santander": "Santander Bank",
    "Credit Agricole S.A": "Credit Agricole", "DHL Airways": "DHL", "Halifax Bank of Scotland Plc": "Halifax",
    "ING": "ING Group", "Lloyds TSB Group": "Lloyds Bank",
    "International Card Services B.V": "International Card Services", "Rackspace": "Rackspace Technology, Inc.",
    "Wells Fargo & Company": "Wells Fargo Bank", "Scotiabank": "Bank of Nova Scotia",
    "M & T Bank Coporation": "M&T Bank Corporation", "Rakuten": "Rakuten Group, Inc.",
    "La Banque postale": "La Banque Postale", "UniCredit Bank Aktiengesellschaft": "UniCredit", "Yahoo!": "Yahoo",
    "BT Group plc": "BT Group", "Square": "Square Bank", "SMBC": "Sumitomo Mitsui Banking Corporation",
    "Etisalat": "Etisalat Services Holding", "Sparkasse Bank": "Sparkasse", "TD Bank Group": "TD Bank",
    "RBC Royal Bank": "Royal Bank of Canada", "PostFinance": "Swiss Post",
    "Banco del Estado de Chile": "Banco Estado", "1&1 Ionos": "IONOS", "Desjardins": "Caisses Desjardins",
    "Aruba S.p.A.": "Aruba", "Capital One Financial Corporation": "Capital One", "Stripe": "Stripe, Inc.",
    "Cox Communications": "Cox", "Absa Group": "Absa Bank", "nordea": "Nordea", "Naver": "Naver Corporation",
    "Comcast Corporation": "Xfinity", "National Australia Bank Limited": "National Australia Bank",
    "ASB Bank Limited": "ASB Bank", "TalkTalk Communications": "TalkTalk", "NedBank Limited": "Nedbank",
    "SunTrust Bank": "SunTrust Banks, Inc.", "dkb": "Deutsche Kreditbank AG", "Barclays Bank Plc": "Barclays Bank",
    "HSBC Bank": "HSBC", "Bank of Montreal": "BMO Bank", "Societe Generale": "Societe Generale Group",
    "Banco do Brasil S.A": "Banco do Brasil", "Telstra Corporation Limited": "Telstra",
    "Microsoft Bing": "Microsoft", "ms_bing": "Microsoft",
}
DICT_TRUE_MAP = {"ms_bing": "Microsoft", "OneDrive": "Microsoft", "Outlook": "Microsoft",
                 "Microsoft 365": "Microsoft", "Microsoft Bing": "Microsoft"}


def det_ident(df, phish_col, brand_col):
    n = len(df)
    ph = df[df[phish_col] == 1]
    pred = ph[brand_col].map(DICT_PRED_TRUE).fillna(ph[brand_col])
    true = ph["true_brand"].map(DICT_TRUE_MAP).fillna(ph["true_brand"])
    itp = int((pred == true).sum())
    return {"detected": f"{len(ph)} ({len(ph) / n:.2%})", "identified (Itp/Ntp)": f"{itp} ({itp / max(len(ph), 1):.2%})"}


def pct(x, n):
    return f"{x} ({x / n:.2%})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("components_csv")
    a = ap.parse_args()
    d = pd.read_csv(a.components_csv)
    au = pd.read_csv(AUTHORS)
    n = len(d)
    errors = d["error"].notna().sum()
    print(f"pages: {n}   errors: {errors}\n")

    # 1. headline metrics
    # with the domain check off, the upstream code reports logo0_brand for any non-ignored match
    d["brand_nodomain"] = d["logo0_brand"].where(d["pi_phish_nodomain"] == 1)
    rows = {
        "paper Table 3": {"detected": "2056 (49.07%)", "identified (Itp/Ntp)": "2027 (98.56%)"},
        "authors' CSV": det_ident(au, "phish", "pred_brand"),
        "ours, domain check ON": det_ident(d, "pi_phish", "pi_brand"),
        "ours, domain check OFF": det_ident(d, "pi_phish_nodomain", "brand_nodomain"),
    }
    print("== PhishIntention / offline DynaPhish on", os.path.basename(a.components_csv))
    print(pd.DataFrame(rows).T.to_string(), "\n")

    # 2. agreement with the authors, row by row and component by component
    m = d.merge(au, on="scr_path", suffixes=("", "_au"))
    b = m[m["n_boxes"] > 0]  # upstream only runs B and C when boxes were found, so compare there
    comp = {
        "A boxes found (tagBox)": (m["n_boxes"] > 0, m["tagBox"] == "tagBox1"),
        "B HTML CRP (tagCRPHTML)*": (b["html_crp"] == 1, b["tagCRPHTML"] == "tagCRPHTML1"),
        "B|C credential page (tagCRPscreenshot)*": ((b["html_crp"] == 1) | (b["cls_crp"] == 1),
                                                    b["tagCRPscreenshot"] == "tagCRPscreenshot1"),
        "final, domain ON": (m["pi_phish"] == 1, m["phish"] == 1),
        "final, domain OFF": (m["pi_phish_nodomain"] == 1, m["phish"] == 1),
    }
    print(f"== agreement with authors' CSV ({len(m)} matched rows; * = the {len(b)} rows with boxes)")
    for name, (ours, theirs) in comp.items():
        print(f"  {name:42s} {(ours == theirs).mean():7.2%}   ours={int(ours.sum())}  theirs={int(theirs.sum())}")
    print()

    # 3. where misses drop out of the AND chain (domain check ON)
    no_box = d["n_boxes"] == 0
    crp = (d["html_crp"] == 1) | (d["cls_crp"] == 1)
    no_logo = d["n_logo"] == 0
    matched = d["logo0_brand"].notna()
    stage = pd.Series("detected", index=d.index)
    stage[d["pi_phish"] == 0] = "domain check / ignored brand"
    stage[(d["pi_phish"] == 0) & ~matched] = "D: logo not matched (< 0.83 or rules)"
    stage[(d["pi_phish"] == 0) & no_logo] = "A: no logo box"
    stage[(d["pi_phish"] == 0) & ~crp] = "B+C: not a credential page"
    stage[no_box] = "A: no boxes at all"
    print("== first component that stopped each page (cascade order)")
    for s, c in stage.value_counts().items():
        print(f"  {s:42s} {pct(c, n)}")

    # even non-logo crops score ~0.6 in this embedding, so look at fine bins below the threshold
    near = d[(d["pi_phish"] == 0) & crp & ~no_logo & ~matched]
    bins = pd.cut(near["logo0_top1_sim"], [0, 0.70, 0.75, 0.80, TS, 1.01], right=False,
                  labels=["< 0.70", "0.70-0.75", "0.75-0.80", "0.80-0.83", ">= 0.83 (rejected by rules)"])
    print(f"\n  unmatched first logos on credential pages: {len(near)}, top-1 similarity:")
    for b, c in bins.value_counts(sort=False).items():
        print(f"    {b:28s} {pct(int(c), max(len(near), 1))}")

    # what checking every logo box (not just the first) would add
    any_logo = d[[f"logo{k}_verdict" for k in range(3)]].eq("phish").any(axis=1)
    all_logos = (~no_box) & crp & any_logo
    extra = int((all_logos & (d["pi_phish"] == 0)).sum())
    print(f"  checking logos 1-3 instead of only the first: +{extra} detections "
          f"({int(all_logos.sum())} total, {all_logos.mean():.2%})")


if __name__ == "__main__":
    main()
