"""Trinity Hunt Partners (Dallas) portfolio. Logo grid; company name is the logo alt text."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "trinity-hunt-partners"
URLS = ["https://www.trinityhunt.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    return [{"company_name": img["alt"], "status": "unknown"}
            for img in soup.select('.c-portfolio-partnerships__grid a[href^="/portfolio/"] img[alt]')]
