"""Urban Capital Network (Houston angel network) portfolio headings linking to companies."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "urban-capital-network"
URLS = ["https://urbancapitalnetwork.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    return [{"company_name": a.get_text(" ", strip=True), "company_url": a["href"], "status": "unknown"}
            for a in soup.select("h4.elementor-heading-title a[href^=http]")]
