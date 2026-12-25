"""DalFort Capital Partners (Dallas) industrial portfolio: current tombstones and the realized
table; company name is the logo alt text."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "dalfort-capital"
URLS = ["https://www.dalfortcapital.com/portfolio.html"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = [{"company_name": i["alt"], "status": "active"} for i in soup.select(".tombstone img[alt]")]
    out += [{"company_name": i["alt"], "status": "exited"} for i in soup.select("table img[alt]")]
    return out
