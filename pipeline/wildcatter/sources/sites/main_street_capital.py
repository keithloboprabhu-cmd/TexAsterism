"""Main Street Capital (Houston, BDC) lower middle market and private credit portfolios.
Logo grid; company name is the alt text of each tile's first logo (a second logo is the
co-investor)."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "main-street-capital"
_BASE = "https://www.mainstcapital.com/portfolio-companies"
URLS = [f"{_BASE}/lower-middle-market/lower-middle-market-current",
        f"{_BASE}/private-credit/private-credit-current",
        f"{_BASE}/lower-middle-market/lower-middle-market-realized",
        f"{_BASE}/private-credit/private-credit-realized"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    status = "exited" if url.endswith("realized") else "active"
    out = []
    for tile in soup.select("div.column.mix"):
        img = tile.select_one("img[alt]")  # later logos on a tile are the co-investing sponsor
        if not img:
            continue
        name = re.sub(r"(?i)\s+logos?\s*$", "", img["alt"]).strip()
        out.append({"company_name": name, "status": status})
    return out
