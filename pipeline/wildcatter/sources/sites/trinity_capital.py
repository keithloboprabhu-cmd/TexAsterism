"""Trinity Capital (Phoenix) venture-lending portfolio grid. Names only."""
from bs4 import BeautifulSoup

from ._outstate_common import text_of

KIND = "portfolio"
SLUG = "trinity-capital"
URLS = ["https://trinitycapital.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": text_of(p), "status": "unknown"}
            for p in BeautifulSoup(html, "lxml").select("article p.elementor-portfolio-item__title")]
