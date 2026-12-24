"""Baylor Angel Network (BAN; Baylor University, Hankamer School of Business) portfolio.

Logo-only tile gallery: each tile has a company website (`data-url`) and a logo image with no
alt text. The company name is derived from the logo FILE NAME ("littlepassports.jpg" ->
"Little Passports"); WORDS only supplies word breaks / capitalisation for those file names.
Tracking query strings are stripped from the links. No HQ, sector or status is shown.
"""
import re
from urllib.parse import urlsplit, urlunsplit

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "baylor-angel-network"
URLS = ["https://www.baylorangelnetwork.com/portfolio/"]
RENDER = False

WORDS = {
    "adbmtechnologies": "AdBm Technologies", "elevatek12": "Elevate K12", "flowbelow": "FlowBelow",
    "littlepassports": "Little Passports", "missjones": "Miss Jones", "modernmessage": "Modern Message",
    "pressedroots": "Pressed Roots", "react-mobile": "React Mobile", "clearblade": "ClearBlade",
}


def _name(src: str) -> str:
    stem = src.rsplit("/", 1)[-1].rsplit(".", 1)[0].lower()
    stem = re.sub(r"-(web|logo)$", "", stem)
    return WORDS.get(stem, " ".join(w.capitalize() for w in re.split(r"[-_]", stem)))


def _clean(u: str) -> str:
    p = urlsplit(u)
    if re.search(r"srsltid|utm_|gclid", p.query):
        p = p._replace(query="")
    return urlunsplit(p)


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for t in soup.select("#gallery .tile"):
        img = t.find("img")
        if not img or not img.get("src"):
            continue
        href = t.get("data-url", "")
        out.append({"company_name": _name(img["src"]),
                    "company_url": _clean(href) if href.startswith("http") else "",
                    "status": "unknown", "description": "name derived from logo file name"})
    return out
