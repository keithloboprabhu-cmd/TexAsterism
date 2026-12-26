"""Insight Partners (New York) portfolio. The portfolio page loads its list from the site's
own JSON endpoint (double-encoded), twelve-or-so companies per page, with "City, State, Country"."""
import json

KIND = "portfolio"
SLUG = "insight-partners"
URLS = [f"https://www.insightpartners.com/wp-json/insight/v1/get-companies?page={n}" for n in range(1, 91)]
RENDER = False

STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO",
    "connecticut": "CT", "delaware": "DE", "district of columbia": "DC", "florida": "FL", "georgia": "GA",
    "hawaii": "HI", "idaho": "ID", "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS",
    "kentucky": "KY", "louisiana": "LA", "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI",
    "minnesota": "MN", "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
    "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY", "north carolina": "NC",
    "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA",
    "rhode island": "RI", "south carolina": "SC", "south dakota": "SD", "tennessee": "TN", "texas": "TX",
    "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA", "west virginia": "WV", "wisconsin": "WI",
    "wyoming": "WY"}


def parse(html: str, url: str) -> list[dict]:
    data = json.loads(html)
    if isinstance(data, str):
        data = json.loads(data)
    out = []
    for row in data.get("rows") or []:
        parts = [p.strip() for p in (row.get("location") or "").split(",")]
        city = state = ""
        if len(parts) == 3 and parts[2] in ("U.S.", "USA", "United States"):
            state = STATES.get(parts[1].lower(), "")
            city = parts[0] if state and parts[0] not in ("No Data Available", parts[1]) else ""
        out.append({"company_name": row.get("name", ""), "hq_city": city, "hq_state": state, "status": "unknown",
                    "source_url": "https://www.insightpartners.com/portfolio/"})
    return out
