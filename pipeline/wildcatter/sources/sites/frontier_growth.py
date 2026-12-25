"""Frontier Growth (Charlotte) partnerships tiles."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "frontier-growth"
URLS = ["https://www.frontiergrowth.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": a["aria-label"].strip(), "status": "unknown"}
            for a in BeautifulSoup(html, "lxml").select('.logo-wrap a[href*="/our-partnerships/"][aria-label]')]
