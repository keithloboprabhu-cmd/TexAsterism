"""Vista Equity Partners (Austin) private equity companies page. Each tile carries data
attributes with status and a search string that ends the blurb with "city, st"."""
import html as ihtml
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "vista-equity-partners"
URLS = ["https://www.vistaequitypartners.com/about/companies/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for tile in soup.select("[data-status][data-search]"):
        img = tile.select_one("img[alt]")
        name = re.sub(r"(?i)^logo of (software )?company (the )?", "", img["alt"] if img else "").strip(" .")
        name = re.sub(r"(?i)^the\s+(?=.* logo\b)|\s+(company\s+)?logo\b.*$", "", name).strip(" .")
        name = name or tile.get("data-title", "").title()
        text = ihtml.unescape(tile["data-search"])
        status = "exited" if tile["data-status"] == "former" else "active"
        m = re.search(r"\.\s+([a-z .'-]+), ([a-z]{2}) (?:current|former)\b", text)
        city, state = (m.group(1).title(), m.group(2).upper()) if m else ("", "")
        out.append({"company_name": name, "hq_city": city, "hq_state": state, "status": status,
                    "sector": tile.get("data-industry", "").replace("-", " ")})
    return out
