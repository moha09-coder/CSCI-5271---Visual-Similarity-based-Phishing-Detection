"""Demo for Brand-Lookup (Track 1): does the search-index signal suppress false positives without
letting real phishing through?

Small hand-built set, three kinds of case:
  legit_real  a brand on its canonical domain         -> should be 'legit' (don't flag)
  legit_alt   a brand on a real but less-obvious domain the logo pipeline's known-domain list may miss
              (this is where today's hard domain check false-positives) -> should be 'legit'
  phish       a lookalike / squatted domain            -> should be 'suspicious' (flag stands)

Expected outcome: suppress every legit_* case, keep every phish case. A legit_alt that does NOT get
suppressed is an honest limitation (Brand-Lookup only helps when the real domain actually ranks for the
brand name), not something we hide.

    python demo_brand_lookup.py            # uses the cache; --refresh to hit the search engine live
"""
import argparse

from brand_lookup import DDGS, lookup

# brand, domain, kind, note
CASES = [
    ("PayPal",    "paypal.com",                      "legit_real", "canonical"),
    ("PayPal",    "paypal-account-verify.com",       "phish",      "classic squat"),
    ("Microsoft", "microsoft.com",                   "legit_real", "canonical"),
    ("Microsoft", "micros0ft-login.com",             "phish",      "homoglyph 0-for-o"),
    ("Netflix",   "netflix.com",                     "legit_real", "canonical"),
    ("Netflix",   "netflix-billing-update.com",      "phish",      "lure subdomain-as-domain"),
    ("Chase",     "chase.com",                       "legit_real", "canonical"),
    ("Chase",     "secure-chase-verification.com",   "phish",      "squat"),
    ("Apple",     "apple.com",                       "legit_real", "canonical"),
    ("Apple",     "apple-id-locked.net",             "phish",      "squat"),
    ("Santander", "santander.com",                   "legit_alt",  "brand whose known-domain list is noted incomplete"),
    ("Adobe",     "adobe.com",                       "legit_real", "canonical"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="force live lookups and refresh the cache")
    ap.add_argument("--k", type=int, default=5)
    a = ap.parse_args()

    if DDGS is None and a.refresh:
        print("`ddgs` is not installed, cannot --refresh. Install: pip install ddgs tldextract\n")

    print(f"{'brand':11} {'domain':34} {'kind':11} {'verdict':14} {'expect':11} ok  src")
    print("-" * 96)
    n_legit_ok = n_legit = n_phish_ok = n_phish = n_unknown = 0
    for brand, domain, kind, _note in CASES:
        r = lookup(brand, domain, k=a.k, refresh=a.refresh)
        want = "suspicious" if kind == "phish" else "legit"
        v = r["verdict"]
        vshow = f"{v}" + (f" (#{r['rank']})" if r["rank"] else "")
        ok = "Y" if v == want else ("?" if v == "unknown" else "N")
        if kind == "phish":
            n_phish += 1
            n_phish_ok += v == "suspicious"
        else:
            n_legit += 1
            n_legit_ok += v == "legit"
        n_unknown += v == "unknown"
        print(f"{brand:11} {domain:34} {kind:11} {vshow:14} {want:11} {ok:3} {r['source']}")

    print("-" * 96)
    print(f"legit kept (false positives suppressed): {n_legit_ok}/{n_legit}")
    print(f"phishing still flagged (true positives kept): {n_phish_ok}/{n_phish}")
    if n_unknown:
        print(f"unknown (could not check -> flag stands, fail safe): {n_unknown}  "
              f"-- run with --refresh where there is internet, or `pip install ddgs`")
    if n_legit_ok == n_legit and n_phish_ok == n_phish:
        print("\nBrand-Lookup suppressed every legit domain and kept every phishing flag.")


if __name__ == "__main__":
    main()
