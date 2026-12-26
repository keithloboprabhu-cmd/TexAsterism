"""MGV Capital Group (San Antonio) portfolio tiles on the home page."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "mgv-capital"
URLS = ["https://www.mgvcapital.com/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for a in soup.select("a.item[href]"):
        title = a.select_one(".i-tit")
        if not title:
            continue
        name = title.get_text(" ", strip=True)
        desc = a.select_one(".i-tit ~ p")
        out.append({"company_name": name.title() if name.isupper() and len(name) > 4 else name,
                    "company_url": a["href"] if a["href"].startswith("http") else "", "status": "unknown",
                    "description": desc.get_text(" ", strip=True)[:200] if desc else ""})
    return out
