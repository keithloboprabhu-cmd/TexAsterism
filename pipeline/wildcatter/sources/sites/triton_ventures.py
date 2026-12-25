"""Triton Ventures (Austin) portfolio list. The site is static and dates from the 2000s, so
status is unknown."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "triton-ventures"
URLS = ["https://www.tritonventures.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    return [{"company_name": a.get_text(" ", strip=True), "status": "unknown"}
            for a in soup.select('a[href$=".html"]') if a.get_text(strip=True)]
