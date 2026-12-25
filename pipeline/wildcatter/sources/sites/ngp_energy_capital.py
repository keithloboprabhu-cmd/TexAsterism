"""NGP Energy Capital (Dallas) energy transition and natural resources portfolios. Each popup
states the company website, headquarters and year of investment."""
import re

from bs4 import BeautifulSoup

from ._hq import city_state

KIND = "portfolio"
SLUG = "ngp-energy-capital"
URLS = ["https://www.ngpenergycapital.com/portfolio-energy-transition/",
        "https://www.ngpenergycapital.com/portfolio-natural-resources/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    sector = "energy transition" if "transition" in url else "natural resources"
    out = []
    for pop in soup.select('[id^="portfolio_item_popup"]'):
        h = pop.select_one("h3")
        if not h:
            continue
        info = {l.get_text(strip=True): l.find_next_sibling("p").get_text(" ", strip=True)
                for l in pop.select("p.label") if l.find_next_sibling("p")}
        city, state = city_state(info.get("Headquarters", ""))
        link = pop.select_one("a.main_btn[href]")
        desc = pop.select_one(".company-description")
        year = re.search(r"\d{4}", info.get("Year of Investment", ""))
        out.append({"company_name": h.get_text(" ", strip=True), "company_url": link["href"] if link else "",
                    "hq_city": city, "hq_state": state, "status": "unknown", "sector": sector,
                    "description": desc.get_text(" ", strip=True)[:200] if desc else "",
                    "first_investment_year": year.group(0) if year else ""})
    return out
