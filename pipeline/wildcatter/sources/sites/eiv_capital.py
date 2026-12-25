"""EIV Capital (Houston, energy) portfolio. Logo tiles with no text, so the display name is
derived from the link slug; the tile class says current or realized."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "eiv-capital"
URLS = ["https://www.eivcapital.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for item in soup.select(".portfolio-items-holder .item"):
        a = item.select_one('a[href*="/portfolio/"]')
        if not a:
            continue
        slug = a["href"].rstrip("/").split("/")[-1]
        name = " ".join(w.upper() if re.fullmatch(r"i{1,3}|iv|llc|eiv|gpc|amp|cam", w) else w.capitalize()
                        for w in slug.split("-"))
        cls = item.get("class", [])
        out.append({"company_name": name,
                    "status": "active" if "current" in cls else "exited" if "realized" in cls else "unknown"})
    return out
