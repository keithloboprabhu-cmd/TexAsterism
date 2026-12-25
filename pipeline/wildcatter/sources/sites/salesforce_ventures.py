"""Salesforce Ventures (San Francisco) portfolio logo grid as served (a featured subset,
not the whole portfolio). Names from logo alt text."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "salesforce-ventures"
URLS = ["https://salesforceventures.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for a in BeautifulSoup(html, "lxml").select("a.companies[data-slug]"):
        img = a.find("img")
        alt = (img.get("alt", "") if img else "").strip()
        if alt.lower().endswith(" logo"):
            alt = alt[:-5].strip()
        out.append({"company_name": alt or a["data-slug"].replace("-", " ").title(), "status": "unknown"})
    return out
