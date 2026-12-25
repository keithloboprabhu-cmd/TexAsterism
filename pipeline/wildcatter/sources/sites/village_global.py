"""Village Global (San Francisco) portfolio cards."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "village-global"
URLS = ["https://www.villageglobal.vc/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for card in BeautifulSoup(html, "lxml").select("div.portfolio-card"):
        a = card.select_one("a.portfolio-card-link")
        name = card.select_one("a.portfolio-card-link .heading-small")
        if not name:
            continue
        desc = a.select_one(".text-large")
        href = a.get("href", "")
        out.append({"company_name": name.get_text(" ", strip=True), "status": "unknown",
                    "company_url": href if href.startswith("http") else "",
                    "description": desc.get_text(" ", strip=True)[:200] if desc else ""})
    return out
