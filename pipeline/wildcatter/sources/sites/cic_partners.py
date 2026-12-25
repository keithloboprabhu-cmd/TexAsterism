"""CIC Partners (Dallas) investments; each popup states name, status, investment year and
headquarters."""
import re

from bs4 import BeautifulSoup

from ._hq import city_state

KIND = "portfolio"
SLUG = "cic-partners"
URLS = ["https://cicpartners.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for pop in soup.select("div.portfolio__popup"):
        name = pop.select_one(".portfolio__popup-name")
        if not name:
            continue
        flat = " ".join(pop.get_text(" ", strip=True).split())
        hq = re.search(r"Headquarters ([A-Za-z .'-]+, [A-Z]{2})\b", flat)
        city, state = city_state(hq.group(1)) if hq else ("", "")
        year = re.search(r"Investment Date (\d{4})", flat)
        status = re.search(r"Status (Realized|Current)", flat)
        text = pop.select_one(".portfolio__popup-text p")
        out.append({"company_name": name.get_text(" ", strip=True), "hq_city": city, "hq_state": state,
                    "status": {"Realized": "exited", "Current": "active"}.get(status.group(1), "unknown") if status else "unknown",
                    "first_investment_year": year.group(1) if year else "",
                    "description": text.get_text(" ", strip=True).split(". ")[0][:200] if text else ""})
    return out
