"""Western Technology Investment (Portola Valley, CA) venture-lending portfolio cards."""
from bs4 import BeautifulSoup

from ._outstate_common import tagline, text_of

KIND = "portfolio"
SLUG = "western-technology-investment"
URLS = ["https://www.westerntech.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for card in BeautifulSoup(html, "lxml").select("div.company-card"):
        a = card.select_one("a.company-name")
        if not a:
            continue
        tags = [text_of(d) for d in card.select(".hidden-filters > div")]
        href = a.get("href", "")
        out.append({"company_name": text_of(a), "company_url": href if href.startswith("http") else "",
                    "status": "exited" if {"Acquired", "Public", "IPO"} & set(tags) else "unknown",
                    "first_investment_year": "".join(c for c in text_of(card.select_one(".initial-investment-label")) if c.isdigit())[:4],
                    "description": tagline(text_of(card.select_one(".company-desc")))})
    return out
