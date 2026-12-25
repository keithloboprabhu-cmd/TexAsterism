"""Mark Cuban Companies (Dallas) public companies grid: name and one-line blurb per tile.
The foundation tile is a non-profit, not an investment, and is skipped."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "mark-cuban-companies"
URLS = ["https://markcubancompanies.com/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for tile in soup.select("article.company-item"):
        n = tile.select_one(".screenreader-content")
        if not n or "Foundation" in n.get_text():
            continue
        name = n.get_text(" ", strip=True)
        box = tile.select_one(".content-cnt")
        parts = [s for s in box.stripped_strings if s != name] if box else []
        out.append({"company_name": name, "status": "unknown", "description": (parts[0] if parts else "")[:200]})
    return out
