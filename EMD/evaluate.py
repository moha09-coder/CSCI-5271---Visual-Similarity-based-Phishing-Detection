"""Detection / identification metrics for EMD result CSVs.

Same logic as PhishingEval/code/analyze/analyze_emd.ipynb (threshold 0.94,
identical brand-name mappings), plus a few diagnostics. Pass several CSVs to
compare them side by side, e.g. our run vs. the authors' shipped result.csv.

    python evaluate.py results/phishing4190_merge277.csv ../../PhishingEval/code/EMD/result.csv
"""
import argparse
import os

import pandas as pd

THRESHOLD = 0.94

# Copied verbatim from analyze_emd.ipynb
DICT_PRED_TRUE = {
    "barclays": "Barclays Bank", "Magalu": "Magazine Luiza", "Swisscom IT Services AG": "Swisscom AG",
    "Global Sources HK": "Global Sources", "Aruba S.p.A": "Aruba", "grupo_bancolombia": "Bancolombia",
    "capital_one": "Capital One", "Raiffeisen Bank S.A.": "Raiffeisen Bank", "Raiffeisen Bank S.A": "Raiffeisen Bank",
    "Itau Unibanco S.A": "Itau", "LinkedIn Corporation": "LinkedIn", "IRS": "Internal Revenue Service",
    "Chase Personal Banking": "Chase Bank", "Grupo Santander": "Santander Bank",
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
    "Banco do Brasil S.A": "Banco do Brasil", "Telstra Corporation Limited": "Telstra", "Meta": "Facebook",
    "First National Bank SA": "First National Bank", "youtube": "YouTube", "lcl": "LCL", "Twitter, Inc.": "Twitter",
    "Microsoft OneDrive": "Microsoft", "Microsoft Bing": "Microsoft", "Office365": "Microsoft",
    "db": "Deutsche Bank AG", "Outlook": "Microsoft", "Webmail Provider": "Webmail", "timeweb": "Timeweb",
    "TSB Bank Plc": "TSB Bank", "la_banque_postale": "La Banque Postale", "gov_uk": "GOV.UK", "ms_bing": "Microsoft",
}
DICT_TRUE_MAP = {
    "OneDrive": "Microsoft", "Outlook": "Microsoft", "Microsoft 365": "Microsoft",
    "Microsoft Bing": "Microsoft", "ms_bing": "Microsoft",
}


def evaluate(path, threshold=THRESHOLD):
    df = pd.read_csv(path)
    df["pred_score"] = pd.to_numeric(df["pred_score"], errors="coerce").fillna(0)
    n = len(df)
    phish = df[df["pred_score"] >= threshold].copy()
    pred = phish["pred_brand"].map(DICT_PRED_TRUE).fillna(phish["pred_brand"])
    true = phish["true_brand"].map(DICT_TRUE_MAP).fillna(phish["true_brand"])
    itp = int((pred == true).sum())
    s = df["pred_score"]
    return {
        "file": os.path.relpath(path),
        "samples": n,
        "detected (Ntp)": len(phish),
        "detection rate": f"{len(phish) / n:.2%}",
        "identified (Itp)": itp,
        "Itp/Ntp": f"{itp / max(len(phish), 1):.2%}",
        "Itp/Np": f"{itp / n:.2%}",
        "no prediction (score=0)": f"{int((s == 0).sum())} ({(s == 0).mean():.2%})",
        "score in [0.90, thr)": f"{((s >= 0.90) & (s < threshold)).mean():.2%}",
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("csvs", nargs="+")
    ap.add_argument("--threshold", type=float, default=THRESHOLD)
    a = ap.parse_args()
    table = pd.DataFrame([evaluate(p, a.threshold) for p in a.csvs]).set_index("file").T
    print(f"threshold = {a.threshold}   (paper Table 3, EMD: 1,150 detected = 27.45%, 236 identified = 20.42%)\n")
    print(table.to_string())
