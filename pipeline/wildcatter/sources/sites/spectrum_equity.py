"""Spectrum Equity (Boston) portfolio logo tiles; names from logo alt text or profile slug."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "spectrum-equity"
URLS = ["https://www.spectrumequity.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for a in BeautifulSoup(html, "lxml").select("a.company-tile"):
        img = a.find("img", alt=True)
        alt = img["alt"].strip() if img else ""
        if alt.lower().endswith(" logo"):
            name = alt[:-5].strip()
        else:
            name = a.get("href", "").rstrip("/").split("/")[-1].replace("-", " ").title()
        out.append({"company_name": name, "status": "unknown"})
    return out
