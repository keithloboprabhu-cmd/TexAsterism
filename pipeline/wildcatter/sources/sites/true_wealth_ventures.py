"""True Wealth Ventures (Austin) portfolio. WordPress slider of cards; each card has the company
name, a description paragraph, the company website link and a "Headquarters: City, ST" line.
The page gives no status (active / exited) and no sector tags, so status is "unknown".
Full state names ("California") are converted to postal codes."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "true-wealth-ventures"
URLS = ["https://truewealthvc.com/portfolio/"]
RENDER = False

STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO",
    "connecticut": "CT", "delaware": "DE", "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID",
    "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA",
    "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI", "minnesota": "MN",
    "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
    "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY", "north carolina": "NC",
    "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA",
    "rhode island": "RI", "south carolina": "SC", "south dakota": "SD", "tennessee": "TN", "texas": "TX",
    "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA", "west virginia": "WV",
    "wisconsin": "WI", "wyoming": "WY", "district of columbia": "DC",
}


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def parse(html: str, url: str) -> list[dict]:
    html = re.sub(r'src="data:[^"]*"', 'src=""', html)  # drop megabytes of inline images
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select("div.featured-content-slider > div"):
        name = _text(card.select_one("h3.entry-title"))
        if not name:
            continue
        web = ""
        for a in card.select(".top a[href]"):
            href = a["href"].strip()
            if href.startswith("http") and "truewealthvc.com" not in href:
                web = re.sub(r"(?<!:)//+$", "/", href)
                break
        city = state = ""
        m = re.search(r"Headquarters:?\s*([^,]+),\s*([A-Za-z .]+)$", _text(card.select_one(".bottom")))
        if m:
            region = m.group(2).strip()
            code = region.upper() if re.fullmatch(r"[A-Za-z]{2}", region) else STATES.get(region.lower(), "")
            if code:
                city, state = m.group(1).strip(), code
        paras = [p for p in card.select(".top p") if _text(p)]
        text = _text(paras[0]) if paras else ""
        first = re.split(r"(?<=[a-z0-9\)])\.\s", text, maxsplit=1)[0]
        desc = first if len(first) <= 200 else first[:197].rstrip() + "..."
        out.append({"company_name": name, "company_url": web, "hq_city": city, "hq_state": state,
                    "status": "unknown", "description": desc})
    return out
