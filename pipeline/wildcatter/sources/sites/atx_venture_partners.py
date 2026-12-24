"""ATX Venture Partners (Austin) companies grid on its home page (#Companies). Webflow CMS cards
carry only a logo image (no alt text), a one-line description, the company's website link and,
for exits, an "Exit" badge image. The company NAME IS NOT PRINTED anywhere on the card, so the
display name is derived from the website's domain label (slingshotaerospace.com ->
"Slingshotaerospace"); match on company_url, not on the name. No per-company HQ is shown."""
from urllib.parse import urlparse

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "atx-venture-partners"
URLS = ["https://www.atxventurepartners.com/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for item in soup.select("#Companies div.company-item, div.companies div.company-item"):
        a = item.select_one("a.company-link[href]")
        if not a or not a["href"].startswith("http"):
            continue
        host = urlparse(a["href"]).netloc.lower().removeprefix("www.")
        label = host.split(".")[0]
        if not label:
            continue
        d = item.select_one(".company-description")
        exited = any((img.get("src") or "").strip() for img in item.select("img.exit-image"))
        out.append({"company_name": label.upper() if len(label) <= 4 and label != "key" else label.capitalize(),
                    "company_url": a["href"].strip(),
                    "status": "exited" if exited else "active",
                    "description": " ".join(d.get_text(" ", strip=True).split())[:200] if d else ""})
    return out
