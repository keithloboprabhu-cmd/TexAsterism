"""Vortus Investments (Fort Worth) portfolio. Logo images only, so the display name is derived
from the logo file name."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "vortus-investments"
URLS = ["https://www.vortus.com/portfolio-2/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for img in soup.select('.entry-content img[class*="wp-image-"]'):
        stem = img.get("src", "").split("/")[-1].rsplit(".", 1)[0]
        stem = re.sub(r"-e\d{8,}$|-\d+x\d+$", "", stem)
        words = [w for w in re.split(r"[-_]+", stem)
                 if w and w.lower() not in ("logo", "official", "white", "circle", "large", "color", "two", "lines", "primary") and not w.isdigit()]
        if words:
            out.append({"company_name": " ".join(words), "status": "unknown"})
    return out
