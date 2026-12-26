"""Qualcomm Ventures (San Diego) portfolio grid. Country-level region only."""
from bs4 import BeautifulSoup

from ._outstate_common import tagline

KIND = "portfolio"
SLUG = "qualcomm-ventures"
URLS = ["https://www.qualcommventures.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for item in BeautifulSoup(html, "lxml").select("div.grid-item.post"):
        h = item.find("h3")
        if not h:
            continue
        st = item.select_one(".post__company-status")
        st = st.get_text(strip=True).lower() if st else ""
        status = "active" if st == "active" else ("exited" if st in ("acquired", "ipo", "exited", "public") else "unknown")
        desc = item.select_one(".post__excerpt-wrapper")
        out.append({"company_name": h.get_text(" ", strip=True), "status": status,
                    "description": tagline(desc.get_text(" ", strip=True)) if desc else ""})
    return out
