"""Greylock (Menlo Park) portfolio table; names from logo alt text. No locations."""
from bs4 import BeautifulSoup

from ._outstate_common import logo_name, text_of

KIND = "portfolio"
SLUG = "greylock"
URLS = ["https://greylock.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for a in BeautifulSoup(html, "lxml").select('a[href^="/portfolio/"]'):
        img, cells = a.find("img", alt=True), a.find_all("p", recursive=False)
        if not img or not cells:
            continue
        st = text_of(cells[-1])
        out.append({"company_name": logo_name(img["alt"], a["href"]),
                    "status": "active" if st == "Active" else ("exited" if st in ("Acquired", "IPO", "Public", "Exited") else "unknown"),
                    "description": text_of(cells[0])[:200]})
    return out
