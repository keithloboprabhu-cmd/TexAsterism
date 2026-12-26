"""JMI Equity (Baltimore) portfolio. Logo grid: names come from each link's aria-label."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "jmi-equity"
URLS = ["https://www.jmi.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for a in BeautifulSoup(html, "lxml").select('a[href^="/portfolio/"][aria-label]'):
        m = re.match(r"View (.+) company page", a["aria-label"])
        if m:
            out.append({"company_name": m.group(1).strip(), "status": "unknown"})
    return out
