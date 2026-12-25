"""Floodgate (Menlo Park) companies grid; names from logo alt text."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "floodgate"
URLS = ["https://www.floodgate.com/companies"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": img["alt"].strip(), "status": "unknown"}
            for img in BeautifulSoup(html, "lxml").select("div.company__item img.companies__logo[alt]")]
