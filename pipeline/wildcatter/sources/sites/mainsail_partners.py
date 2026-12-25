"""Mainsail Partners (Austin and San Francisco offices) portfolio. Company
name is only in the profile link slug and logo image, so the display name comes from the slug."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "mainsail-partners"
URLS = ["https://www.mainsailpartners.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for card in BeautifulSoup(html, "lxml").select("div.company"):
        a = card.find("a", href=True)
        if not a or "/company/" not in a["href"]:
            continue
        name = a["href"].rstrip("/").split("/")[-1].replace("-", " ").title()
        loc = card.select_one(".company-location")
        city = state = ""
        if loc and "," in loc.get_text():
            city, state = [p.strip() for p in loc.get_text(strip=True).rsplit(",", 1)]
            if len(state) != 2 or not state.isupper():
                state = ""
        desc = card.select_one(".company-desc")
        cat = card.select_one(".company-category")
        status = {"current": "active", "exited": "exited", "past": "exited", "former": "exited", "realized": "exited"}.get(
            cat.get_text(strip=True).lower() if cat else "", "unknown")
        out.append({"company_name": name, "hq_city": city, "hq_state": state, "status": status,
                    "description": desc.get_text(" ", strip=True)[:200] if desc else ""})
    return out
