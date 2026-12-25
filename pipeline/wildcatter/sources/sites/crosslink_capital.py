"""Crosslink Capital (San Francisco / Menlo Park) portfolio logo grid."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "crosslink-capital"
URLS = ["https://www.crosslinkcapital.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": img["alt"].strip(), "status": "unknown"}
            for img in BeautifulSoup(html, "lxml").select("div.client-logo img[alt]") if img["alt"].strip()]
