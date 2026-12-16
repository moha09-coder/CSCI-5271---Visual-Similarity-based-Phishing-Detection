"""
plot_combined.py - Bar chart of Phishpedia alone vs Phishpedia OR 1+ red flag, for each condition.
Reads analysis_combined/combined_per_page.csv (made by combine.py).

Usage:
    pixi run python plot_combined.py --per_page analysis_combined/combined_per_page.csv --out analysis_combined/fig_or_rule.png
"""
import argparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

BLUE, ORANGE, INK, INK2 = "#257de0", "#f47230", "#191919", "#666666"
SERIES = [("Phishpedia alone", "Phishpedia alone", BLUE),
          ("Phishpedia OR 1+ flag", "Phishpedia + URL/HTML red flags", ORANGE)]

ap = argparse.ArgumentParser()
ap.add_argument("--per_page", default="analysis_combined/combined_per_page.csv")
ap.add_argument("--out", default="analysis_combined/fig_or_rule.png")
args = ap.parse_args()

d = pd.read_csv(args.per_page)
d = d[d["label"] == "phish"]
conds = [c for c in ["clean", "remove", "recolor", "resize"] if c in set(d["edit_type"])]
names = {"clean": "Unedited", "remove": "Logo removed", "recolor": "Logo recolored", "resize": "Logo resized"}

fig, ax = plt.subplots(figsize=(6.4, 3.6), dpi=200)
w = 0.36
for j, (col, label, color) in enumerate(SERIES):
    xs = [i + (j - 0.5) * (w + 0.02) for i in range(len(conds))]
    vals = [d[d["edit_type"] == c][col].mean() * 100 for c in conds]
    ax.bar(xs, vals, w, color=color, label=label)
    for x, v in zip(xs, vals):
        ax.text(x, v + 1.5, f"{v:.0f}%", ha="center", fontsize=8, color=INK)
ax.set_xticks(range(len(conds)))
ax.set_xticklabels([names[c] for c in conds], color=INK)
ax.set_ylabel("Phishing pages caught (%)", color=INK2)
ax.set_ylim(0, 110)
ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.spines["left"].set_color("#cccccc")
ax.spines["bottom"].set_color("#cccccc")
ax.tick_params(colors=INK2, labelsize=8)
ax.yaxis.grid(True, color="#eeeeee")
ax.set_axisbelow(True)
fig.tight_layout()
fig.savefig(args.out)
print(f"Saved {args.out}")
