"""Overmatch Ventures (Austin, defense and space) portfolio. JS-built modals state each
company's name, one-line description, location and website."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "overmatch-ventures"
URLS = ["https://www.overmatch.vc/portfolio"]
RENDER = True


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for mod in soup.select(".portModalMain"):
        name = mod.select_one(".bioNameTitle")
        if not name:
            continue
        about = mod.select_one(".aboutSubTitle")
        loc = mod.select_one(".locBlock .bioInfoTitle")
        link = mod.select_one(".webBtnCon a[href^=http]")
        m = re.match(r"^\s*(.+?)\s*[/,]\s*([A-Z]{2})\s*$", loc.get_text(" ", strip=True) if loc else "")
        desc = about.get_text(" ", strip=True) if about else ""
        out.append({"company_name": name.get_text(" ", strip=True), "company_url": link["href"] if link else "",
                    "hq_city": m.group(1) if m else "", "hq_state": m.group(2) if m else "",
                    "status": "unknown", "description": desc[:200]})
    return out
