"""Brand-Lookup: a false-positive suppressor for the logo pipeline (DynaPhish, Track 1).

Idea (Prof. Stephen's suggestion): a real brand's website ranks at the top of a search engine for the
brand's own name; a lookalike / squatted domain does not. So when the logo pipeline wants to flag a page
because a logo matches brand X but the page's domain is not one of X's *known* domains, we ask a search
engine: "search X -- is this page's domain actually X's real home?"

  - If yes  -> it's a legitimate site we just didn't have on file -> SUPPRESS the flag (false positive avoided).
  - If no   -> the flag stands -> phishing.
  - If we can't check (no results, no internet) -> UNKNOWN -> do NOT suppress (fail safe).

Deliberately simple. We reuse the brand name the logo matcher already produced, and we use keyless
DuckDuckGo search -- no Google Cloud Vision, no Selenium, no Safe Browsing, no whois. Results are cached
to cache/brand_lookup.json so a demo is reproducible and we don't hammer the search engine.

    python brand_lookup.py "PayPal" paypal.com                 # -> legit (suppress)
    python brand_lookup.py "PayPal" paypal-account-verify.com  # -> suspicious (flag stands)
    python brand_lookup.py "Santander" santander.com --refresh # force a live lookup, refresh the cache
"""
import argparse
import json
import os
from datetime import datetime, timezone

import tldextract

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache", "brand_lookup.json")

# Keyless DuckDuckGo. `ddgs` is the maintained package; `duckduckgo_search` is its old name.
try:
    from ddgs import DDGS
except ImportError:
    try:
        from duckduckgo_search import DDGS
    except ImportError:
        DDGS = None


def registrable(url_or_domain):
    """Reduce a URL or host to its registrable domain, e.g. 'https://a.paypal.com/x' -> 'paypal.com'.

    We compare the FULL registrable domain (label + public suffix), not just the second-level label.
    The logo pipeline's own domain check compares only the label, which is the bug that lets
    `itau.social` pass as Itau -- Brand-Lookup does not repeat that.
    """
    ext = tldextract.extract(url_or_domain.strip())
    if not ext.suffix:
        return (ext.domain or url_or_domain.strip()).lower()
    return f"{ext.domain}.{ext.suffix}".lower()


def _load_cache(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save_cache(path, cache):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2, sort_keys=True)


# Some ddgs backends (bing, brave) return DuckDuckGo redirect stubs like "/go/v1/..." instead of the
# real destination URL, which is useless to us. Others (yandex, mullvad_brave, google) return clean
# absolute URLs. We try the clean ones first and keep only absolute http(s) links.
BACKENDS = ["yandex", "mullvad_brave", "google", "bing", "brave", "duckduckgo"]


def _is_abs_url(href):
    return isinstance(href, str) and (href.startswith("http://") or href.startswith("https://"))


def _live_search_domains(brand, want):
    """Top result domains for `brand`, in rank order, de-duplicated.

    None if search is unavailable OR no backend returned usable (absolute-URL) results -- in both cases
    the caller falls back to 'unknown' and does not suppress, which is the safe default.
    """
    if DDGS is None:
        return None
    domains = []
    for backend in BACKENDS:
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(brand, max_results=max(want * 2, 10), backend=backend))
        except Exception:
            continue
        for r in results:
            href = r.get("href") or r.get("url") or r.get("link")
            if not _is_abs_url(href):
                continue  # drop redirect stubs ("/go/v1/...") and anything non-absolute
            d = registrable(href)
            if d and d not in domains:
                domains.append(d)
        if len(domains) >= want:
            break
    return domains or None


def lookup(brand, domain, k=5, refresh=False, cache_path=CACHE):
    """Is `domain` among the top-k search results for `brand`?

    Returns a dict: brand, domain (registrable), verdict in {legit, suspicious, unknown}, rank (1-based
    or None), top_domains, source in {cache, live, unavailable}.
      legit      -> the domain is the brand's real home per search     -> caller should SUPPRESS the flag
      suspicious -> not among the brand's top results                  -> caller keeps the flag
      unknown    -> could not check (offline / no results, uncached)   -> caller keeps the flag (fail safe)
    """
    key = brand.strip().lower()
    page_dom = registrable(domain)
    cache = _load_cache(cache_path)
    entry = cache.get(key)
    source = "cache"

    if refresh or entry is None:
        live = _live_search_domains(brand, k)
        if live is not None:
            entry = {"domains": live, "fetched": datetime.now(timezone.utc).isoformat()}
            cache[key] = entry
            _save_cache(cache_path, cache)
            source = "live"

    if entry is None:
        return {"brand": brand, "domain": page_dom, "verdict": "unknown", "rank": None,
                "top_domains": [], "source": "unavailable",
                "reason": "no search results and nothing cached; not suppressing (fail safe)"}

    top = entry["domains"][:k]
    rank = top.index(page_dom) + 1 if page_dom in top else None
    verdict = "legit" if rank is not None else "suspicious"
    return {"brand": brand, "domain": page_dom, "verdict": verdict, "rank": rank,
            "top_domains": top, "source": source}


def should_suppress(result):
    """Caller hook: downgrade a would-be phishing flag to benign only when search says the domain is legit."""
    return result["verdict"] == "legit"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("brand")
    ap.add_argument("domain", help="the page's URL or domain")
    ap.add_argument("--k", type=int, default=5, help="how many top results count as 'the brand's home'")
    ap.add_argument("--refresh", action="store_true", help="force a live lookup and refresh the cache")
    a = ap.parse_args()
    if DDGS is None and not os.path.exists(CACHE):
        print("note: `ddgs` is not installed and there is no cache yet. Install it with:\n"
              "  pip install ddgs tldextract\n")
    r = lookup(a.brand, a.domain, k=a.k, refresh=a.refresh)
    print(json.dumps(r, indent=2))
    if r["verdict"] == "legit":
        print(f"\n-> SUPPRESS: '{r['domain']}' is result #{r['rank']} for '{a.brand}'. Legit site, not phishing.")
    elif r["verdict"] == "suspicious":
        print(f"\n-> FLAG STANDS: '{r['domain']}' is not among the top results for '{a.brand}'.")
    else:
        print(f"\n-> UNKNOWN: could not check; flag stands (fail safe).")


if __name__ == "__main__":
    main()
