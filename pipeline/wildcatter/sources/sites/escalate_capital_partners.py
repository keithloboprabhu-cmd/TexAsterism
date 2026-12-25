"""Escalate Capital Partners (Austin) venture debt portfolio. Cards are logos linking to the
company site; the display name comes from the logo file name (the link's domain when the file
name is not usable). Links to third-party profile sites are dropped."""
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "escalate-capital-partners"
URLS = ["https://www.escalatecapital.com/portfolio"]
RENDER = False


def _name(src: str, href: str) -> str:
    stem = src.split("/")[-1].rsplit(".", 1)[0]
    m = re.match(r"(?i)logo_(.+)$", stem)
    if m:
        return " ".join(m.group(1).replace("_", "-").split("-"))
    dom = urlparse(href).netloc.replace("www.", "").split(".")[0]
    return dom.capitalize()


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out, status = [], "unknown"
    for el in soup.select("h2, .investment-card"):
        if el.name == "h2":
            t = el.get_text(strip=True).lower()
            status = "active" if "current" in t else "exited" if "past" in t else status
            continue
        a, img = el.find("a", href=True), el.find("img", src=True)
        if not a or not img:
            continue
        href = a["href"]
        if re.search(r"crunchbase\.com|bing\.com|linkedin\.com", href):
            href = ""
        name = _name(img["src"], a["href"])
        out.append({"company_name": name, "company_url": href, "status": status})
    return out
