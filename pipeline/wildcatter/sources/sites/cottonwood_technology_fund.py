"""Cottonwood Technology Fund portfolio. HQ per its own contact page: Santa Fe, NM (US office)
with European offices in Enschede/Amsterdam -- NOT a Texas firm, but Texas is in its stated
Southwest focus. Divi "hover box" tiles: heading = company name, a short description and a
"Visit website" link. Status is exited only when the tile text itself says "acquired by";
no HQ is shown."""
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "cottonwood-technology-fund"
URLS = ["https://www.cottonwood.vc/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for box in soup.select("div.dipi_hover_box"):
        h = box.select_one(".dipi-hover-box-heading")
        if not h or not h.get_text(strip=True):
            continue
        desc = " ".join(d.get_text(" ", strip=True) for d in box.select(".dipi-hover-box-hover .dipi-desc"))
        desc = " ".join(desc.split())
        a = box.select_one("a.dipi-hover-button[href]")
        acquired = re.search(r"[^.]*\bacquired by\b[^.]*\.?", desc, re.I)
        short = desc[:200]
        if acquired and acquired.group(0).strip() not in short:
            short = (acquired.group(0).strip() + " " + desc)[:200]
        href = a["href"].replace("%20", "").strip() if a and a["href"].startswith("http") else ""
        name = h.get_text(" ", strip=True)
        if acquired and href:  # exited tiles may link to the acquirer; keep only the company's own domain
            core = (urlparse(href).hostname or "").removeprefix("www.").split(".")[0]
            if core[:5] not in re.sub(r"[^a-z0-9]", "", name.lower()):
                href = ""
        out.append({"company_name": name, "company_url": href,
                    "status": "exited" if acquired else "active", "description": short})
    return out
