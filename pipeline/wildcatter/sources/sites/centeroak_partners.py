"""CenterOak Partners (Dallas) investments grid: name, one-line description and a category
line ending in Current / Realized."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "centeroak-partners"
URLS = ["https://www.centeroakpartners.com/investments/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for art in soup.select("article.mix"):
        title = art.select_one(".portfolio_title")
        if not title:
            continue
        desc = art.select_one(".portfolio_subtitle")
        cat = art.select_one(".project_category")
        parts = " ".join(cat.get_text(" ", strip=True).split()).removeprefix("In ").split("/") if cat else [""]
        tail = parts[-1].strip().lower()
        out.append({"company_name": title.get_text(" ", strip=True),
                    "status": "exited" if tail == "realized" else "active" if tail in ("current", "active") else "unknown",
                    "sector": parts[0].strip(), "description": desc.get_text(" ", strip=True)[:200] if desc else ""})
    return out
