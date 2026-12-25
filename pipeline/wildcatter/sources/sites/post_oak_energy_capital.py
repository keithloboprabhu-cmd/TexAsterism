"""Post Oak Energy Capital (Houston) current and realized investments. Logo cards with no text
name, so the display name is derived from the link slug."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "post-oak-energy-capital"
URLS = ["https://www.postoakenergy.com/portfolio/current-investments/",
        "https://www.postoakenergy.com/portfolio/realized-investments/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    status = "exited" if "realized" in url else "active"
    out = []
    for art in soup.select("article.entry"):
        a = art.select_one("a[href]")
        if not a:
            continue
        slug = re.sub(r"-copy(-\d+)?$", "", a["href"].rstrip("/").split("/")[-1])
        name = " ".join(w.upper() if w in ("llc", "ii", "iii", "iv", "v", "vi", "cpx", "lp") else w.capitalize()
                        for w in slug.split("-"))
        year = re.search(r"Initial Investment:\s*(\d{4})", art.get_text(" ", strip=True))
        out.append({"company_name": name, "status": status,
                    "first_investment_year": year.group(1) if year else ""})
    return out
