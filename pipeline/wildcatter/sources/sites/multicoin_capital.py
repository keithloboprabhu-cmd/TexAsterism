"""Multicoin Capital (Austin, crypto) portfolio. JS-built logo grid: the name is the logo alt
text minus its Light/Dark theme suffix."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "multicoin-capital"
URLS = ["https://multicoin.capital/portfolio/"]
RENDER = True


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for img in soup.select('[class*="Project__StyledLogo"] img[alt]'):
        name = re.sub(r"(?i)\s+(logo\s+)?(light|dark)$|\s+logo$", "", img["alt"]).strip()
        out.append({"company_name": name, "status": "unknown"})
    return out
