"""Stellus Capital Management (Houston, private credit) portfolio grid: name, industry and
current/realized flag are stated per tile."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "stellus-capital"
URLS = ["https://www.stelluscapital.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for a in soup.select("a.grid-item"):
        name = a.select_one(".logo-info .h5")
        if not name:
            continue
        flags = a.get("data-current", "")
        status = "active" if "current" in flags.replace("all", "") else "exited" if "realized" in flags else "unknown"
        ind = [p for p in a.select(".logo-info p") if p.get_text().strip().upper().startswith("INDUSTRY")]
        sector = "; ".join(s.strip() for s in list(ind[0].stripped_strings)[1:]) if ind else ""
        out.append({"company_name": name.get_text(" ", strip=True), "status": status, "sector": sector})
    return out
