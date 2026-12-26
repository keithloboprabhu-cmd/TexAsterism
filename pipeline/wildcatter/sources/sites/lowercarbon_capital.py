"""Lowercarbon Capital companies grid (name and tagline; no locations)."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "lowercarbon-capital"
URLS = ["https://lowercarbon.com/companies/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for a in BeautifulSoup(html, "lxml").select("a.company-card"):
        name, tag = a.find("h5"), a.find("h4")
        if name and name.get_text(strip=True) != "Stealth":  # placeholder card
            out.append({"company_name": name.get_text(" ", strip=True), "status": "unknown",
                        "description": tag.get_text(" ", strip=True)[:200] if tag else ""})
    return out
