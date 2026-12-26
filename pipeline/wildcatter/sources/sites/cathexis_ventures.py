"""Cathexis Ventures (Houston) portfolio. Logo blocks linking to company sites; the display
name comes from the logo file name."""
from urllib.parse import unquote_plus

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "cathexis-ventures"
URLS = ["https://cathexis.ventures/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for fig in soup.select("figure.sqs-block-image-figure"):
        a, img = fig.find("a", href=True), fig.find("img")
        if not a or not img:
            continue
        src = img.get("data-src") or img.get("src") or ""
        stem = unquote_plus(src.split("?")[0].split("/")[-1]).rsplit(".", 1)[0]
        name = " ".join(stem.replace("_", " ").replace("-", " ").split())
        cap = fig.select_one(".image-caption")
        href = a["href"]
        site = href if href.startswith("http") and "ycombinator.com" not in href else ""
        out.append({"company_name": name, "company_url": site, "status": "unknown",
                    "description": cap.get_text(" ", strip=True)[:200] if cap else ""})
    return out
