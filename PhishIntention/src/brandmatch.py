import os
import re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from utils import brand_converter as bc
ALIAS = {'meta': 'facebook', 'outlook': 'microsoft', 'office365': 'microsoft', 'hotmail': 'microsoft', 'bing': 'microsoft'}
def key(b):
    b = bc(str(b)).lower()
    w = re.findall(r'[a-z0-9]+', b)
    if not w: return ''
    k = w[0]
    return ALIAS.get(k, k)
def same(a, b):
    return a is not None and str(a) not in ('nan', 'None', '') and key(a) == key(b)
