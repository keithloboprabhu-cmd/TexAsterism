"""Golden Section (Houston) portfolio. Static cards with explicit fields: company name
(`.portco-logo-fallback`), sector, an Active/Exited badge (`data-status`), a one-line
description and an optional "Visit site" link. Cards are grouped by Fund I / Fund II / Studio;
that grouping is not stored. The page states no company HQs or investment years."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "golden-section"
URLS = ["https://www.goldensection.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select("div.portco-card"):
        name = card.select_one(".portco-logo-fallback")
        if not name or not name.get_text(strip=True):
            continue
        sector = card.select_one(".portco-sector")
        desc = card.select_one(".portco-desc")
        link = card.select_one("a.portco-link[href^=http]")
        raw = (card.get("data-status") or "").strip().lower()
        status = raw if raw in ("active", "exited") else "unknown"
        text = " ".join(desc.get_text(" ", strip=True).split()) if desc else ""
        if len(text) > 200:
            text = text[:199].rsplit(" ", 1)[0].rstrip(",;:—") + "…"
        out.append({"company_name": name.get_text(" ", strip=True),
                    "company_url": link["href"].strip() if link else "", "status": status,
                    "description": text, "sector": sector.get_text(" ", strip=True) if sector else ""})
    return out
