"""Texas Tech Accelerator (Lubbock) — cohort announcement posts in the Hub Hustle newsletter.

The post writes each team as "Name |" followed by the founder and a description. Team names are
the bold text before the "|". Founder names are not stored. Cohort year = the announcement year.
"""
import re

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "ttu-accelerator"
URLS = ["https://www.depts.ttu.edu/research/research-park/hustle/posts/2024/04/"
        "igniting-innovation-meet-the-next-wave-of-startups-in-the-texas-tech-accelerator-program.php"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    lines = [" ".join(s.replace("\xa0", " ").split()) for s in soup.get_text("\n").split("\n")]
    text = "\n".join(l for l in lines if l)
    start = text.find("Accelerator Eighth Cohort")
    body = text[start:] if start >= 0 else ""
    year = re.search(r"/posts/(20\d\d)/", url).group(1)
    out = []
    # a team entry is "Name |" (the bar may start the next line) then "Founder, affiliation"
    for m in re.finditer(r"\n([^\n|]{2,60}?)\s*\n?\|", body):
        name = m.group(1).strip()
        if name.endswith((".", ",")) and not name.endswith(("Inc.", "Co.")):
            continue
        out.append({"company_name": re.sub(r",\s*LLC$", "", name), "cohort": "Eighth cohort 2024-2025", "year": year})
    return out
