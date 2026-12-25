"""Genesis Park (Houston) portfolio grid; company name is the tile heading. The active /
realized filter is applied by script, so status is unknown."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "genesis-park"
URLS = ["https://genesis-park.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    return [{"company_name": h.get_text(" ", strip=True), "status": "unknown"}
            for h in soup.select(".pt-cv-ifield h4")]
