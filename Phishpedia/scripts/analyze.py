"""
analyze.py - Turn results.csv into the tables, charts and failure analysis for the paper.

Produces in --out (default: analysis/):
    summary.md               all tables, ready to copy into the paper
    detection_by_edit.csv    detection rate per logo edit, on the same pages
    failures.csv             every missed phishing page with its failure category and red flags
    red_flags_all.csv        red flags for every clean page (phishing and benign), for the false-alarm check
    fig_detection_by_edit.png
    fig_near_miss_hist.png

Usage (needs pandas, matplotlib, tldextract; pip install pandas matplotlib tldextract):
    python analyze.py --results results.csv --domain_map /path/to/Phishpedia/models/domain_map.pkl

--domain_map is Phishpedia's own brand -> domains list. It is used for the "brand name in URL"
and "look-alike domain" flags. Without it, a short built-in brand list is used.
"""
import argparse
import ipaddress
import os
import pickle
import re
from urllib.parse import urlparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import tldextract  # noqa: E402

EXTRACT = tldextract.TLDExtract(suffix_list_urls=())  # offline: uses the bundled suffix list

BLUE, ORANGE, INK, INK2 = "#257de0", "#f47230", "#191919", "#666666"

FALLBACK_BRANDS = {
    "paypal": ["paypal.com"], "microsoft": ["microsoft.com", "live.com", "office.com", "outlook.com"],
    "apple": ["apple.com", "icloud.com"], "amazon": ["amazon.com"], "facebook": ["facebook.com"],
    "netflix": ["netflix.com"], "google": ["google.com"], "chase": ["chase.com"],
    "wellsfargo": ["wellsfargo.com"], "bankofamerica": ["bankofamerica.com"], "dhl": ["dhl.com"],
    "adobe": ["adobe.com"], "instagram": ["instagram.com"], "linkedin": ["linkedin.com"],
    "dropbox": ["dropbox.com"], "docusign": ["docusign.com"], "yahoo": ["yahoo.com"],
    "coinbase": ["coinbase.com"], "steam": ["steampowered.com", "steamcommunity.com"],
}
FREE_HOSTS = ("000webhostapp.com", "weebly.com", "wixsite.com", "firebaseapp.com", "web.app",
              "github.io", "glitch.me", "netlify.app", "vercel.app", "ngrok.io", "ngrok-free.app",
              "r2.dev", "workers.dev", "pages.dev", "blogspot.com", "sites.google.com",
              "herokuapp.com", "repl.co", "webflow.io", "square.site", "godaddysites.com")
# Well-known real sites that are not in Phishpedia's brand list, so they are never called look-alikes.
POPULAR = {"google", "youtube", "wikipedia", "reddit", "yahoo", "bing", "ebay", "walmart", "target", "bestbuy",
           "nytimes", "weather", "espn", "imdb", "github", "stackoverflow", "dropbox", "adobe", "spotify",
           "twitch", "pinterest", "etsy", "chase", "bankofamerica", "fedex", "instagram", "microsoftonline",
           "steampowered", "usbank", "wellsfargo", "linkedin", "netflix", "amazon", "apple", "paypal",
           "facebook", "microsoft", "office", "outlook", "live", "zoom", "tiktok", "whatsapp"}
CHEAP_TLDS = {"xyz", "top", "tk", "ml", "ga", "cf", "gq", "icu", "cyou", "buzz", "monster",
              "rest", "sbs", "click", "link", "live", "online", "site", "support", "info"}


# ---------------------------------------------------------------- brand data
def load_brands(path):
    if path and os.path.exists(path):
        with open(path, "rb") as f:
            dm = pickle.load(f)  # your own Phishpedia install's file
        brands = {}
        for b, doms in dm.items():
            key = re.sub(r"[^a-z0-9]", "", str(b).lower())
            if len(key) >= 4:
                brands[key] = [d.lower() for d in doms]
        return brands
    return FALLBACK_BRANDS


def lev(a, b):
    if abs(len(a) - len(b)) > 2:
        return 99
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


