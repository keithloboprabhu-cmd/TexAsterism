"""Arroyo Investors (Houston, power and energy infrastructure) investments grid."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "arroyo-investors"
URLS = ["https://www.arroyoinvestors.com/investments/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for item in soup.select(".investment-items-holder .item"):
        name = item.select_one(".inv-name")
        if name:
            cls = item.get("class", [])
            status = "active" if "active" in cls else "exited" if any("realized" in c for c in cls) else "unknown"
            out.append({"company_name": name.get_text(" ", strip=True), "status": status})
    return out
