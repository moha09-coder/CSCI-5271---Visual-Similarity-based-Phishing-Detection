"""
combine.py - Test whether combining Phishpedia with simple URL/HTML red flags detects more phishing
than Phishpedia alone, on unedited pages and on logo-edited pages.

Logo edits change only the screenshot, so each edited page gets the same URL/HTML red flags as its
unedited version (matched by sample_id).

Usage (from the Phishpedia folder, with analyze.py in the same folder):
    pixi run python combine.py --results results.csv --domain_map models/domain_map.pkl --out analysis_combined

Output in --out:
    combined_summary.md       tables for the paper
    combined_per_page.csv     every page with Phishpedia's verdict, its flags and each rule's verdict
    fig_combined_detection.png
"""
import argparse
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

import analyze  # same folder: reuses the red-flag rules, so results match analyze.py exactly

INK, INK2 = analyze.INK, analyze.INK2
COLORS = {"Phishpedia alone": analyze.BLUE,
          "Phishpedia OR 2+ flags": analyze.ORANGE,
          "Phishpedia OR (near-miss logo AND 1+ flag)": "#2f9e6e"}


def rules(df, thr, near):
    """Each rule returns 1 (phishing) or 0. All rules were fixed in advance, not tuned on these results."""
    pp = df["prediction"] == 1
    n = df["n_flags"]
    near_logo = df["similarity"].fillna(0) >= thr - near  # a logo that almost matched a brand
    return {
        "Phishpedia alone": pp,
        "Red flags alone (1+ flag)": n >= 1,
        "Phishpedia OR 1+ flag": pp | (n >= 1),
        "Phishpedia OR 2+ flags": pp | (n >= 2),
        "Phishpedia OR (near-miss logo AND 1+ flag)": pp | (near_logo & (n >= 1)),
        "Phishpedia AND 1+ flag (veto)": pp & (n >= 1),
    }


