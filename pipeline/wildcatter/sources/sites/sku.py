"""SKU (Austin consumer-products accelerator) alumni brands.

The A–Z alumni page is a WordPress logo grid: each brand is a linked logo image whose `alt`
text is the brand name (names exist only as alt text — there is no text list). The page gives
no cohort, year or HQ, so those stay empty. Brands whose only link is a social profile keep
the name but get no company_url.
"""
from urllib.parse import urlparse

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "sku"
URLS = ["https://sku.is/alumni/"]
RENDER = False

_NOT_COMPANY_SITES = ("linkedin.com", "instagram.com", "facebook.com", "twitter.com", "x.com", "sku.is",
                      "sku.wpengine.com", "expertcpg.com")


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for img in soup.select("a[href] img[alt]"):
        src = img.get("data-src") or img.get("src") or ""
        name = " ".join(img["alt"].split())
        # alumni logos are the 130x64 thumbnails; everything else is site chrome / sponsors
        if not name or "resize=130%2C64" not in src:
            continue
        href = img.find_parent("a")["href"].strip()
        host = (urlparse(href).hostname or "").lower()
        if any(host == d or host.endswith("." + d) for d in _NOT_COMPANY_SITES) or not href.startswith("http"):
            href = ""
        out.append({"company_name": name, "company_url": href, "sector": "Consumer packaged goods"})
    return out
