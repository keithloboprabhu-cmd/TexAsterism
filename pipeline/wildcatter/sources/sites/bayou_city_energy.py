"""Bayou City Energy (Houston) investments grouped under Partially Realized / Fully Realized
headings."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "bayou-city-energy"
URLS = ["https://www.bayoucityenergy.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out, status = [], "active"
    for el in soup.select("h3.wp-block-kadence-advancedheading, h2.kt-blocks-info-box-title"):
        text = el.get_text(" ", strip=True)
        if el.name == "h3":
            status = "exited" if text.startswith("Fully Realized") else "active"
        else:
            out.append({"company_name": text, "status": status})
    return out
