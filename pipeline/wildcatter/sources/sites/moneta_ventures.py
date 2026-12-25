"""Moneta Ventures (Folsom, CA) portfolio logos; names from each tile's data-company."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "moneta-ventures"
URLS = ["https://www.moneta.vc/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for item in BeautifulSoup(html, "lxml").select("div.portfolio-item[data-company]"):
        a = item.find("a", href=True)
        out.append({"company_name": item["data-company"].strip(), "status": "unknown",
                    "company_url": a["href"] if a and a["href"].startswith("http") else ""})
    return out
