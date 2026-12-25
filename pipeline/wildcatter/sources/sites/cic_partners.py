"""CIC Partners (Dallas) investments; names are the popup headings."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "cic-partners"
URLS = ["https://cicpartners.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for pop in soup.select("div.portfolio__popup"):
        name = pop.select_one(".portfolio__popup-name")
        if name:
            text = pop.select_one(".portfolio__popup-text p")
            out.append({"company_name": name.get_text(" ", strip=True), "status": "unknown",
                        "description": text.get_text(" ", strip=True).split(". ")[0][:200] if text else ""})
    return out
