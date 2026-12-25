"""EnCap Investments (Houston) upstream, midstream and energy transition portfolios. The page
filters current/realized by script, so status is left unknown. HQ is filled only when the
company blurb states city and state."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "encap-investments"
URLS = ["https://www.encapinvestments.com/about/upstream/portfolio",
        "https://www.encapinvestments.com/midstream/midstream-portfolio",
        "https://www.encapinvestments.com/energy-transition/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    sector = "upstream" if "upstream" in url else "midstream" if "midstream" in url else "energy transition"
    out = []
    for row in soup.select("div.views-row"):
        title = row.select_one(".views-field-title h2")
        if not title:
            continue
        link = row.select_one(".views-field-field-company-website a[href]")
        year = row.select_one(".views-field-field-initial-investment .field-content")
        body = row.select_one(".views-field-body")
        text = body.get_text(" ", strip=True) if body else ""
        m = re.search(r"\bis an? ([A-Z][a-z]+(?: [A-Z][a-z]+)?), Texas[- ]based|headquartered in ([A-Z][a-z]+(?: [A-Z][a-z]+)?), Texas", text)
        city = (m.group(1) or m.group(2)) if m else ""
        yr = re.search(r"\d{4}", year.get_text() if year else "")
        out.append({"company_name": title.get_text(" ", strip=True), "company_url": link["href"] if link else "",
                    "hq_city": city, "hq_state": "TX" if city else "", "status": "unknown", "sector": sector,
                    "first_investment_year": yr.group(0) if yr else ""})
    return out
