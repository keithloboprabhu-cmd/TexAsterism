"""Aggie Angel Network (Texas A&M-affiliated angel group) portfolio page.
Server-rendered Next.js grid of `.company-card` tiles: company name as text plus (usually) a website link.
The page's own headline counts more ventures (58) than it shows tiles for; only shown tiles are
collected. No HQ, sector or status is given, so status is "active" only in the sense of
"listed in the current portfolio"."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "aggie-angel-network"
URLS = ["https://aggieangelnetwork.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    first = soup.select_one("a.company-card")
    grid = first.parent if first else None
    for a in (grid.find_all(["a", "div"], recursive=False) if grid else []):
        p = a.find("p")
        img = a.find("img")
        if not img:
            continue
        name = (p.get_text(" ", strip=True) if p else "") or (img.get("alt", "") if img else "")
        href = a.get("href", "")
        out.append({"company_name": name, "company_url": href if href.startswith("http") else "",
                    "status": "unknown"})
    return out
