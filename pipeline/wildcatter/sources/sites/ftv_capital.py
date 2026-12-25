"""FTV Capital (San Francisco) portfolio logo wall. Names are only in the profile link slug."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "ftv-capital"
URLS = ["https://www.ftvcapital.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for a in BeautifulSoup(html, "lxml").select('a.box[href*="/portfolio-item/"]'):
        name = a["href"].rstrip("/").split("/")[-1].replace("-", " ").title()
        out.append({"company_name": name, "status": "unknown"})
    return out
