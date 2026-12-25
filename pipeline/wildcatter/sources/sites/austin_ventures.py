"""Austin Ventures (Austin) historical early-stage portfolio: one tile per company with the
name as heading. The firm's site presents it as a track record, so status is unknown."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "austin-ventures"
URLS = ["https://www.austinventures.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    return [{"company_name": h.get_text(" ", strip=True), "status": "unknown"}
            for h in soup.select(".av-masonry-entry h3.av-masonry-entry-title")]
