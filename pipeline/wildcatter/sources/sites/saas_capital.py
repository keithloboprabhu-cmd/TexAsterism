"""SaaS Capital (Cincinnati) lending portfolio; names from logo alt text."""
from bs4 import BeautifulSoup

from ._outstate_common import tagline, text_of

KIND = "portfolio"
SLUG = "saas-capital"
URLS = ["https://www.saas-capital.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for item in BeautifulSoup(html, "lxml").select("div.portfolio-item"):
        img = item.select_one(".portfolio-link img[alt]")
        a = item.select_one("a.btn-arrow[href^=http]")
        if img:
            name = img["alt"].strip()
            if name == "Image" and text_of(item).startswith("Image Relay"):  # truncated alt text
                name = "Image Relay"
            out.append({"company_name": name, "company_url": a["href"] if a else "", "status": "unknown",
                        "description": tagline(text_of(item.select_one(".description")).split(" Visit ")[0])})
    return out
