"""Jumana Capital (Houston) investments grid on the home page. Excerpts often open with
"City, ST-based", which is used as the headquarters."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "jumana-capital"
URLS = ["https://jumanacapital.com/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for art in soup.select("article.elementor-portfolio-item"):
        title = art.select_one(".elementor-portfolio-item__title")
        if not title:
            continue
        excerpt = art.select_one(".elementor-portfolio-item__excerpt")
        text = excerpt.get_text(" ", strip=True) if excerpt else ""
        m = re.match(r"^([A-Z][A-Za-z .]+?),\s*([A-Z]{2})[- ]based", text)
        link = art.select_one("a.elementor-post__thumbnail__link[href]")
        href = link["href"].split("#")[0] if link else ""
        out.append({"company_name": title.get_text(" ", strip=True),
                    "company_url": "" if "linkedin.com" in href or not href.startswith("http") else href,
                    "hq_city": m.group(1) if m else "", "hq_state": m.group(2) if m else "",
                    "status": "unknown", "description": text.split(". ")[0][:200]})
    return out
