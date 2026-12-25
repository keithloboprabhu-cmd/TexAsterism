"""Cordatus Capital (Dallas) portfolio; each tile's modal has the company name and a blurb that
usually states where it is based."""
import re

from bs4 import BeautifulSoup

from ._hq import city_state

KIND = "portfolio"
SLUG = "cordatus-capital"
URLS = ["https://www.cordatuscapital.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for modal in soup.select("div.myModal_content"):
        head = modal.find("h2")
        if not head:
            continue
        p = modal.find("p")
        text = p.get_text(" ", strip=True) if p else ""
        m = re.search(r"(?:headquartered|based) in ([A-Z][A-Za-z .]+?, (?:[A-Z]{2}\b|[A-Z][a-z]+))", text)
        city, state = city_state(m.group(1)) if m else ("", "")
        sector = modal.find("strong")
        out.append({"company_name": head.get_text(" ", strip=True), "hq_city": city, "hq_state": state,
                    "status": "unknown", "sector": sector.get_text(strip=True) if sector else ""})
    return out
