"""Health Wildcatters (Dallas health accelerator) — portfolio by cohort year.

The page is a logo gallery per year heading; names exist only as image file names (the `alt`),
often with the founder's name appended ("Company Logo - Founder.png"). The file name is cleaned
(extension, "logo" words and the appended person dropped). Where the file name carries no usable
company name, the link's domain decides (see _BY_DOMAIN, using the slug as the rules allow);
logos with neither are skipped. No HQ is stated.
"""
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "health-wildcatters"
URLS = ["https://healthwildcatters.com/portfolio/"]
RENDER = False

_BY_DOMAIN = {
    "atomisticinsights.com": "Atomistic Insights", "calarisdx.com": "Calaris Dx", "nursingfulltime.com": "NursingFullTime",
    "patientx.net": "PatientX", "nearwave.co": "Nearwave", "powerpercept.com": "PowerPercept",
    "precisionhealthtpa.com": "PrecisionHealth", "acutexr.com": "AcuteXR", "clearsighttx.com": "ClearSight Therapeutics",
    "keyron.com": "Keyron", "myrhythmm.com": "Rhythmm", "teachmemedical.info": "TeachMe Medical",
    "dnasafe.io": "DNAsafe", "freezenit.com": "FreezeNit", "healthiatrx.com": "HealthiaTrx", "mindplus.io": "MindPlus",
    "nexterramd.com": "NexTerra MD", "symtray.com": "Sympal", "rdintercell.com": "LCM Biosensor Technologies",
    "mghealthtech.com": "MG Health Tech", "subqbionics.com": "subQ Bionics", "pollensense.com": "Pollen Sense",
    "sensars.com": "Sensars", "beamwellness.com": "Beam Wellness", "cloud9psych.com": "Cloud 9",
}
_JUNK = re.compile(r"screenshot|artboard|full ?logo|logotype|delta-banner|privacy|maternalapp|vidas sanas|^mountain", re.I)
_DROP = re.compile(r"\b(logo|logos|stock|transparent|bg|final|trans|png|finalizedlogo|notag|current|light|black|color|sky blue)\b|"
                   r"-?\blogo[-_ ]?\d*|\(.*?\)|removebg|preview", re.I)


def _name(alt: str, href: str) -> str:
    host = (urlparse(href).hostname or "").lower().removeprefix("www.")
    if host in _BY_DOMAIN:
        return _BY_DOMAIN[host]
    stem = re.sub(r"(\.(png|jpe?g|svg|webp|gif))+$", "", alt.strip(), flags=re.I)
    if _JUNK.search(stem):
        return ""
    stem = stem.split(" - ")[0]
    stem = _DROP.sub(" ", stem.replace("_", " "))
    stem = re.sub(r"\s*-\s*\d+$|\s+1$", "", " ".join(stem.split()))
    return stem.strip(" -._")


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out, year = [], ""
    for el in soup.select("h2, div.slide"):
        if el.name == "h2":
            t = el.get_text(strip=True)
            year = t if re.fullmatch(r"20\d\d", t) else year
            continue
        img = el.find("img", alt=True)
        a = el.find("a", href=True)
        href = a["href"].strip() if a else ""
        if not img or not year:
            continue
        name = _name(img["alt"], href)
        if not name:
            continue
        if "linkedin.com" in href or not href.startswith("http"):
            href = ""
        out.append({"company_name": name, "company_url": href, "cohort": year, "year": year, "sector": "Health"})
    return out
