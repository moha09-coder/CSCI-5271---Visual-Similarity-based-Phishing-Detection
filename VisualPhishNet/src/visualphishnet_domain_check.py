import argparse
import os

import pandas as pd

from domain_check import own_domain


def apply_domain_check(result_csv, input_csv):
    result = pd.read_csv(result_csv)
    pages = pd.read_csv(input_csv)
    domains = pages[["scr_path", "domain"]].drop_duplicates("scr_path")
    df = result.merge(domains, on="scr_path", how="left")

    own_domain_list = []
    for i in range(len(df)):
        domain = df["domain"][i]
        brand = df["only_name"][i].split("/")[-2]
        if isinstance(domain, str):
            own_domain_list.append(own_domain(domain, brand))
        else:
            own_domain_list.append(False)

    df["own_domain"] = own_domain_list
    df["phish_before_check"] = df["phish"]
    df["phish"] = ((df["phish"] == 1) & ~df["own_domain"]).astype(int)
    df = df.drop(columns="domain")
    return df


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("result_csv", help="a VisualPhishNet result CSV")
    parser.add_argument("-input_csv", required=True, help="the dataset's input CSV, with scr_path and domain")
    parser.add_argument("-out", help='output path (default: result_csv with "_domain_check" before ".csv")')
    args = parser.parse_args()

    df = apply_domain_check(args.result_csv, args.input_csv)

    if args.out:
        out = args.out
    else:
        out = os.path.splitext(args.result_csv)[0] + "_domain_check.csv"
    df.to_csv(out, index=False)

    pages = len(df)
    before = int(df["phish_before_check"].sum())
    after = int(df["phish"].sum())
    name = os.path.basename(args.result_csv)
    print(f"{name}: {pages} pages; flagged {before} -> {after} ({before / pages:.2%} -> {after / pages:.2%}); "
          f"{before - after} dropped as the brand's own site")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
