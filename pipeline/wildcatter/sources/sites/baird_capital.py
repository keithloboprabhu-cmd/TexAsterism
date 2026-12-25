"""Baird Capital (Chicago) venture and private-equity portfolio logo grid."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "baird-capital"
URLS = ["https://www.bairdcapital.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": img["alt"].strip(), "status": "unknown"}
            for img in BeautifulSoup(html, "lxml").select('a.card-panel[href^="/portfolio/"] img[alt]')]
