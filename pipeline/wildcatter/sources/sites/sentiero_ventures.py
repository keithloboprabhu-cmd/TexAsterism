"""Sentiero Ventures (Dallas) portfolio. WordPress logo grids under two headings, "Current
Investments" (active) and "Exits" (exited). Current investments carry the company name as an
overlay title plus a link to the company site. The two exits are bare logos with no text or
alt; their names are taken from the logo file name (e.g. "Skintelligent.jpg") and marked as
such in the description. No HQ, sector or description is given on the page."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "sentiero-ventures"
URLS = ["https://sentiero.vc/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out, status = [], "active"
    for el in soup.select("h2, div.smls-grid-image-wrap"):
        if el.name == "h2":
            t = el.get_text(" ", strip=True).lower()
            status = "exited" if "exit" in t else "active" if "current" in t else status
            continue
        title = el.select_one(".smls-overlay-title")
        img = el.find("img")
        a = el.select_one("a.smls-link-style[href]")
        name = " ".join(title.get_text(" ", strip=True).split()) if title else ""
        desc = ""
        if not name and img is not None:
            name = " ".join((img.get("alt") or "").split())
        if not name and img is not None and img.get("src"):
            stem = re.sub(r"\.\w+$", "", img["src"].split("/")[-1])
            stem = re.sub(r"[-_ ]*(logo|new|\d{4}|\d+x\d+)\b", "", stem, flags=re.I)
            name = " ".join(w.capitalize() if w.islower() else w for w in re.split(r"[-_ ]+", stem) if w)
            desc = "Name taken from the logo file name on the investor's page."
        if not name:
            continue
        out.append({"company_name": name, "company_url": a["href"] if a else "", "status": status, "description": desc})
    return out
