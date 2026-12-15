"""[PhishNet component] Domain check for PhishZoo.

The authors' PhishZoo flags a page whenever a gated brand's logo score passes the threshold
(`phish = bool(g)`); it never checks the page's domain. That is why it also flags ~82% of
legitimate brand pages (a real brand's own logo on the real site scores high). It even computes a
domain-consistency flag (`dom_match`) but does not use it in the verdict.

This component adds the missing check: if PhishZoo matches brand X but the page is actually on X's
official domain, clear it (benign) instead of flagging. Official domains come from a per-brand
allowlist (name + TLD), built from domain_map (default <name>.com) plus curated multi-domain brands
-- the same idea used for PhishIntention, so both detectors share one notion of "official domain".
"""
import os, json, pickle
import tldextract

HERE = os.path.dirname(os.path.abspath(__file__))

OVERRIDES = {
    'Microsoft': {'microsoft.com', 'office.com', 'outlook.com', 'microsoftonline.com',
                  'live.com', 'bing.com', 'office365.com'},
    'Apple': {'apple.com', 'icloud.com'},
    'Facebook': {'facebook.com', 'fb.com', 'meta.com'},
    'Google': {'google.com', 'gmail.com', 'googlemail.com'},
    'DHL': {'dhl.com', 'dhl.de'},
}


def make_extract():
    """tldextract that uses the bundled public-suffix snapshot (no network)."""
    try:
        return tldextract.TLDExtract(suffix_list_urls=())
    except Exception:
        return tldextract.extract


def build_allowlist(domain_map):
    """brand -> set of official registrable domains (name + TLD)."""
    al = {}
    for brand, names in domain_map.items():
        official = {f'{n}.com' for n in names}
        official |= OVERRIDES.get(brand, set())
        al[brand] = official
    fp = os.path.join(HERE, 'official_domains.json')
    if os.path.exists(fp):
        with open(fp) as f:
            for brand, doms in json.load(f).items():
                al.setdefault(brand, set()).update(doms)
    return al


def load_domain_map(path):
    with open(path, 'rb') as f:
        return pickle.load(f)


def reg_full(extract, url):
    """Full registrable domain with TLD, e.g. 'paypal.top'. Accepts a bare host or a full url."""
    e = extract(str(url))
    return f'{e.domain}.{e.suffix}' if e.suffix else e.domain


def is_official(brand, url, extract, allowlist):
    """True if the page's domain is one of the brand's official domains."""
    if not brand:
        return False
    return reg_full(extract, url) in allowlist.get(brand, set())


def global_official_set(allowlist):
    """Union of every brand's official domains -- 'is this a known legitimate brand site?'."""
    s = set()
    for doms in allowlist.values():
        s |= doms
    return s


def on_any_official(url, extract, global_set):
    """True if the page is hosted on ANY protected brand's official domain.

    PhishZoo's false positives are mostly WRONG-brand matches (a legitimate site matched to some
    other brand's logo), so a brand-specific check can't clear them. But a page served on a known
    official domain is a real brand site and should not be flagged, whatever the logo matcher
    guessed. A phishing page cannot be hosted on an official domain, so recall is unaffected.
    """
    return reg_full(extract, url) in global_set
