"""Geekdom (San Antonio coworking / startup community) — the "Built at Geekdom" company wall.

The home page lists companies built at Geekdom, each with a year and a funding status
("2018 · Series A", "2014 · Acquired"). Names are in screen-reader text next to a masked logo, or plain text.
`year` is the year shown; the status label goes into the description. No HQ city is stated per
company. Several tiles link to a news story or video rather than the company's site, so the
link is kept as company_url only when the domain visibly matches the company name.
"""
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "geekdom"
URLS = ["https://geekdom.com/"]
RENDER = False

_META = re.compile(r"^((?:19|20)\d{2})\s*·\s*(.+)$")


def _own_site(name: str, href: str) -> str:
    host = (urlparse(href).hostname or "").lower().removeprefix("www.")
    key = re.sub(r"[^a-z0-9]", "", name.lower())[:4]
    return href if key and key in host.replace("-", "") else ""


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for a in soup.select("ul li > a[href]"):
        texts = [t.strip() for t in a.stripped_strings]
        meta = next((m for m in map(_META.match, texts) if m), None)
        names = [t for t in texts if not _META.match(t) and "opens in a new tab" not in t.lower()]
        if not meta or len(names) != 1:
            continue
        name = names[0]
        out.append({"company_name": name, "company_url": _own_site(name, a["href"]),
                    "year": meta.group(1), "cohort": "Built at Geekdom",
                    "description": f"Listed on Geekdom's 'Built at Geekdom' wall as {meta.group(1)} · {meta.group(2)}"})
    return out
