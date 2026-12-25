"""Grotech Ventures (Maryland) portfolio."""
from bs4 import BeautifulSoup

from ._outstate_common import text_of

KIND = "portfolio"
SLUG = "grotech-ventures"
URLS = ["https://grotech.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for item in BeautifulSoup(html, "lxml").select("div.portfolio-item"):
        name = text_of(item.find("h4"))
        a = item.select_one("a.link-3[href^=http]")
        if name:
            out.append({"company_name": name, "company_url": a["href"] if a else "", "status": "unknown",
                        "description": text_of(item.select_one(".w-richtext"))[:200]})
    return out
