"""Figures for the robustness study, from results/robustness_summary.csv.

Produces results/figures/:
  - dose_response.png : PhishIntention logo-match vs intensity for each swept family (+ EMD overlay)
  - evasion_ranking.png : manipulations ranked by how far they drop PhishIntention's logo match
  - emd_vs_pi.png : EMD detection vs PhishIntention logo-match per manipulation (the asymmetry)
"""
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "results", "figures")
os.makedirs(FIG, exist_ok=True)
SWEEP_RE = re.compile(r"^(hue|rotate|scale|resize|blur|downscale|jpeg|noise|font)_(\d+p?\d*)$")

d = pd.read_csv(os.path.join(HERE, "results", "robustness_summary.csv")).set_index("variant")
mine = d[~d.index.str.startswith("authors_")]
base_lm = mine.loc["original", "pi_logo_match"]


def lvl(v):
    m = SWEEP_RE.match(v)
    return (m.group(1), float(m.group(2).replace("p", "."))) if m else (None, None)


# ---- 1. dose-response ----
fams = {}
for v in mine.index:
    f, x = lvl(v)
    if f:
        fams.setdefault(f, []).append((x, mine.loc[v, "pi_logo_match"], mine.loc[v, "emd_detect"]))
fig, ax = plt.subplots(figsize=(9, 5.5))
for f in sorted(fams):
    pts = sorted(fams[f])
    xs = [p[0] for p in pts]
    ax.plot(range(len(xs)), [p[1] * 100 for p in pts], marker="o", label=f)
    ax.set_xticks(range(max(len(v) for v in fams.values())))
ax.axhline(base_lm * 100, ls="--", c="gray", lw=1, label=f"baseline {base_lm:.0%}")
ax.axhline(83, ls=":", c="red", lw=1, label="match threshold region")
ax.set_ylabel("PhishIntention logo-match rate (%)")
ax.set_xlabel("intensity step (low -> high within each family)")
ax.set_title("PhishIntention logo-matcher vs manipulation intensity (our 110-brand set)")
ax.legend(ncol=2, fontsize=8)
ax.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "dose_response.png"), dpi=130)
plt.close(fig)

# ---- 2. evasion ranking ----
rank = mine.drop(index=["original"]).sort_values("pi_logo_match")
fig, ax = plt.subplots(figsize=(8, 11))
colors = ["#c0392b" if v < 0.2 else "#e67e22" if v < 0.45 else "#27ae60" for v in rank["pi_logo_match"]]
ax.barh(range(len(rank)), rank["pi_logo_match"] * 100, color=colors)
ax.set_yticks(range(len(rank)))
ax.set_yticklabels(rank.index, fontsize=7)
ax.axvline(base_lm * 100, ls="--", c="gray", label=f"baseline {base_lm:.0%}")
ax.set_xlabel("logo-match rate after manipulation (%)  — lower = stronger evasion")
ax.set_title("Manipulations ranked by PhishIntention logo-matcher evasion")
ax.invert_yaxis()
ax.legend()
ax.grid(axis="x", alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "evasion_ranking.png"), dpi=130)
plt.close(fig)

# ---- 3. EMD vs PI asymmetry ----
key = ["original", "elimination", "replace_logo", "blur_9", "rotate_45", "hue_90", "grayscale",
       "case_upper", "omission_icon", "downscale_0p125", "jpeg_10", "scale_1p5", "flip_h", "noise_30"]
key = [k for k in key if k in mine.index]
fig, ax = plt.subplots(figsize=(11, 5.5))
x = range(len(key))
ax.bar([i - 0.2 for i in x], [mine.loc[k, "emd_detect"] * 100 for k in key], 0.4, label="EMD detection", color="#2980b9")
ax.bar([i + 0.2 for i in x], [mine.loc[k, "pi_logo_match"] * 100 for k in key], 0.4, label="PhishIntention logo-match", color="#c0392b")
ax.set_xticks(list(x))
ax.set_xticklabels(key, rotation=45, ha="right", fontsize=8)
ax.set_ylabel("%")
ax.set_title("Logo manipulations devastate PhishIntention but not EMD (disjoint failure modes)")
ax.legend()
ax.grid(axis="y", alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "emd_vs_pi.png"), dpi=130)
plt.close(fig)

print("wrote:", ", ".join(sorted(os.listdir(FIG))))
