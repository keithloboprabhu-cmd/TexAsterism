"""DCVC (Palo Alto) companies grid. No company locations are given."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "dcvc"
URLS = ["https://www.dcvc.com/companies/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for card in BeautifulSoup(html, "lxml").select("article.company-card"):
        a = card.select_one("a.company-card__figure-link[aria-label]")
        if not a:
            continue
        statuses = card.get("data-status", "").split(",")
        out.append({"company_name": a["aria-label"].strip(),
                    "status": "exited" if "exits" in statuses else "unknown"})
    return out
