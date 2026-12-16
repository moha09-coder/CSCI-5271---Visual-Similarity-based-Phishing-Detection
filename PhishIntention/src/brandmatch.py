import re
# Self-contained brand-name matching (no external utils dependency): normalise to the first
# alphanumeric token and fold a few known aliases.
ALIAS = {'meta': 'facebook', 'outlook': 'microsoft', 'office365': 'microsoft', 'hotmail': 'microsoft', 'bing': 'microsoft'}
def key(b):
    w = re.findall(r'[a-z0-9]+', str(b).lower())
    if not w: return ''
    k = w[0]
    return ALIAS.get(k, k)
def same(a, b):
    return a is not None and str(a) not in ('nan', 'None', '') and key(a) == key(b)
