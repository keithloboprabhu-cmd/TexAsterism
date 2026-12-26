"""Sapphire Ventures (Austin, San Francisco and Menlo Park offices) companies list."""
from bs4 import BeautifulSoup

from ._outstate_common import text_of

KIND = "portfolio"
SLUG = "sapphire-ventures"
URLS = ["https://www.sapphireventures.com/companies/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for back in BeautifulSoup(html, "lxml").select("div.companies-v2-list-items-back"):
        a = back.find("a", href=True)
        out.append({"company_name": text_of(back.find("h3")), "status": "unknown",
                    "company_url": a["href"] if a and a["href"].startswith("http") else "",
                    "description": text_of(back.select_one(".companies-v2-list-items-text"))[:200]})
    return out
