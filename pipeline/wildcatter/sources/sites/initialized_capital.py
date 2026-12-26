"""Initialized Capital (San Francisco) company logo wall (names and websites)."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "initialized-capital"
URLS = ["https://initialized.com/companies"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": a["title"].strip(), "company_url": a.get("href", "") if a.get("href", "").startswith("http") else "",
             "status": "unknown"}
            for a in BeautifulSoup(html, "lxml").select("a.logo-item[title]")]
