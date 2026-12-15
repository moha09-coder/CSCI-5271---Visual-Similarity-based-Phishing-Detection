"""
capture_benign.py - Save benign pages (screenshot, URL, HTML) in the folder layout Phishpedia expects.
Only for well-known legitimate sites (e.g. the Tranco top list). Do not point this at phishing URLs.

Setup:
    pip install playwright && python -m playwright install chromium
    Download the Tranco list CSV from https://tranco-list.eu (format: rank,domain)

Usage:
    python capture_benign.py --tranco top-1m.csv --top 1000 --count 100 --out data/benign
    python capture_benign.py --urls my_login_pages.txt --out data/benign     # one URL per line

Tip: the paper also used benign *login* pages. Phishing pages are mostly login forms, so a few
dozen real login pages (e.g. https://www.paypal.com/signin) make the false-positive test harder and fairer.
"""
import argparse
import csv
import os
import random
import re

from playwright.sync_api import sync_playwright


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tranco", help="Tranco CSV (rank,domain)")
    ap.add_argument("--top", type=int, default=1000, help="Sample from the top N domains")
    ap.add_argument("--count", type=int, default=100, help="How many pages to save")
    ap.add_argument("--urls", help="Text file with one URL per line (used instead of --tranco)")
    ap.add_argument("--out", default="data/benign")
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()

    if args.urls:
        with open(args.urls) as f:
            urls = [u.strip() for u in f if u.strip()]
    else:
        with open(args.tranco, newline="") as f:
            doms = [row[1] for row in csv.reader(f)][: args.top]
        random.Random(args.seed).shuffle(doms)
        urls = ["https://" + d for d in doms]

    os.makedirs(args.out, exist_ok=True)
    saved = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1280, "height": 800}, locale="en-US")
        for url in urls:
            if saved >= args.count:
                break
            sid = "benign_" + re.sub(r"[^A-Za-z0-9.-]", "_", url.split("://", 1)[-1])[:80]
            dst = os.path.join(args.out, sid)
            if os.path.exists(os.path.join(dst, "shot.png")):
                saved += 1
                continue
            page = ctx.new_page()
            try:
                page.goto(url, timeout=20000, wait_until="domcontentloaded")
                page.wait_for_timeout(2500)  # let images and logos load
                os.makedirs(dst, exist_ok=True)
                page.screenshot(path=os.path.join(dst, "shot.png"))  # visible area only, like Phishpedia's data
                with open(os.path.join(dst, "info.txt"), "w", encoding="utf-8") as f:
                    f.write(page.url)
                with open(os.path.join(dst, "html.txt"), "w", encoding="utf-8") as f:
                    f.write(page.content())
                saved += 1
                print(f"[{saved}/{args.count}] {page.url}")
            except Exception as e:
                print(f"skip {url}: {str(e)[:80]}")
            finally:
                page.close()
        browser.close()
    print(f"Saved {saved} pages to {args.out}")


if __name__ == "__main__":
    main()
