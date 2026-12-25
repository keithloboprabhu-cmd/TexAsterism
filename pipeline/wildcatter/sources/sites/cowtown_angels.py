"""Cowtown Angels (Fort Worth angel network, a TechFW program) portfolio page.
Client-rendered (RENDER needed). Each card: company name (h3), industry, "City, State" and an
"EXIT" badge for exited companies; the card links to the company website. State names are
converted to postal codes; anything that is not a US state/DC is left empty."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "cowtown-angels"
URLS = ["https://cowtownangels.org/partners"]
RENDER = True

STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO",
    "connecticut": "CT", "delaware": "DE", "district of columbia": "DC", "florida": "FL", "georgia": "GA",
    "hawaii": "HI", "idaho": "ID", "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS",
    "kentucky": "KY", "louisiana": "LA", "maine": "ME", "maryland": "MD", "massachusetts": "MA",
    "michigan": "MI", "minnesota": "MN", "mississippi": "MS", "missouri": "MO", "montana": "MT",
    "nebraska": "NE", "nevada": "NV", "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM",
    "new york": "NY", "north carolina": "NC", "north dakota": "ND", "ohio": "OH", "oklahoma": "OK",
    "oregon": "OR", "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC", "south dakota": "SD",
    "tennessee": "TN", "texas": "TX", "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA",
    "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY",
}


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for h in soup.find_all("h3"):
        card = h.find_parent("a") or h.parent.parent
        info = h.find_next_sibling("div")
        spans = [s.get_text(" ", strip=True) for s in info.find_all("span")] if info else []
        if not info or not card.find("img"):
            continue
        sector = spans[0] if spans else ""
        city = state = ""
        if len(spans) > 1 and "," in spans[1]:
            c, s = (x.strip() for x in spans[1].rsplit(",", 1))
            if s.lower() in STATES:
                city, state = c, STATES[s.lower()]
        badge = card.find("span", string=lambda t: t and t.strip().upper() == "EXIT")
        href = card.get("href", "") if card.name == "a" else ""
        out.append({"company_name": h.get_text(" ", strip=True),
                    "company_url": href if href.startswith("http") else "",
                    "hq_city": city, "hq_state": state, "sector": sector,
                    "status": "exited" if badge else "active",
                    "description": "" if state or len(spans) < 2 else f"Location shown: {spans[1]}"})
    return out
