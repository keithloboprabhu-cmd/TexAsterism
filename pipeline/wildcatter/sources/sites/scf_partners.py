"""SCF Partners (Houston, energy) portfolio listing. Logos only, so the display name is derived
from the company page slug."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "scf-partners"
URLS = ["https://www.scfpartners.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for art in soup.select("article.portfolio-listing"):
        a = art.select_one('a[href*="/portfolio/company/"]')
        if not a:
            continue
        slug = a["href"].rstrip("/").split("/")[-1]
        name = " ".join(w.upper() if len(w) <= 2 else w.capitalize() for w in slug.split("-"))
        summary = art.select_one(".portfolio-listing__body-summary")
        desc = summary.get_text(" ", strip=True).removeprefix("Summary").strip() if summary else ""
        out.append({"company_name": name, "status": "unknown", "description": desc[:200]})
    return out
