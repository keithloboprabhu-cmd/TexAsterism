"""Texas Next Capital (San Antonio lower-middle-market private equity) "Partner Companies".

Each company is a column: a linked logo (empty alt) followed by one paragraph that starts with
the company name ("Capital Precast is the leading ..."). The name is the paragraph text before
the first " is " / " provided ". A company whose logo links to an "...acquires..." announcement
is marked exited. Plant locations in the text are not treated as HQ.
"""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "texas-next-capital"
URLS = ["https://texasnextcapital.com/companies/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for col in soup.select("div.wpb_column"):
        if col.select("div.wpb_column"):  # only leaf columns
            continue
        a = col.select_one(".img-with-aniamtion-wrap a[href]")
        p = col.select_one(".wpb_text_column p")
        if not a or not p:
            continue
        text = p.get_text(" ", strip=True)
        m = re.match(r"^([A-Z][\w&.' -]{1,40}?) (?:is|was|provided|provides) ", text)
        if not m:
            continue
        sold = bool(re.search(r"acquire", a["href"], re.I))
        first = re.split(r"(?<=[.!?])\s", text)[0]
        out.append({"company_name": m.group(1), "company_url": "" if sold else a["href"],
                    "status": "exited" if sold else "active",
                    "description": first[:200]})
    return out
