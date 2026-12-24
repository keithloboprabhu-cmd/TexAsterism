"""Active Capital (San Antonio; site footer also lists San Francisco, Austin, New York) portfolio.

The home page builds a logo carousel in JavaScript (RENDER needed). Company names exist only
as logo `alt` text ("ProsperOps Logo"), so the name is the alt text minus the trailing "Logo".
A caption such as "Acquired by Flexera" marks exits; no HQ or sector is shown.
For acquired companies the logo often links to the acquirer's site or press release; that link
is kept as company_url only when its domain matches the company name.
"""
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "active-capital"
URLS = ["https://active.vc"]
RENDER = True


def _own_domain(name: str, href: str) -> bool:
    host = (urlparse(href).hostname or "").lower().removeprefix("www.")
    core = host.split(".")[-2] if host.count(".") else host
    n = re.sub(r"[^a-z0-9]", "", name.lower())
    return bool(core) and (core in n or n in core)


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    head = soup.find(lambda t: t.name in ("h2", "h3") and t.get_text(strip=True) == "Portfolio")
    sec = head.find_next("section", class_="embla") if head else None
    out = []
    for a in (sec.select(".embla__slide a[href]") if sec else []):
        img = a.find("img")
        if not img or not re.search(r"logo\s*$", img.get("alt", ""), re.I):
            continue
        name = re.sub(r"\s*logo\s*$", "", img["alt"], flags=re.I).strip()
        cap = a.parent.find("div")
        note = cap.get_text(" ", strip=True) if cap else ""
        status = "exited" if re.search(r"\b(acquired|ipo|merged)\b", note, re.I) else "active"
        href = a["href"] if status == "active" or _own_domain(name, a["href"]) else ""
        out.append({"company_name": name, "company_url": href, "status": status,
                    "description": note[:200]})
    return out
