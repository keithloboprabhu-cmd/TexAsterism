"""Next Coast Ventures (Austin) portfolio. Webflow CMS grid: each card has the company name,
one-line description, "Visit Website" link and a sector tag. The page's Status filter has a single
value, "Sold" (-> exited); cards without it are treated as active, as in the S3 exemplar.
No per-company HQ is shown, so HQ stays empty."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "next-coast-ventures"
URLS = ["https://nextcoastventures.com/portfolio"]
RENDER = False


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for item in soup.select("div.portfolio-grid div.w-dyn-item"):
        name = _text(item.select_one(".portfolio-item-heading"))
        if not name:
            continue
        a = item.select_one("a.portfolio-item-website[href]")
        web = a["href"].strip() if a else ""
        sold = _text(item.select_one(".portfolio-item-status")).lower() == "sold"
        out.append({"company_name": name, "company_url": web if web.startswith("http") else "",
                    "status": "exited" if sold else "active",
                    "description": _text(item.select_one(".portfolio-item-description"))[:200],
                    "sector": _text(item.select_one(".portfolio-item-sector"))})
    return out
