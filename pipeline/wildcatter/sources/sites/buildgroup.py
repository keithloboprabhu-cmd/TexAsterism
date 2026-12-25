"""BuildGroup (Austin) portfolio. Webflow cards with no text name: the display name comes from
the logo file name, the company link from the popup's website icon."""
import re
from urllib.parse import unquote

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "buildgroup"
URLS = ["https://www.buildgroup.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select(".w-dyn-item"):
        logo = card.select_one("img.company-logo")
        if not logo:
            continue
        stem = unquote(logo["src"].split("/")[-1]).split("_", 1)[-1].rsplit(".", 1)[0]
        stem = re.sub(r"^[0-9a-f]{24}[ _]", "", stem).replace("_", " ")
        name = " ".join(re.sub(r"(?i)[- ]*\b(logo|color|white|black)\b.*$", "", stem).split())
        name = re.sub(r"(?i)logo$", "", name).strip()
        name = name[:1].upper() + name[1:]
        links = [a["href"] for a in card.select(".portfolio-icons-list a[href]")
                 if "linkedin.com" not in a["href"]]
        acquired = any(re.search(r"acqui|press|news", l, re.I) for l in links)
        site = next((l for l in links if not re.search(r"acqui|press|news", l, re.I)), "")
        text = card.select_one(".w-richtext")
        desc = text.get_text(" ", strip=True).split(". ")[0] if text else ""
        out.append({"company_name": name, "company_url": site, "status": "unknown" if not acquired else "exited",
                    "description": desc[:200]})
    return out
