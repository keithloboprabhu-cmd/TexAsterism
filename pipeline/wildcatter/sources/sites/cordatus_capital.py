"""Cordatus Capital (Dallas) portfolio. Logo images with empty alt text, so the display name
is derived from the logo file name."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "cordatus-capital"
URLS = ["https://www.cordatuscapital.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for box in soup.select(".our-portfolio_overlay_logo img[src]"):
        stem = box["src"].split("/")[-1].rsplit(".", 1)[0]
        stem = re.sub(r"(?i)[-_ ]*(logo|white|color|final|\d+x\d+)\b.*$", "", stem)
        name = " ".join(w.capitalize() for w in re.split(r"[-_]+", stem) if w)
        out.append({"company_name": name, "status": "unknown"})
    return out
