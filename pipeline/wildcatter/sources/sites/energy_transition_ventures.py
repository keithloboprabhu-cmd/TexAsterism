"""Energy Transition Ventures (Houston) portfolio. WordPress page of cards: each card's text
starts with the company name in bold, followed by a one-line description and a "Visit Site"
link. A card with an "Acquired" badge is exited; the rest are active. The page states no HQs.
Logo alt texts on this page are unreliable (copy-pasted), so only the bold name is used."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "energy-transition-ventures"
URLS = ["https://energytransitionventures.com/portfolio/"]
RENDER = False


def _clean(text: str) -> str:
    text = " ".join(text.split())
    return re.sub(r"CO 2\b", "CO2", text)


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for grid in soup.select("div.x-grid"):
        text = next((t for t in grid.select(".x-text") if t.find(["strong", "b"])), None)
        bold = text.find(["strong", "b"]) if text else None
        site = next((a for a in grid.select("a[href^=http]")
                     if "visit site" in a.get_text(" ", strip=True).lower()), None)
        if not bold or not site:
            continue
        badge = any(c.get_text(" ", strip=True).lower() == "acquired" for c in grid.select(".x-cell"))
        out.append({"company_name": bold.get_text("", strip=True), "company_url": site["href"].strip(),
                    "status": "exited" if badge else "active",
                    "description": _clean(text.get_text(" ", strip=True))[:200]})
    return out
