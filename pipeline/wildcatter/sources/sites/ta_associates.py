"""TA Associates (Boston) portfolio table. States region only (no city or state)."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "ta-associates"
URLS = ["https://www.ta.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for row in BeautifulSoup(html, "lxml").select("div.base_reveal.border-b"):
        f = {}
        for cell in row.find_all("div", recursive=False):
            label, val = cell.find(["h3", "h4"]), cell.find("span")
            if label and val:
                f[label.get_text(strip=True)] = val.get_text(" ", strip=True)
        if f.get("Company Name"):
            out.append({"company_name": f["Company Name"], "sector": f.get("Sector", ""),
                        "status": {"Past": "exited", "Current": "active"}.get(f.get("Status", ""), "unknown")})
    return out
