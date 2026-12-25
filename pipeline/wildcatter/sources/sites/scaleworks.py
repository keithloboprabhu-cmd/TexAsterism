"""Scaleworks (San Antonio "venture equity" firm that buys and operates B2B SaaS companies).
Webflow page: current companies as cards (name, one-line description, website), then an
"Exited Companies" list of linked names. No HQ is shown. Founder/CEO names on the cards are
not collected."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "scaleworks"
URLS = ["https://www.scaleworks.com/companies"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select("div.case-study-title-wrapper"):
        h = card.find("h3")
        if not h:
            continue
        desc = card.select_one(".company-description")
        a = card.select_one("a.underline-link[href]")
        out.append({"company_name": h.get_text(" ", strip=True),
                    "company_url": a["href"] if a else "",
                    "status": "active",
                    "description": (desc.get_text(" ", strip=True) if desc else "")[:200]})
    for item in soup.select("div.exited-companies div.exited-company"):
        h = item.select_one(".exited-company-link")
        a = item.find("a", href=True)
        if h:
            out.append({"company_name": h.get_text(" ", strip=True),
                        "company_url": a["href"] if a else "",
                        "status": "exited", "description": "Listed under 'Exited Companies'"})
    return out
