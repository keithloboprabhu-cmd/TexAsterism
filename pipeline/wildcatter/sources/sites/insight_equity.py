"""Insight Equity (Southlake) investments grid: name is the logo alt, card text says
Unrealized / Realized."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "insight-equity"
URLS = ["https://www.insightequity.com/investments"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select("div.port"):
        img = card.select_one("img[alt]")
        if not img:
            continue
        label = card.select_one(".info h5")
        text = label.get_text(" ", strip=True) if label else ""
        status = "exited" if text.startswith("Realized") else "active" if "nrealized" in text or "Partially" in text else "unknown"
        out.append({"company_name": img["alt"].strip(), "status": status})
    return out
