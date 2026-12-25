"""TDF Ventures (Washington, DC area) company cards; many back faces state "Location: City, ST"."""
from bs4 import BeautifulSoup

from ._outstate_common import city_state

KIND = "portfolio"
SLUG = "tdf-ventures"
URLS = ["https://www.tdfventures.com/companies"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for card in BeautifulSoup(html, "lxml").select("[searchtitle][searchdescription]"):
        name = card["searchtitle"].strip()
        desc, _, loc = card["searchdescription"].partition("Location:")
        city, state = city_state(loc.split("Working with")[0].strip())
        desc = " ".join(desc.split())
        if desc.lower().startswith(name.lower()):
            desc = desc[len(name):].strip()
        out.append({"company_name": name, "hq_city": city, "hq_state": state, "status": "unknown",
                    "description": desc[:200]})
    return out
