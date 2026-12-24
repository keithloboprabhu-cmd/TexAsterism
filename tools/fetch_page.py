#!/usr/bin/env python3
"""Fetch one public page politely and print it for inspection.

    python tools/fetch_page.py URL [--render] [--links] [--text] [--save FILE]

Uses the pipeline fetcher: deny list, robots.txt, 2s/host rate limit, 30-day cache.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
from bs4 import BeautifulSoup  # noqa: E402

from wildcatter.sources.sites import fetch_html  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("url")
ap.add_argument("--render", action="store_true", help="load with headless Chromium")
ap.add_argument("--links", action="store_true", help="print anchor text + href")
ap.add_argument("--text", action="store_true", help="print visible text")
ap.add_argument("--save", help="write raw HTML to this file")
a = ap.parse_args()
html, when = fetch_html(a.url, render=a.render)
if a.save:
    Path(a.save).write_text(html)
soup = BeautifulSoup(html, "lxml")
if a.links:
    for x in soup.find_all("a", href=True):
        print(" ".join(x.get_text(" ", strip=True).split())[:80], "\t", x["href"])
elif a.text:
    for t in soup(["script", "style", "noscript", "svg"]):
        t.decompose()
    print("\n".join(l for l in (s.strip() for s in soup.get_text("\n").splitlines()) if l))
else:
    print(f"retrieved {when}; {len(html)} bytes; title={soup.title.string if soup.title else None!r}")