def pct(a, b):
    return f"{a}/{b} ({100 * a / b:.1f}%)" if b else "n/a"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--domain_map", default=None)
    ap.add_argument("--out", default="analysis_combined")
    ap.add_argument("--near", type=float, default=0.10)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    df = pd.read_csv(args.results)
    df = df[df["error"].isna() | (df["error"] == "")].copy()
    df["prediction"] = pd.to_numeric(df["prediction"], errors="coerce").fillna(0).astype(int)
    df["similarity"] = pd.to_numeric(df["similarity"], errors="coerce")
    thr = float(df["threshold"].iloc[0])

    # Red flags from the unedited pages, then copied to the edited versions of the same page
    brands = analyze.load_brands(args.domain_map)
    clean = df[df["edit_type"] == "clean"]
    flags = analyze.add_flags(clean, brands)[["sample_id", "label"] + analyze.FLAG_COLS]
    flags["n_flags"] = flags[analyze.STRONG_FLAGS].sum(axis=1)
    df = df.merge(flags, on=["sample_id", "label"], how="left")
    df["n_flags"] = df["n_flags"].fillna(0).astype(int)

    verdicts = rules(df, thr, args.near)
    for name, v in verdicts.items():
        df[name] = v.astype(int)
    df.to_csv(os.path.join(args.out, "combined_per_page.csv"), index=False)

    benign = df[(df["label"] == "benign") & (df["edit_type"] == "clean")]
    conditions = ["clean"] + [e for e in ["remove", "recolor", "resize"] if e in set(df["edit_type"])]
    conditions += [e for e in df["edit_type"].unique() if e not in conditions]

    md = ["# Phishpedia combined with URL/HTML red flags\n",
          f"Logo-match threshold {thr}. 'Near-miss logo' = similarity of at least {thr - args.near:.2f}. "
          "Red flags exclude `password_field`, since real login pages have one too. "
          "Edited pages reuse their unedited page's flags, because the edits change only the screenshot.\n"]

    # ---- Table 1: unedited pages, full metrics
    md.append("## 1. Unedited pages\n")
    md.append("| Rule | Phishing caught | Benign wrongly flagged | Precision | Recall | F1 |\n|---|---|---|---|---|---|")
    ph = df[(df["label"] == "phish") & (df["edit_type"] == "clean")]
    for name in verdicts:
        tp, fp = int(ph[name].sum()), int(benign[name].sum())
        prec = tp / (tp + fp) if tp + fp else 0
        rec = tp / len(ph) if len(ph) else 0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0
        md.append(f"| {name} | {pct(tp, len(ph))} | {pct(fp, len(benign))} | {prec:.3f} | {rec:.3f} | {f1:.3f} |")
    md.append("")

    # ---- Table 2: detection per logo edit, same pages in every column
    md.append("## 2. Phishing caught after logo edits\n")
    md.append("Benign pages are not edited, so each rule's false-positive rate is the same as in table 1.\n")
    md.append("| Rule | " + " | ".join(conditions) + " |\n|---|" + "---|" * len(conditions))
    rate = {}
    for name in verdicts:
        cells = []
        for c in conditions:
            sub = df[(df["label"] == "phish") & (df["edit_type"] == c)]
            k = int(sub[name].sum())
            rate[(name, c)] = k / len(sub) if len(sub) else 0
            cells.append(pct(k, len(sub)))
        md.append(f"| {name} | " + " | ".join(cells) + " |")
    md.append("")

    # ---- Table 3: pages Phishpedia missed that a combined rule recovered
    md.append("## 3. Phishing pages Phishpedia missed that the combination caught\n")
    md.append("| Rule | " + " | ".join(conditions) + " |\n|---|" + "---|" * len(conditions))
    for name in [n for n in verdicts if n.startswith("Phishpedia OR")]:
        cells = []
        for c in conditions:
            sub = df[(df["label"] == "phish") & (df["edit_type"] == c) & (df["Phishpedia alone"] == 0)]
            cells.append(pct(int(sub[name].sum()), len(sub)))
        md.append(f"| {name} | " + " | ".join(cells) + " |")
    md.append("")

    # ---- Table 4: Phishpedia's false positives
    fpp = benign[benign["Phishpedia alone"] == 1]
    md.append("## 4. Phishpedia's false positives under each rule\n")
    md.append("| Site | " + " | ".join(verdicts) + " |\n|---|" + "---|" * len(verdicts))
    for _, r in fpp.iterrows():
        md.append(f"| {r['url'][:45]} | " + " | ".join("flagged" if r[n] else "cleared" for n in verdicts) + " |")
    md.append("")

    md.append("## Notes\n")
    md.append("- The rules were chosen in advance and not tuned on these results, but they are tested on the same "
              "small dataset they describe. Treat the numbers as evidence that combining helps, not as a "
              "measured detection rate for a deployed system.")
    md.append("- The red flags are simple keyword and URL rules, not a trained URL/HTML detector.")

    with open(os.path.join(args.out, "combined_summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print("\n".join(md))

    # ---- Figure: detection per condition for three rules
    shown = list(COLORS)
    fig, ax = plt.subplots(figsize=(1.8 + 1.7 * len(conditions), 3.8), dpi=200)
    w = 0.26
    for j, name in enumerate(shown):
        xs = [i + (j - 1) * (w + 0.02) for i in range(len(conditions))]
        vals = [rate[(name, c)] * 100 for c in conditions]
        ax.bar(xs, vals, w, color=COLORS[name], label=name)
        for x, v in zip(xs, vals):
            ax.text(x, v + 1.5, f"{v:.0f}", ha="center", fontsize=7, color=INK)
    ax.set_xticks(range(len(conditions)))
    ax.set_xticklabels(["unedited" if c == "clean" else f"logo {c}" for c in conditions], color=INK)
    ax.set_ylabel("Phishing pages caught (%)", color=INK2)
    ax.set_ylim(0, 112)
    ax.set_title("Phishpedia alone vs combined with URL/HTML red flags", fontsize=10, color=INK, loc="left")
    ax.legend(frameon=False, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color("#cccccc")
    ax.spines["bottom"].set_color("#cccccc")
    ax.tick_params(colors=INK2, labelsize=8)
    ax.yaxis.grid(True, color="#eeeeee")
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(os.path.join(args.out, "fig_combined_detection.png"))
    plt.close(fig)
    print(f"\nWrote tables and figure to {args.out}/")


if __name__ == "__main__":
    main()
