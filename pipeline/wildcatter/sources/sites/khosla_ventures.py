"""Khosla Ventures (Menlo Park) portfolio cards (the set shown on the public page)."""
from bs4 import BeautifulSoup

from ._outstate_common import logo_name, text_of

KIND = "portfolio"
SLUG = "khosla-ventures"
URLS = ["https://www.khoslaventures.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for a in BeautifulSoup(html, "lxml").select("a.company-card-wrapper"):
        img = a.select_one("img.company-card-image")
        name = text_of(a.select_one(".back-company-title")) or (img.get("alt", "") if img else "")
        href = a.get("href", "")
        if name:
            out.append({"company_name": logo_name(name), "company_url": href if href.startswith("http") else "",
                        "status": "exited" if text_of(a.select_one(".stock-ticker-text")) else "unknown",
                        "description": text_of(a.select_one(".company-card-title"))[:200]})
    return out
