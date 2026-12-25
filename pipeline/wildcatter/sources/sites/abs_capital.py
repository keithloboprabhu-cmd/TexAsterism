"""ABS Capital (Baltimore) current and select realized investments."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "abs-capital"
URLS = ["https://www.abscapital.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for item in BeautifulSoup(html, "lxml").select("div.portfolio-item"):
        a = item.select_one("a[title]")
        if a:
            cls = item.get("class", [])
            out.append({"company_name": a["title"].strip(), "status": "exited" if "term-realized" in cls
                        else ("active" if "term-active" in cls else "unknown")})
    return out
