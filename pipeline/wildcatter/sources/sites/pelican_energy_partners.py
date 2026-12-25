"""Pelican Energy Partners (Houston) portfolio accordion; each entry states the company HQ."""
import re

from bs4 import BeautifulSoup

from ._hq import city_state

KIND = "portfolio"
SLUG = "pelican-energy-partners"
URLS = ["https://www.pelicanenergypartners.com/investment-portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for item in soup.select(".portfolio-accordion .accordion-item"):
        head = item.select_one(".accordion__header")
        if not head:
            continue
        flat = " ".join(item.get_text(" ", strip=True).split())
        m = re.search(r"HQ:\s*([A-Za-z .'-]+?,\s*(?:[A-Z]{2}\b|[A-Z][a-z]+))", flat)
        city, state = city_state(m.group(1)) if m else ("", "")
        out.append({"company_name": head.get_text(" ", strip=True), "hq_city": city, "hq_state": state,
                    "status": "unknown"})
    return out
