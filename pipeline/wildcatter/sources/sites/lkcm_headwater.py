"""LKCM Headwater Investments (Fort Worth) platform investments; each tile opens a modal with
the company name, and the tile class marks realized ones."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "lkcm-headwater"
URLS = ["https://www.lkcmheadwater.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for tile in soup.select("div.investment"):
        a = tile.select_one("a[data-target^='#']")
        modal = soup.find(id=a["data-target"][1:]) if a else None
        head = modal.select_one(".modal-header h2") if modal else None
        if not head:
            continue
        cls = tile.get("class", [])
        link = next((x["href"] for x in modal.select(".modal-body > a[href^=http]")), "")
        out.append({"company_name": head.get_text(" ", strip=True), "company_url": link,
                    "status": "active" if "active-investment" in cls else
                    "exited" if "realized-investment" in cls else "unknown"})
    return out
