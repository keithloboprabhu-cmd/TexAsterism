"""Flyover Capital (Overland Park, KS area) portfolio: accordion with "City, State" per company."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "flyover-capital"
URLS = ["https://flyovercapital.com/portfolio/"]
RENDER = False

STATES = {"texas": "TX", "illinois": "IL", "missouri": "MO", "kansas": "KS", "colorado": "CO", "florida": "FL",
          "indiana": "IN", "ohio": "OH", "california": "CA", "new york": "NY", "georgia": "GA", "minnesota": "MN",
          "michigan": "MI", "nebraska": "NE", "iowa": "IA", "arkansas": "AR", "tennessee": "TN", "wisconsin": "WI",
          "massachusetts": "MA", "utah": "UT", "arizona": "AZ", "washington": "WA", "north carolina": "NC",
          "oklahoma": "OK", "pennsylvania": "PA", "virginia": "VA", "kentucky": "KY", "oregon": "OR"}


def parse(html: str, url: str) -> list[dict]:
    out = []
    for sec in BeautifulSoup(html, "lxml").select("div.accordion-section.category-active"):
        if sec.get("data-filter") == "category-fund":  # fund-of-fund commitments, not companies
            continue
        h3 = sec.find("h3")
        if not h3:
            continue
        loc = sec.select_one("h4.secondary")
        city = state = ""
        if loc and "," in loc.get_text():
            city, st = [p.strip() for p in loc.get_text(strip=True).rsplit(",", 1)]
            state = STATES.get(st.lower(), st if re.fullmatch(r"[A-Z]{2}", st) else "")
        fields = {h.get_text(strip=True).lower(): h.find_next_sibling("p") for h in sec.select(".accordion-content h4")}
        st = fields.get("status")
        status = st.get_text(strip=True).lower() if st else ""
        status = "active" if status == "active" else ("exited" if re.search("exit|acquir", status) else "unknown")
        desc = sec.select_one(".accordion-section-title p")
        site = sec.select_one(".accordion-content a[href^=http]")
        out.append({"company_name": h3.get_text(" ", strip=True), "hq_city": city, "hq_state": state,
                    "status": status, "company_url": site["href"] if site else "",
                    "description": desc.get_text(" ", strip=True)[:200] if desc else ""})
    return out
