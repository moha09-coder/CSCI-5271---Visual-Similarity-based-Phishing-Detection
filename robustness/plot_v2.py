"""Figure + table for the v2 realistic-attack results (PhishIntention logo-matcher).

Reads results/pi_v2.csv + results/emd_v2.csv + manifests/v2_squat.csv. Produces
results/figures/v2_realistic_ranking.png and prints a per-variant table grouped by attack family.
All v2 attacks preserve human-perceived brand identity (REALISTIC_RESEARCH.md), so a low logo-match
here = a realistic, human-invisible evasion.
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


def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def brand_match(pred, truth):
    p, t = norm(pred), norm(truth)
    return bool(p) and bool(t) and (p == t or (len(t) >= 4 and (t in p or p in t)))


man = pd.read_csv(os.path.join(HERE, "manifests", "v2_squat.csv"))
truth = man.set_index("scr_path")["brand"].to_dict()

pi = pd.read_csv(os.path.join(HERE, "results", "pi_v2.csv"))
pi["variant"] = pi.scr_path.str.split("/").str[0]
pi["logo_match"] = pi["logo0_brand"].notna()
pi["truth"] = pi.scr_path.map(truth)
pi["brand_correct"] = pi.apply(lambda r: r.logo_match and brand_match(r.get("logo0_brand"), r.truth), axis=1)
pi["detect"] = pi["pi_phish"] == 1
g = pi.groupby("variant").agg(logo_match=("logo_match", "mean"), brandID=("brand_correct", "mean"),
                              detect=("detect", "mean"))

emd = pd.read_csv(os.path.join(HERE, "results", "emd_v2.csv"))
emd["variant"] = emd.scr_path.str.split("/").str[0]
emd["det"] = pd.to_numeric(emd.pred_score, errors="coerce").fillna(0) >= 0.94
g["emd_detect"] = emd.groupby("variant")["det"].mean()

base = g.loc["original", "logo_match"]
FAMILY = {"v2_font": "font", "v2_case": "case", "v2_bold": "style", "v2_italic": "style",
          "v2_letterspacing": "style", "v2_homoglyph": "homoglyph", "v2_recolor": "recolor",
          "v2_samebrand": "variant", "v2_trustbadge": "add", "v2_logo_addtext": "add"}


def fam(v):
    for k, name in FAMILY.items():
        if v.startswith(k):
            return name
    return "other"


# ---- print table ----
print(f"\nbaseline (original): logo_match={base:.0%}  brandID={g.loc['original','brandID']:.0%}  "
      f"detect={g.loc['original','detect']:.0%}  EMD={g.loc['original','emd_detect']:.0%}\n")
print(f"{'variant':24s} {'family':9s} {'PI logo-match':13s} {'PI brandID':11s} {'PI detect':10s} {'EMD det':8s}")
for v in g.sort_values("logo_match").index:
    if v == "original":
        continue
    r = g.loc[v]
    print(f"{v:24s} {fam(v):9s} {r.logo_match:11.0%}   {r.brandID:9.0%}   {r.detect:8.0%}   {r.emd_detect:6.0%}")

# ---- figure ----
rank = g.drop(index=["original"]).sort_values("logo_match")
famcol = {"font": "#c0392b", "case": "#e67e22", "style": "#d35400", "homoglyph": "#8e44ad",
          "recolor": "#2980b9", "variant": "#16a085", "add": "#7f8c8d", "other": "#95a5a6"}
fig, ax = plt.subplots(figsize=(9, 9))
ax.barh(range(len(rank)), rank.logo_match * 100, color=[famcol[fam(v)] for v in rank.index])
ax.set_yticks(range(len(rank)))
ax.set_yticklabels(rank.index, fontsize=8)
ax.axvline(base * 100, ls="--", c="k", lw=1, label=f"baseline {base:.0%}")
ax.invert_yaxis()
ax.set_xlabel("PhishIntention logo-match after manipulation (%)  — all are human-invisible; lower = stronger evasion")
ax.set_title("Realistic (human-invisible) attacks vs PhishIntention logo-matcher")
handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in famcol.values()]
ax.legend(handles + [plt.Line2D([0], [0], ls="--", c="k")], list(famcol) + [f"baseline {base:.0%}"],
          fontsize=8, ncol=2)
ax.grid(axis="x", alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "v2_realistic_ranking.png"), dpi=130)
print(f"\nwrote {os.path.join(FIG, 'v2_realistic_ranking.png')}")