# ---------------------------------------------------------------- red flags
def url_flags(url, brands, brand_domain_parts):
    flags = {}
    u = url if "://" in url else "http://" + url
    p = urlparse(u)
    host = (p.hostname or "").lower()
    ext = EXTRACT(host)
    reg = f"{ext.domain}.{ext.suffix}" if ext.suffix else ext.domain
    sub = ext.subdomain
    rest = (sub + " " + p.path + " " + p.query).lower()

    try:
        ipaddress.ip_address(host)
        flags["ip_address_host"] = True
    except ValueError:
        flags["ip_address_host"] = False
    flags["at_sign_in_url"] = "@" in p.netloc
    flags["no_https"] = p.scheme != "https"
    flags["free_hosting"] = any(host == h or host.endswith("." + h) for h in FREE_HOSTS)
    flags["cheap_tld"] = ext.suffix.split(".")[-1] in CHEAP_TLDS
    flags["many_subdomains_or_hyphens"] = (len([s for s in sub.split(".") if s]) >= 3) or host.count("-") >= 3

    in_url = False
    for b, doms in brands.items():
        if b in re.sub(r"[^a-z0-9 /]", "", rest) and reg not in doms:
            in_url = True
            break
    flags["brand_name_outside_domain"] = in_url

    look = False
    known = set(brand_domain_parts)
    # A domain that is itself a known brand name (paypal, steampowered, ...) is not a look-alike.
    if ext.domain and len(ext.domain) >= 5 and reg and ext.domain not in known:
        for part in brand_domain_parts:
            max_edits = 1 if len(part) < 8 else 2  # short names: only one changed letter counts
            if part != ext.domain and len(part) >= 5 and lev(ext.domain, part) <= max_edits:
                look = True
                break
            # brand glued to other words with a hyphen or digits, e.g. paypal-secure, apple-id-verify, netflix2020.
            # Plain compounds (microsoftonline, steampowered) are left out: real companies use those too.
            if (len(part) >= 5 and part in ext.domain and part != ext.domain
                    and ("-" in ext.domain or re.search(r"\d", ext.domain))):
                look = True
                break
    flags["lookalike_domain"] = look
    return flags, reg


FORM_RE = re.compile(r"<form\b[^>]*>", re.I | re.S)
ACTION_RE = re.compile(r"action\s*=\s*[\"']([^\"']*)[\"']", re.I)
PASS_RE = re.compile(r"<input\b[^>]*type\s*=\s*[\"']?password", re.I)


def html_flags(html_path, reg):
    flags = {"password_field": False, "form_posts_offsite": False, "html_available": False}
    if not html_path or not os.path.exists(html_path):
        return flags
    with open(html_path, encoding="utf-8", errors="ignore") as f:
        html = f.read(2_000_000)
    flags["html_available"] = True
    flags["password_field"] = bool(PASS_RE.search(html))
    for form in FORM_RE.findall(html):
        m = ACTION_RE.search(form)
        if not m:
            continue
        act = m.group(1).strip()
        if act.startswith(("http://", "https://", "//")):
            h = urlparse(act if not act.startswith("//") else "http:" + act).hostname or ""
            e = EXTRACT(h)
            if f"{e.domain}.{e.suffix}" != reg:
                flags["form_posts_offsite"] = True
    return flags


FLAG_COLS = ["ip_address_host", "at_sign_in_url", "no_https", "free_hosting", "cheap_tld",
             "many_subdomains_or_hyphens", "brand_name_outside_domain", "lookalike_domain",
             "password_field", "form_posts_offsite"]
# password_field alone is not suspicious (real login pages have one), so it does not count toward any_red_flag
STRONG_FLAGS = [c for c in FLAG_COLS if c != "password_field"]


def add_flags(df, brands):
    parts = sorted({EXTRACT(d).domain for doms in brands.values() for d in doms if EXTRACT(d).domain}
                   | set(POPULAR))
    recs = []
    for _, r in df.iterrows():
        uf, reg = url_flags(str(r["url"]), brands, parts)
        hf = html_flags(os.path.join(str(r["sample_dir"]), "html.txt"), reg)
        recs.append({**uf, **hf})
    fl = pd.DataFrame(recs, index=df.index)
    out = pd.concat([df, fl], axis=1)
    out["any_red_flag"] = out[STRONG_FLAGS].any(axis=1)
    return out


# ---------------------------------------------------------------- failure categories
def failure_category(r, thr, near):
    if r["logo_detected"] != 1:
        return "no_logo_detected"
    s = r["similarity"]
    if pd.isna(s):
        return "no_score"
    if s >= thr:
        return "matched_brand_but_domain_judged_consistent"
    if s >= thr - near:
        return f"near_miss (within {near} of cutoff)"
    return "low_similarity"


