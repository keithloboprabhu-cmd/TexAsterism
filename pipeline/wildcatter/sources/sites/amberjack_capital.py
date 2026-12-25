"""Amberjack Capital Partners (Houston) portfolio. Logo cards with empty alt text, so the
display name is derived from the link slug."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "amberjack-capital"
URLS = ["https://www.amberjackcapital.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for a in soup.select('a.card-link[href^="/investments/"]'):
        slug = a["href"].rstrip("/").split("/")[-1]
        name = " ".join(w if w == "and" else w.upper() if len(w) <= 3 else w.capitalize() for w in slug.split("-"))
        out.append({"company_name": name, "status": "unknown"})
    return out
