"""Energy Spectrum Capital (Dallas) portfolio tiles: heading is the company, the item class
marks realized investments."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "energy-spectrum"
URLS = ["https://www.energyspectrum.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for item in soup.select("div.item"):
        h = item.select_one(".caption h3")
        if h:
            out.append({"company_name": h.get_text(" ", strip=True),
                        "status": "exited" if "realized-investments" in item.get("class", []) else "active"})
    return out
