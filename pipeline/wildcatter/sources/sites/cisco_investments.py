"""Cisco Investments (San Jose) portfolio cards; names are in logo alt text. No locations."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "cisco-investments"
URLS = ["https://www.ciscoinvestments.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for card in BeautifulSoup(html, "lxml").select("div.portfolio-card"):
        img = card.find("img", alt=True)
        alt = img["alt"].strip() if img else ""
        name = alt[:-5].strip() if alt.lower().endswith(" logo") else (alt or card.get("data-name", ""))
        status = {"active": "active", "exit": "exited", "exited": "exited"}.get(card.get("data-investment_status"), "unknown")
        out.append({"company_name": name, "status": status})
    return out
