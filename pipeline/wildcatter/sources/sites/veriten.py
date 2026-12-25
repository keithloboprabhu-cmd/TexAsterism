"""Veriten (Houston) energy fund investments. Entries have no name field: the name is the
leading capitalised words of each blurb, falling back to the company domain."""
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "veriten"
URLS = ["https://veriten.com/investing/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for box in soup.select(".elementor-image-box-wrapper"):
        a = box.select_one("figure a[href]")
        p = box.select_one(".elementor-image-box-description")
        if not a or not p:
            continue
        text = p.get_text(" ", strip=True)
        m = re.match(r"^((?:[A-Z0-9][\w&.'’+-]*,?\s)+?)(?=(?:has|have|is|are|was|developed|develops|provides|offers|delivers|designs|builds|operates|uses|enables|creates|manufactures|specializes)\b|\()", text)
        name = m.group(1).strip(" ,") if m else urlparse(a["href"]).netloc.replace("www.", "").split(".")[0].capitalize()
        out.append({"company_name": name, "company_url": a["href"], "status": "unknown",
                    "description": text.split(". ")[0][:200]})
    return out
