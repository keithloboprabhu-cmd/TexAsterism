"""Boathouse Capital (Philadelphia area) investments; each pop-up gives "Location: City, ST"."""
from bs4 import BeautifulSoup

from ._outstate_common import city_state, text_of

KIND = "portfolio"
SLUG = "boathouse-capital"
URLS = ["https://www.boathousecapital.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for card in BeautifulSoup(html, "lxml").select("div.investment-card"):
        name = text_of(card.select_one("span.show-for-sr"))
        if not name:
            continue
        fields = {}
        for label in card.select("span.row-label"):
            fields[label.get_text(strip=True).rstrip(":")] = str(label.next_sibling or "").strip()
        city, state = city_state(fields.get("Location", ""))
        st = fields.get("Status", "").lower()
        out.append({"company_name": name, "hq_city": city, "hq_state": state, "sector": fields.get("Sector", ""),
                    "status": "active" if st == "active" else ("exited" if st == "realized" else "unknown")})
    return out