def pct(a, b):
    return f"{a}/{b} ({100 * a / b:.1f}%)" if b else "0/0"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--domain_map", default=None)
    ap.add_argument("--out", default="analysis")
    ap.add_argument("--near", type=float, default=0.10, help="How close to the cutoff counts as a near miss")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    df = pd.read_csv(args.results)
    df = df[df["error"].isna() | (df["error"] == "")].copy()
    df["prediction"] = pd.to_numeric(df["prediction"], errors="coerce").fillna(0).astype(int)
    df["logo_detected"] = pd.to_numeric(df["logo_detected"], errors="coerce").fillna(0).astype(int)
    df["similarity"] = pd.to_numeric(df["similarity"], errors="coerce")
    thr = float(df["threshold"].iloc[0])
    if df["threshold"].nunique() > 1:
        print("WARNING: results contain more than one threshold. Rerun so every row uses the same cutoff.")

    brands = load_brands(args.domain_map)
    md = [f"# Phishpedia results\n\nLogo-match cutoff: **{thr}**. Near-miss band: {thr - args.near:.2f} to {thr}.\n"]

    # ---- 1. baseline
    clean = df[df["edit_type"] == "clean"]
    ph, bn = clean[clean["label"] == "phish"], clean[clean["label"] == "benign"]
    tp, fp = int(ph["prediction"].sum()), int(bn["prediction"].sum())
    md.append("## 1. Baseline (unedited pages)\n")
    md.append("| Metric | Value |\n|---|---|")
    md.append(f"| Phishing pages caught (detection rate) | {pct(tp, len(ph))} |")
    md.append(f"| Benign pages wrongly flagged (false-positive rate) | {pct(fp, len(bn))} |")
    md.append(f"| Phishing pages with a logo found | {pct(int(ph['logo_detected'].sum()), len(ph))} |")
    if len(ph) and len(bn):
        prec = tp / (tp + fp) if tp + fp else 0
        rec = tp / len(ph)
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0
        md.append(f"| Precision / Recall / F1 | {prec:.3f} / {rec:.3f} / {f1:.3f} |")
    md.append("")

    # ---- 2. logo edits, on the same pages
    edits = [e for e in df["edit_type"].unique() if e != "clean"]
    rows = []
    if edits:
        md.append("## 2. Detection after logo edits (same pages before and after)\n")
        md.append("Each row compares the edited pages with the *same* pages unedited, so the difference is caused by the edit alone.\n")
        md.append("| Edit | Pages | Caught before edit | Caught after edit | Change |\n|---|---|---|---|---|")
        base = ph.set_index("sample_id")["prediction"]
        for e in edits:
            ed = df[(df["edit_type"] == e) & (df["label"] == "phish")].set_index("sample_id")["prediction"]
            ids = ed.index.intersection(base.index)
            n, b, a = len(ids), int(base[ids].sum()), int(ed[ids].sum())
            rows.append(dict(edit=e, pages=n, caught_before=b, caught_after=a,
                             rate_before=b / n if n else 0, rate_after=a / n if n else 0))
            md.append(f"| {e} | {n} | {pct(b, n)} | {pct(a, n)} | {100 * (a - b) / n if n else 0:+.1f} pts |")
        md.append("")
        pd.DataFrame(rows).to_csv(os.path.join(args.out, "detection_by_edit.csv"), index=False)

        # chart: grouped bars, before vs after, one pair per edit
        r = pd.DataFrame(rows)
        fig, ax = plt.subplots(figsize=(1.6 + 1.3 * len(r), 3.6), dpi=200)
        x = range(len(r))
        w = 0.36
        ax.bar([i - w / 2 - 0.01 for i in x], r["rate_before"] * 100, w, color=BLUE, label="Before edit")
        ax.bar([i + w / 2 + 0.01 for i in x], r["rate_after"] * 100, w, color=ORANGE, label="After edit")
        for i, (b0, a0) in enumerate(zip(r["rate_before"], r["rate_after"])):
            ax.text(i + w / 2 + 0.01, a0 * 100 + 1.5, f"{a0 * 100:.0f}%", ha="center", fontsize=8, color=INK)
        ax.set_xticks(list(x))
        ax.set_xticklabels(r["edit"], color=INK)
        ax.set_ylabel("Phishing pages caught (%)", color=INK2)
        ax.set_ylim(0, 105)
        ax.set_title("Phishpedia detection before and after logo edits", fontsize=10, color=INK, loc="left")
        ax.legend(frameon=False, fontsize=8, loc="upper right")
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.spines["left"].set_color("#cccccc")
        ax.spines["bottom"].set_color("#cccccc")
        ax.tick_params(colors=INK2, labelsize=8)
        ax.yaxis.grid(True, color="#eeeeee")
        ax.set_axisbelow(True)
        fig.tight_layout()
        fig.savefig(os.path.join(args.out, "fig_detection_by_edit.png"))
        plt.close(fig)

    # ---- 3. failures + red flags
    flagged = add_flags(clean, brands)
    flagged.to_csv(os.path.join(args.out, "red_flags_all.csv"), index=False)

    allph = df[df["label"] == "phish"].copy()
    miss = allph[allph["prediction"] == 0].copy()
    miss["failure_category"] = miss.apply(lambda r: failure_category(r, thr, args.near), axis=1)
    miss = add_flags(miss, brands)
    miss.to_csv(os.path.join(args.out, "failures.csv"), index=False)

    sec = 3 if edits else 2
    md.append(f"## {sec}. Why Phishpedia missed phishing pages\n")
    tab = miss.groupby(["edit_type", "failure_category"]).size().unstack(fill_value=0)
    md.append(tab.to_markdown() if hasattr(tab, "to_markdown") else tab.to_string())
    md.append("\n*no_logo_detected*: the logo detector found nothing. *near_miss*: a logo was matched to a brand, "
              "but the score fell just under the cutoff. *low_similarity*: the best match was far from any known brand "
              "(often the target brand is not in the reference list, or the wrong region was picked as the logo). "
              "Open the screenshots for a sample of each to confirm.\n")

    # ---- 4. red flags on misses vs benign (the case for combining detectors)
    md.append(f"## {sec + 1}. Non-visual red flags on the pages Phishpedia missed\n")
    md.append("If most misses have a URL/HTML red flag, but few benign pages do, a URL/HTML detector could "
              "catch what the visual detector misses. Benign rates are shown so the comparison is fair.\n")
    mc = miss[miss["edit_type"] == "clean"]
    bfl = flagged[flagged["label"] == "benign"]
    if edits:
        md.append("| Red flag | Missed phishing, unedited | Missed phishing, unedited + edited | Benign pages |\n|---|---|---|---|")
    else:
        md.append("| Red flag | Missed phishing, unedited | Benign pages |\n|---|---|---|")
    for c in STRONG_FLAGS + ["any_red_flag"]:
        mid = f" {pct(int(miss[c].sum()), len(miss))} |" if edits else ""
        md.append(f"| {c} | {pct(int(mc[c].sum()), len(mc))} |{mid} {pct(int(bfl[c].sum()), len(bfl))} |")
    md.append("\nThe `password_field` flag is reported in failures.csv but not counted above, since real login pages have one too.\n")

    # ---- near-miss histogram
    s_clean = miss[(miss["edit_type"] == "clean") & miss["similarity"].notna()]["similarity"]
    s_edit = miss[(miss["edit_type"] != "clean") & miss["similarity"].notna()]["similarity"]
    panels = [(n, v, c) for n, v, c in (("Missed, unedited", s_clean, BLUE), ("Missed, logo edited", s_edit, ORANGE)) if len(v)]
    if panels:
        fig, axes = plt.subplots(len(panels), 1, figsize=(6, 1.9 + 1.5 * len(panels)), dpi=200, sharex=True, squeeze=False)
        bins = [i / 40 for i in range(0, 41)]
        for ax, (name, vals, col) in zip(axes[:, 0], panels):
            ax.hist(vals, bins=bins, color=col, edgecolor="white", linewidth=1)
            ax.axvline(thr, color=INK, linewidth=1.2, linestyle="--")
            ax.text(thr - 0.01, ax.get_ylim()[1] * 0.92, f"cutoff {thr}", fontsize=8, color=INK, va="top", ha="right",
                    bbox=dict(facecolor="white", edgecolor="none", pad=1))
            ax.set_title(f"{name} (n={len(vals)})", fontsize=9, color=INK, loc="left")
            ax.set_ylabel("Pages", color=INK2, fontsize=8)
            for sp in ("top", "right"):
                ax.spines[sp].set_visible(False)
            ax.tick_params(colors=INK2, labelsize=8)
        axes[-1, 0].set_xlabel("Best logo-match score", color=INK2)
        fig.suptitle("How close Phishpedia's misses came to the cutoff", fontsize=10, color=INK, x=0.02, ha="left")
        fig.tight_layout()
        fig.savefig(os.path.join(args.out, "fig_near_miss_hist.png"))
        plt.close(fig)

    with open(os.path.join(args.out, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print("\n".join(md))
    print(f"\nWrote tables and figures to {args.out}/")


if __name__ == "__main__":
    main()
