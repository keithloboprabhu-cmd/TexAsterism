"""Tritium Partners (Austin) investments grid: name is the logo alt, status is stated per card."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "tritium-partners"
URLS = ["https://www.tritiumpartners.com/investments"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select("div.person.img-container"):
        img = card.select_one("img[alt]")
        info = card.select_one(".info")
        if not img:
            continue
        state = info.get_text(" ", strip=True).lower() if info else ""
        status = "exited" if "former" in state else "active" if "current" in state else "unknown"
        out.append({"company_name": img["alt"], "status": status})
    return out
