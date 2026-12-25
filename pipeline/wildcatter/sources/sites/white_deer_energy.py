"""White Deer Energy (Houston) current and prior investments, read from the page's embedded
Next.js data, which states each company's headquarters."""
import json

from bs4 import BeautifulSoup

from ._hq import city_state

KIND = "portfolio"
SLUG = "white-deer-energy"
URLS = ["https://www.whitedeerenergy.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    node = BeautifulSoup(html, "lxml").select_one("#__NEXT_DATA__")
    data = json.loads(node.string)["props"]["pageProps"]["frontmatter"]
    out = []
    for key, status in (("currentPortfolioBand", "active"), ("previousPortfolioBand", "exited")):
        for item in data.get(key, []):
            name = (item or {}).get("portfolioTitle")
            if not name:
                continue
            city, state = city_state(item.get("portfolioHQ") or "")
            out.append({"company_name": name, "hq_city": city.title() if city.isupper() else city,
                        "hq_state": state, "status": status})
    return out
