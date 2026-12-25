"""South Loop Ventures (Houston) featured companies: name, one-line description and an
"Acquired" chip."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "south-loop-ventures"
URLS = ["https://www.southloop.vc/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select("a.featured-company"):
        name = card.select_one(".featured-company-name")
        if not name:
            continue
        desc = card.select_one(".fearured-company-description, .featured-company-description")
        chips = [c.get_text(strip=True) for c in card.select(".featured-company-chips > div")
                 if "w-condition-invisible" not in c.get("class", [])]
        acquired = "Acquired" in chips
        out.append({"company_name": name.get_text(" ", strip=True),
                    "company_url": "" if acquired else card.get("href", ""),
                    "status": "exited" if acquired else "active",
                    "sector": "; ".join(c for c in chips if c != "Acquired"),
                    "description": desc.get_text(" ", strip=True)[:200] if desc else ""})
    return out
