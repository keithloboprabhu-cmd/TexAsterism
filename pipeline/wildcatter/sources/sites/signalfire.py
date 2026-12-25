"""SignalFire (San Francisco) portfolio, three paginated pages."""
from bs4 import BeautifulSoup

from ._outstate_common import text_of

KIND = "portfolio"
SLUG = "signalfire"
URLS = ["https://www.signalfire.com/portfolio"] + [
    f"https://www.signalfire.com/portfolio?355aa812_page={n}" for n in (2, 3)]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for item in BeautifulSoup(html, "lxml").select("div.portfolio-item_wrapper"):
        a = item.select_one(".is-name a[href^=http]")
        out.append({"company_name": text_of(item.find("h2")), "company_url": a["href"] if a else "",
                    "status": "unknown", "source_url": "https://www.signalfire.com/portfolio"})
    return out
