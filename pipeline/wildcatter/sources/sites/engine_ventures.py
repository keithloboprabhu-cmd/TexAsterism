"""Engine Ventures (Cambridge, MA; spun out of MIT's The Engine) companies list."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "engine-ventures"
URLS = ["https://engine.xyz/companies"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for a in BeautifulSoup(html, "lxml").select("a.companies-list__link"):
        h = a.select_one(".companies-list__link-title")
        d = a.select_one(".companies-list__link-description p")
        if h:
            out.append({"company_name": h.get_text(" ", strip=True), "status": "unknown",
                        "description": d.get_text(" ", strip=True)[:200] if d else ""})
    return out
