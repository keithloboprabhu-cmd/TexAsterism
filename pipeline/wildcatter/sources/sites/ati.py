"""Austin Technology Incubator (UT Austin) — current companies and graduates.

Current companies are portfolio cards titled "Name – one-line description". The alumni page
lists graduates under "Class of YYYY" headings, one per paragraph; the class year is stored as
`year`. No HQ is stated per company.
"""
import re

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "ati"
URLS = ["https://ati.utexas.edu/companies/", "https://ati.utexas.edu/companies/alumni/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    if "alumni" not in url:
        for h in soup.select("h4.elementor-portfolio-item__title"):
            text = " ".join(h.get_text(" ", strip=True).split())
            parts = re.split(r"\s+[–—-]\s+", text, maxsplit=1)
            out.append({"company_name": parts[0], "cohort": "Current company",
                        "description": parts[1][:200] if len(parts) > 1 else ""})
        return out
    year = ""
    for el in soup.select("h1, div.elementor-widget-container p"):
        text = " ".join(el.get_text(" ", strip=True).replace("\u200b", "").split())
        m = re.fullmatch(r"Class of (\d{4})", text)
        if el.name == "h1":
            year = m.group(1) if m else year
            continue
        if not year:
            continue
        for chunk in re.split(r"\n+", el.get_text("", strip=False)):
            name = " ".join(chunk.replace("\u200b", "").replace("\xa0", " ").split())
            if not name or len(name) > 60 or "@" in name or name.endswith((".", ":")) and not name.endswith(("Inc.", "Co.")):
                continue
            if re.search(r"Austin, TX|University Station|Sign up|©|Postal|Street|Drive", name):
                continue
            a = el.find("a", href=True)
            href = a["href"] if a and a["href"].startswith("http") else ""
            name = re.sub(r"\s*\(.*?\)\s*$", "", name)
            out.append({"company_name": name, "company_url": href, "cohort": f"Class of {year}", "year": year})
    return out
