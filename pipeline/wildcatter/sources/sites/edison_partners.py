"""Edison Partners (Princeton, NJ) portfolio. Logo grid: names come from the logo alt text
(falling back to the profile slug). Only a region is given, not a city."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "edison-partners"
URLS = ["https://www.edisonpartners.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for a in BeautifulSoup(html, "lxml").select("a.portfolio__item"):
        img = a.find("img")
        alt = (img.get("alt", "") if img else "").strip()
        if alt.lower().endswith(" logo"):
            name = alt[:-5].strip()
        else:
            name = a.get("href", "").rstrip("/").split("/")[-1].replace("-", " ").title()
        cls = a.get("class", [])
        sector = a.select_one(".portfolio__industry")
        out.append({"company_name": name, "sector": sector.get_text(" ", strip=True) if sector else "",
                    "status": "exited" if (a.select_one(".portfolio__exited") or "exited" in cls)
                    else ("active" if "active" in cls else "unknown")})
    return out
