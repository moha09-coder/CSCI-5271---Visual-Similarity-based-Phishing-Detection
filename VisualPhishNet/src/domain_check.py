import os
import pickle
import sys

import tldextract

FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEPS = os.path.join(FOLDER, "domain_check_deps")

sys.path.insert(0, DEPS)
from utils import brand_converter

extractor = tldextract.TLDExtract(suffix_list_urls=())

file = open(os.path.join(DEPS, "domain_map.pkl"), "rb")
DOMAIN_MAP = pickle.load(file)
file.close()


def own_domain(domain, brand):
    brand_name = brand_converter(brand)
    brand_domains = DOMAIN_MAP.get(brand_name, [])
    page_domain = extractor(domain).domain
    return page_domain in brand_domains
