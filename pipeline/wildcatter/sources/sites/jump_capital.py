"""Jump Capital (Chicago) portfolio logo grid; names from logo alt text."""
from bs4 import BeautifulSoup

from ._outstate_common import logo_name

KIND = "portfolio"
SLUG = "jump-capital"
URLS = ["https://www.jumpcap.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for m in BeautifulSoup(html, "lxml").select("div.portfolio-modal-content"):
        img = m.select_one(".portfolio-logo img[alt]")
        if img and img["alt"].strip():
            out.append({"company_name": logo_name(img["alt"]),
                        "status": "exited" if m.get("data-status") == "exited" else "unknown",
                        "sector": m.get("data-verticals", "")})
    return out
