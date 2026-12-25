"""Horizon Technology Finance (Farmington, CT) venture-lending portfolio. Names and links."""
from bs4 import BeautifulSoup

from ._outstate_common import text_of

KIND = "portfolio"
SLUG = "horizon-technology-finance"
URLS = ["https://www.horizontechfinance.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for box in BeautifulSoup(html, "lxml").select("div.box-caption"):
        name = text_of(box.select_one(".box-title"))
        a = box.select_one(".box-more a[href^=http]")
        if name:
            out.append({"company_name": name, "company_url": a["href"] if a else "", "status": "unknown"})
    return out
