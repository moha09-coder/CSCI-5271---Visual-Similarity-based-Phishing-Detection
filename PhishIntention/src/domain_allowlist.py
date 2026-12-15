"""[PhishNet component] Brand official-domain allowlist for PhishIntention.

The authors' pipeline decides "same domain -> benign" with this test (eval_phishintention.py
line 199):

    tldextract.extract(url).domain not in matched_domain

`matched_domain` is the brand's entry in domain_map.pkl, which stores the *registrable name only*
(e.g. PayPal -> ['paypal']). So the check compares the page's registrable NAME ('paypal') and
ignores the TLD. Result: `paypal.com` (real) and `paypal.top` (attacker-owned) look identical to
it, and a page served on `paypal.top` is cleared as benign. The authors even left the TLD-aware
version commented out one line above (line 198).

This component closes that hole: it compares the page's full registrable domain (name + '.' + TLD,
e.g. 'paypal.top') against a per-brand allowlist of the brand's OFFICIAL domains (e.g.
{'paypal.com'}). Logo matches PayPal but the page is on paypal.top -> not an official domain ->
phish.

The allowlist is built from domain_map (name -> name.com by default) plus the curated overrides
below, and can be extended from official_domains.json next to this file. Nothing in the model code
is changed; this is applied in the wrapper after the logo match.
"""
import os, json, pickle

HERE = os.path.dirname(os.path.abspath(__file__))

# Brands the authors deliberately suppress when the domain does NOT match (parking / ambiguous),
# kept identical so we don't introduce new false positives for them.
SPECIAL_SUPPRESS = {'GoDaddy', 'Webmail Provider', 'Government of the United Kingdom'}

# Curated official domains for brands whose real domain is not simply <name>.com, or that own
# several. Keys are brand names as they appear in domain_map; values are registrable domains
# (name + TLD). The default rule (<name>.com for every name in domain_map[brand]) already covers
# paypal.com, microsoft.com/office.com/outlook.com/microsoftonline.com/bing.com, netflix.com,
# facebook.com, apple.com/icloud.com, amazon.com, etc.
OVERRIDES = {
    'Microsoft': {'microsoft.com', 'office.com', 'outlook.com', 'microsoftonline.com',
                  'live.com', 'bing.com', 'office365.com'},
    'Apple': {'apple.com', 'icloud.com'},
    'Facebook': {'facebook.com', 'fb.com', 'meta.com'},
    'Google': {'google.com', 'gmail.com', 'googlemail.com'},
    'DHL': {'dhl.com', 'dhl.de'},
    'Government of the United Kingdom': {'gov.uk'},
}


def build_allowlist(domain_map):
    """brand -> set of official registrable domains (name + TLD)."""
    al = {}
    for brand, names in domain_map.items():
        official = {f'{n}.com' for n in names}          # default: the .com of each stored name
        official |= OVERRIDES.get(brand, set())          # plus curated extras
        al[brand] = official
    # allow a JSON file to add/override entries without touching code
    fp = os.path.join(HERE, 'official_domains.json')
    if os.path.exists(fp):
        with open(fp) as f:
            for brand, doms in json.load(f).items():
                al.setdefault(brand, set()).update(doms)
    return al


def load_domain_map(path):
    with open(path, 'rb') as f:
        return pickle.load(f)


def reg_name(extract, url):
    """Registrable NAME only, e.g. 'paypal' for paypal.top  (what the original check uses)."""
    return extract(url).domain


def reg_full(extract, url):
    """Full registrable domain, e.g. 'paypal.top'  (name + TLD; what the new check uses)."""
    e = extract(url)
    return f'{e.domain}.{e.suffix}' if e.suffix else e.domain


def decide_original(brand, url, extract, domain_map):
    """Reproduce the authors' decision for an already logo-matched brand (lines 196-207).
    Returns True if the page is judged PHISH."""
    if brand is None:
        return False
    if reg_name(extract, url) in domain_map.get(brand, []):
        return False                                     # name matches -> benign
    return brand not in SPECIAL_SUPPRESS                 # not benign -> phish, except parked brands


def decide_allowlist(brand, url, extract, allowlist):
    """New TLD-aware decision for an already logo-matched brand.
    Returns True if the page is judged PHISH."""
    if brand is None:
        return False
    if reg_full(extract, url) in allowlist.get(brand, set()):
        return False                                     # official domain -> benign
    return brand not in SPECIAL_SUPPRESS                 # not official -> phish, except parked brands
