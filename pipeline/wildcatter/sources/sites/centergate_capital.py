"""Centergate Capital (Austin) portfolio. Wix page: company names are linked headings, followed
by a paragraph that states the headquarters."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "centergate-capital"
URLS = ["https://centergatecapital.com/portfolio"]
RENDER = False

STATES = {"South Carolina": "SC", "Georgia": "GA", "New York": "NY", "California": "CA", "Maryland": "MD",
          "Arizona": "AZ", "New Jersey": "NJ", "Washington": "WA", "Oregon": "OR", "Florida": "FL",
          "Ohio": "OH", "Texas": "TX", "SC": "SC", "GA": "GA", "TX": "TX"}


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    for x in soup(["script", "style"]):
        x.decompose()
    links = {a.get_text(strip=True): a["href"].split("?")[0] for a in soup.select("h2 a[href], h3 a[href]")}
    lines = [l.strip() for l in soup.get_text("\n").splitlines() if l.strip()]
    out, status = [], "active"
    for i, line in enumerate(lines):
        if line == "Exited Investments":
            status = "exited"
        if line not in links:
            continue
        text = lines[i + 1] if i + 1 < len(lines) else ""
        city = state = ""
        m = re.match(r"(?:Headquartered|Based) in ([A-Za-z .'-]+?), ([A-Z]{2}\b|[A-Z][a-z]+(?: [A-Z][a-z]+)?)", text)
        if m and m.group(2) in STATES:
            city, state = m.group(1), STATES[m.group(2)]
        out.append({"company_name": line.title() if line.isupper() else line, "company_url": links[line],
                    "hq_city": city, "hq_state": state, "status": status})
    return out
