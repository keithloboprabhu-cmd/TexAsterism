"""Rosewood Private Investments (Dallas) portfolio tiles: name is the logo alt text and the
tile class says current, legacy or realized."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "rosewood-private-investments"
URLS = ["https://www.rosewoodpi.com/portfolios/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for item in soup.select(".r-portfolio__item"):
        img = item.select_one("img[alt]")
        if not img or not img["alt"].strip():
            continue
        cls = item.get("class", [])
        out.append({"company_name": img["alt"].strip(),
                    "status": "exited" if "realized" in cls else "active"})
    return out
