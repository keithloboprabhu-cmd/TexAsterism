"""LH Capital (Lyda Hill's family investment platform, Dallas) "select portfolio examples".
Only direct investments and loans are listed; the real estate project and fund commitments on
the same carousel are skipped."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "lh-capital"
URLS = ["https://lydahillphilanthropies.org/investments/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for slide in soup.select(".investment-portfolio__slide"):
        kind, name = slide.select_one(".text--overline"), slide.select_one(".text--m")
        if kind and name and kind.get_text(strip=True) in ("Direct Investment", "Loan"):
            out.append({"company_name": name.get_text(" ", strip=True), "status": "unknown"})
    return out
