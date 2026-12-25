"""Quantum Capital Group (Houston) portfolio cards; sector column holds the Quantum fund named
on the card."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "quantum-capital-group"
URLS = ["https://www.quantumcap.com/portfolios/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select("div.portfolio-card"):
        name = card.select_one(".portfolio-name")
        role = card.select_one(".portfolio-role")
        if name:
            out.append({"company_name": name.get_text(" ", strip=True), "status": "unknown",
                        "sector": role.get_text(" ", strip=True) if role else ""})
    return out
