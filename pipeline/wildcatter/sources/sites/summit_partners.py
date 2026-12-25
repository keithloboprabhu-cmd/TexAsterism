"""Summit Partners (Boston) companies list. The list page shows the first 100 entries of
each sort order; city and state appear only on per-company pages, so none are captured."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "summit-partners"
URLS = ["https://www.summitpartners.com/companies"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for item in BeautifulSoup(html, "lxml").select("div.investment-list-item"):
        h = item.find("h3")
        if not h:
            continue
        status = item.find(attrs={"fs-cmsfilter-field": "status"})
        status = status.get_text(strip=True) if status else ""
        desc = item.find(attrs={"fs-cmsfilter-field": "description"})
        sectors = [s.get_text(strip=True) for s in item.select('.sector-tags div[fs-cmsfilter-field="sector"]')]
        out.append({"company_name": h.get_text(" ", strip=True), "sector": "; ".join(s for s in sectors if s),
                    "status": "active" if status == "Current" else ("exited" if status else "unknown"),
                    "description": desc.get_text(" ", strip=True)[:200] if desc else ""})
    return out
