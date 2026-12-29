"""Where companies say they are based, read from their own websites (pages collected by `hq_crawl`).

One row per website, in or out of Texas, with the words it rests on. Three kinds of evidence, strongest first (`basis`):
  sentence         the company says it: "headquartered in", "based in", "Austin-based", "our headquarters", "Headquarters: ..."
  structured_data  the schema.org address of the organisation itself
  contact_block    the only city and state in the contact page and footer
Anything that points to more than one place without naming the headquarters is left unknown. So is an office that is not called
the headquarters, a parked or renamed site, and a page that never identifies itself as the company we are looking for.
Street lines are used to recognise an address and then dropped: only city, state and country are kept.

    PYTHONPATH=pipeline python3 -m wildcatter.hq_web        # no network; writes data/extracts/hq_web.parquet
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache

import pandas as pd
from bs4 import BeautifulSoup, Comment

from . import config, geo
from .fetch import Fetcher
from .names import GENERIC_TOKENS, aliases, core_name, normalize_domain, normalize_name, squash

OUT = config.EXTRACTS / "hq_web.parquet"
SAMPLE = config.ROOT / "ops" / "hq" / "sample.csv"
STATS = config.CACHE / "hq_web" / "outcomes.json"
COLS = ["domain", "name", "city", "state", "country", "basis", "quote", "page_url", "retrieved_at"]

# ---- places ------------------------------------------------------------------------------------------
STATES = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA", "Colorado": "CO", "Connecticut": "CT",
    "Delaware": "DE", "District of Columbia": "DC", "Florida": "FL", "Georgia": "GA", "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL",
    "Indiana": "IN", "Iowa": "IA", "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD",
    "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO", "Montana": "MT", "Nebraska": "NE",
    "Nevada": "NV", "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY", "North Carolina": "NC",
    "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK", "Oregon": "OR", "Pennsylvania": "PA", "Puerto Rico": "PR", "Rhode Island": "RI",
    "South Carolina": "SC", "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT", "Virginia": "VA",
    "Washington": "WA", "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY"}
STATE_LOWER = {k.lower(): v for k, v in STATES.items()}
ABBR = set(STATES.values())
PROVINCES = {"Ontario", "Quebec", "Québec", "British Columbia", "Alberta", "Manitoba", "Saskatchewan", "Nova Scotia", "New Brunswick",
             "ON", "QC", "BC", "AB", "MB", "SK", "NS", "NB"}
COUNTRIES = {c: c for c in (
    "Canada|Mexico|Brazil|Argentina|Chile|Colombia|Peru|Uruguay|Costa Rica|Panama|Ecuador|Ireland|France|Germany|Spain|Portugal|Italy|"
    "Netherlands|Belgium|Luxembourg|Switzerland|Austria|Denmark|Sweden|Norway|Finland|Iceland|Estonia|Latvia|Lithuania|Poland|Romania|"
    "Bulgaria|Hungary|Slovenia|Slovakia|Croatia|Serbia|Greece|Cyprus|Malta|Ukraine|Turkey|Israel|Egypt|Nigeria|Kenya|Ghana|Rwanda|Uganda|"
    "South Africa|Morocco|Tunisia|Saudi Arabia|Qatar|Bahrain|Kuwait|India|Pakistan|Bangladesh|Sri Lanka|Singapore|Malaysia|Indonesia|"
    "Thailand|Vietnam|Philippines|Hong Kong|Taiwan|China|Japan|South Korea|Australia|New Zealand|United Arab Emirates|United Kingdom").split("|")}
COUNTRIES |= {"UK": "United Kingdom", "U.K.": "United Kingdom", "England": "United Kingdom", "Scotland": "United Kingdom", "Wales": "United Kingdom",
              "Northern Ireland": "United Kingdom", "UAE": "United Arab Emirates", "The Netherlands": "Netherlands", "Deutschland": "Germany",
              "Korea": "South Korea", "Republic of Korea": "South Korea", "Czech Republic": "Czechia", "Czechia": "Czechia", "Türkiye": "Turkey",
              "Viet Nam": "Vietnam", "México": "Mexico", "Brasil": "Brazil", "España": "Spain"}
# Cities people name without a state. Names shared by two well-known places (Portland, Cambridge, Vancouver, Columbus) are left out.
_ALONE = {
    "TX": "Austin|Dallas|Houston|San Antonio|Fort Worth|El Paso|Plano|Frisco|Round Rock|Lubbock|Corpus Christi|The Woodlands|Sugar Land|Waco|McKinney|College Station",
    "CA": "San Francisco|Los Angeles|San Diego|Palo Alto|Mountain View|Menlo Park|Santa Monica|Oakland|Sunnyvale|Santa Barbara|Irvine|Sacramento|Redwood City|Culver City|San Mateo|South San Francisco",
    "NY": "New York City|New York|NYC|Brooklyn|Manhattan", "MA": "Boston", "IL": "Chicago", "WA": "Seattle", "CO": "Denver|Boulder",
    "GA": "Atlanta", "FL": "Miami|Orlando|Tampa", "PA": "Philadelphia|Pittsburgh", "MI": "Detroit|Ann Arbor", "MN": "Minneapolis",
    "AZ": "Phoenix|Scottsdale", "UT": "Salt Lake City", "NV": "Las Vegas", "TN": "Nashville", "NC": "Raleigh", "OH": "Cincinnati|Cleveland",
    "IN": "Indianapolis", "WI": "Milwaukee", "MD": "Baltimore", "LA": "New Orleans", "MO": "St. Louis", "DC": "Washington, D.C.|Washington D.C.|Washington, DC|Washington DC"}
_WORLD = {
    "United Kingdom": "London|Edinburgh|Bristol", "France": "Paris|Lyon", "Germany": "Berlin|Munich|Hamburg|Cologne", "Netherlands": "Amsterdam|Rotterdam|Eindhoven",
    "Spain": "Barcelona|Madrid", "Portugal": "Lisbon|Porto", "Ireland": "Dublin", "Switzerland": "Zurich|Zürich|Geneva|Lausanne|Basel", "Sweden": "Stockholm",
    "Denmark": "Copenhagen", "Norway": "Oslo", "Finland": "Helsinki", "Estonia": "Tallinn", "Austria": "Vienna", "Belgium": "Brussels", "Italy": "Milan",
    "Poland": "Warsaw|Krakow", "Israel": "Tel Aviv|Tel-Aviv|Jerusalem|Herzliya", "India": "Bangalore|Bengaluru|Mumbai|New Delhi|Hyderabad|Chennai|Pune",
    "Singapore": "Singapore", "Japan": "Tokyo", "South Korea": "Seoul", "China": "Beijing|Shanghai|Shenzhen", "Australia": "Sydney|Brisbane",
    "New Zealand": "Auckland", "Canada": "Toronto|Montreal|Montréal|Calgary|Ottawa", "Mexico": "Mexico City|Monterrey|Guadalajara",
    "Brazil": "São Paulo|Sao Paulo|Rio de Janeiro", "Argentina": "Buenos Aires", "Colombia": "Bogotá|Bogota|Medellín|Medellin", "Kenya": "Nairobi",
    "Nigeria": "Lagos", "United Arab Emirates": "Dubai|Abu Dhabi", "Indonesia": "Jakarta", "Vietnam": "Ho Chi Minh City", "Taiwan": "Taipei"}
ALONE: dict[str, tuple[str | None, str | None, str]] = {}
for _st, _names in _ALONE.items():
    for _n in _names.split("|"):
        ALONE[_n.lower()] = ("New York" if _n in ("NYC", "New York City") else "Washington" if _st == "DC" else _n, _st, "US")
for _co, _names in _WORLD.items():
    for _n in _names.split("|"):
        ALONE[_n.lower()] = (_n, None, _co)
# Regions: the state is certain, the city is not, so the city stays unknown.
for _n, _st in {"San Francisco Bay Area": "CA", "SF Bay Area": "CA", "Bay Area": "CA", "Silicon Valley": "CA", "Southern California": "CA", "Orange County, CA": "CA",
                "Dallas-Fort Worth": "TX", "Dallas/Fort Worth": "TX", "Dallas–Fort Worth": "TX", "DFW": "TX", "Central Texas": "TX", "North Texas": "TX",
                "Research Triangle": "NC", "Upstate New York": "NY", "Northern Virginia": "VA"}.items():
    ALONE[_n.lower()] = (None, _st, "US")
# Places the Census list spells differently or does not hold as a town.
EXTRA_PLACES = {
    "TX": "cypress|kingwood|las colinas|clear lake|driftwood|del valle|spicewood|dfw", "CA": "la jolla|hollywood|sherman oaks|woodland hills|van nuys|north hollywood|venice|playa vista|"
    "ventura|studio city|encino|chatsworth|san pedro|carmel|canoga park|tarzana|northridge", "NY": "brooklyn|manhattan|queens|bronx|staten island|long island city|new york city|astoria",
    "NC": "research triangle park|rtp", "ID": "boise", "TN": "nashville", "IN": "indianapolis", "KY": "louisville|lexington", "GA": "augusta|athens|macon",
    "HI": "honolulu", "VA": "tysons corner|mclean", "DC": "washington", "MN": "saint paul|st. paul", "MO": "saint louis", "FL": "saint petersburg|st. petersburg"}
TOWNSHIP_STATES = {"MA", "CT", "RI", "NH", "VT", "ME", "NJ", "NY", "PA", "MI"}    # towns here are often not Census places
STREET_END = re.compile(r"^(?:.*\b(?:st|street|ave|avenue|blvd|boulevard|rd|road|dr|drive|ln|lane|pkwy|parkway|hwy|highway|way|ct|court|cir|circle|pl|place|"
                        r"plaza|loop|trail|turnpike|tpke|pike|square|sq|floor|fl|suite|ste|unit|building|bldg|box|north|south|east|west|[nsew]{1,2})\b\.?\s*)", re.I)


@lru_cache(maxsize=1)
def _us() -> set[tuple[str, str]]:
    df = pd.read_parquet(geo.US_PLACE_FILE, columns=["state", "city_key"])
    have = set(zip(df["state"], df["city_key"]))
    for st, names in EXTRA_PLACES.items():
        have |= {(st, n) for n in names.split("|")}
    return have


def is_place(city: str, st: str) -> bool:
    return (st, geo.city_key(city)) in _us()


def _title(city: str) -> str:
    c = " ".join(city.split()).strip(" ,.")
    if c.lower() == "new york city":
        return "New York"
    return re.sub(r"(?<=[ -])(Of|The|On|In|Du|De|La)(?= )", lambda m: m.group(0).lower() if m.group(0) in ("Of", "On", "In") else m.group(0), c.title()) if c.isupper() or re.search(r"(^| )(?!of |the |on |in |de |la |del |upon )[a-z]", c) else c


Loc = tuple[str | None, str | None, str]          # city, two-letter state (US only), country
CAP = r"[A-ZÀ-Þ][\w.'’\-]*"
_STATE_RX = "|".join(sorted(map(re.escape, STATES), key=len, reverse=True))
_COUNTRY_RX = "|".join(sorted(map(re.escape, COUNTRIES), key=len, reverse=True))
_PROV_RX = "|".join(sorted(map(re.escape, PROVINCES), key=len, reverse=True))
CITY_STATE = re.compile(rf"({CAP}(?: (?:of|{CAP})){{0,3}})\s*,\s*({_STATE_RX}|D\.?C\.?|[A-Z]{{2}})\b(?!-)(?:\s*,?\s*(?:USA|U\.S\.A?\.?|United States))?")
WORD = r"[A-ZÀ-Þ][A-Za-zÀ-ÿ.'’\-]*"
CITY_COUNTRY = re.compile(rf"({WORD}(?: (?:of|{WORD})){{0,3}})(?: [A-Z]?\d\w*(?: \w{{2,4}})?)?\s*,\s*(?:(?:{_PROV_RX}|{CAP})\s*,\s*)?({_COUNTRY_RX})(?![\w])")
CITY_PROVINCE = re.compile(rf"({CAP}(?: {CAP}){{0,2}})\s*,\s*({_PROV_RX})\b")
_ALONE_RX = re.compile(r"(" + "|".join(sorted(map(re.escape, ALONE), key=len, reverse=True)) + r")(?![\w])(?!-(?!based))", re.I)
FILLER = re.compile(r"^(?:(?:the|beautiful|sunny|downtown|historic|vibrant|central|uptown|midtown|suburban|nearby|north|south|east|west)\s+|(?:heart|city|suburbs|state|great state|hills|outskirts)\s+of\s+|"
                    r"(?:just\s+)?(?:outside|north|south|east|west)(?:\s+of)?\s+)+", re.I)
VAGUE = re.compile(r"\b(suburbs?|outskirts|outside|north of|south of|east of|west of|greater|metro)\b", re.I)


def place_at(text: str) -> tuple[Loc, int] | None:
    """The place named at the very start of `text`, and where the name ends."""
    lead = None if _place_at(text) else FILLER.match(text)          # "South San Francisco" is a city, "sunny San Diego" is not its name
    start = lead.end() if lead else 0
    vague = bool(lead and VAGUE.search(lead.group(0)))
    if m := re.match(r"greater\s+|metro\s+", text[start:], re.I):
        start, vague = start + m.end(), True
    t = text[start:]
    got = _place_at(t)
    if not got:
        return None
    (city, st, co), end = got
    if vague or re.match(r"\s+(?:metro\w*|area|region|suburbs?)\b", t[end:], re.I):
        city = None
    return (city, st, co), start + end


def _place_at(t: str) -> tuple[Loc, int] | None:
    if m := re.match(r"Washington,?\s*D\.?\s?C\.?", t):
        return ("Washington", "DC", "US"), m.end()
    if m := CITY_STATE.match(t):
        st = STATES.get(m.group(2)) or m.group(2).replace(".", "")
        if st in ABBR and (is_place(m.group(1), st) or (st in TOWNSHIP_STATES and len(m.group(1).split()) <= 3)):
            return (_title(m.group(1)), st, "US"), m.end()
        if m.group(2) in PROVINCES:
            return (_title(m.group(1)), None, "Canada"), m.end()
        if m.group(2) in STATES or m.group(2) in ABBR:
            return None                              # a city we cannot find in that state: do not guess
    if m := CITY_COUNTRY.match(t):
        return (_title(m.group(1)), None, COUNTRIES[m.group(2)]), m.end()
    if m := CITY_PROVINCE.match(t):
        return (_title(m.group(1)), None, "Canada"), m.end()
    if (m := _ALONE_RX.match(t)) and m.group(1)[0].isupper():
        return ALONE[m.group(1).lower()], m.end()
    if (m := re.match(rf"({_STATE_RX})\b(?!\s+(?:City|University|Street|Ave))", t)) and m.group(1) not in ("New York", "Washington", "Georgia"):
        return (None, STATES[m.group(1)], "US"), m.end()
    if m := re.match(rf"({_COUNTRY_RX})(?![\w])", t):
        return (None, None, COUNTRIES[m.group(1)]), m.end()
    return None


def where(loc: Loc) -> str:
    """The state, or the country outside the United States: what two statements must agree on."""
    return loc[1] or loc[2]


# ---- addresses ---------------------------------------------------------------------------------------
_LINE = re.compile(rf"([A-Za-zÀ-ÿ][\w.'’\-]*(?:[ ]+[A-Za-zÀ-ÿ][\w.'’\-]*){{0,6}})\s*(,)?\s*\b({_STATE_RX}|[A-Z]{{2}}|Tx|D\.C\.)\b\.?(?:[\s,|]*(?<!\d)(\d{{5}})(?:-\d{{4}})?(?!\d))?", re.I)
UK_POSTCODE = re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}\b")
CA_POSTCODE = re.compile(r"\b[ABCEGHJ-NPRSTVXY]\d[A-Z] ?\d[A-Z]\d\b")
# Template text, and addresses that thousands of companies share because an agent or mail service sits there.
NOT_THEIRS = re.compile(
    r"\b(123|1234|12345)\s+(main|demo|street|fake|any|your|example|elm|business|sample)\b|\banytown\b|your (city|address|street)|459 broadway|500 terry fr|12345(?!\d)|"
    r"16192 coastal|1209 (n\.? |north )?orange|\b8 the green\b|251 little falls|2810 n\.? church|2035 sunset lake|651 n\.? broad|30 n\.? gould|1309 coffeen|"
    r"3411 silverside|1007 n\.? orange|919 n\.? market|131 continental|108 w(est|\.)? 13th|5900 balcones|1401 lavaca|701 tillery|17350 state h|5473 blair|"
    r"548 market|2261 market|340 s\.? lemon|2093 philadelphia|1111b s\.? governors|113 barksdale|registered agent|\bpmb\b|440 n(orth|\.)? barranca|9450 s\.?w\.? gemini|"
    r"1178 broadway|228 park ave|99 wall st|244 (5th|fifth)|447 broadway|169 madison|5830 e(ast|\.)? 2nd|1910 thomes|312 w(est|\.)? 2nd|1621 central|300 delaware|4445 corporation l|"
    r"3 germay|600 n\.? broad|2055 limestone|1968 s\.? coast|1321 upland|2028 e(ast|\.)? ben white|3571 far west|815-?a brazos|5214f? diamond|3400 cottage way|7901 4th|1401 21st st|"
    r"\bp\.? ?o\.? ?box|post office box|\bmail(?:ing)?\b(?! ?(?:us|:|to:|@))|\breturns?\b|\bremit|\bpayments?\b|\bwarehouse|\bfulfil|\bc/o\b|\bregistered (?:office|address)|\bunderwrit|\blockbox|\bfactory\b|\bsq\.? ?ft\b|\b\d\.?\d? ?(?:beds?|baths?|bd|ba)\b|\bview (?:home|property|listing)|\bmove-in\b|"
    r"2443 fillmore|3739 balboa|336 e(ast|\.)? university p", re.I)
# Many companies are registered in these states and based elsewhere, so an address there proves nothing by itself.
REGISTRATION_STATES = {"DE", "WY"}


@dataclass(frozen=True)
class Address:
    loc: Loc
    firm: bool          # has a ZIP code or stands alone on its line, so it is an address and not a passing mention
    text: str           # "Austin, TX 78701": never the street
    theirs: bool = True
    street: bool = False        # a street number stands right before it


def us_addresses(line: str, above: str = "") -> list[Address]:
    """City, state and ZIP in a line. `above` is the text just before it, where the street usually is."""
    out = []
    for m in _LINE.finditer(line):
        raw, comma, state, zip_ = m.groups()
        st = STATE_LOWER.get(state.lower()) or state.replace(".", "").upper()
        full = state.lower() in STATE_LOWER
        if st not in ABBR or not (comma or zip_) or (not full and not zip_ and state not in ABBR and state != "Tx"):
            continue
        if zip_ and (st == "TX") != (zip_[:2] in ("75", "76", "77", "78", "79") or zip_[:3] == "885"):
            continue
        words, city = raw.split(), None
        for k in range(min(4, len(words)), 0, -1):
            tail = " ".join(words[-k:])
            if (tail[0].isupper() or zip_) and is_place(tail, st):
                city = tail
                break
        if not city and st in TOWNSHIP_STATES and zip_:
            tail = STREET_END.sub("", raw).strip()
            city = tail if tail and tail[0].isupper() and len(tail.split()) <= 3 else None
        if not city:
            continue
        before, after = line[:m.start() + len(raw) - len(city)], line[m.end():]
        if city.lower() == "york" and st == "NY" and zip_ != "14592":                # "16th FloorNew York", or "New" ended the line above
            city = "New York"
        alone = not re.search(r"\w", re.sub(r"^.*\d.*$", "", before)) and not re.search(r"\w", re.sub(r"(?i)\b(usa|us|united states|u\.s\.a?\.?)\b", "", after))
        name = _title(city)
        out.append(Address((name, st, "US"), (bool(zip_) or alone) and len(line) <= 160, f"{name}, {st}" + (f" {zip_}" if zip_ else ""),
                           not NOT_THEIRS.search(f"{above} {line}") and st not in REGISTRATION_STATES, bool(re.search(r"\d", f"{above} {before}"))))
    return out


STREET_WORD = re.compile(r"\b(street|st|road|rd|avenue|ave|lane|ln|drive|square|house|floor|park|way|court|place|centre|center|building|tower|suite|county|region|province|po box|and|our|the)\b\.?$|^(floor|suite|unit|level)\b", re.I)


def other_places(line: str) -> list[Address]:
    """Places outside the U.S. in a line, and well-known cities standing alone on it ("London" in a list of offices)."""
    out = []
    for m in CITY_COUNTRY.finditer(line):
        co = COUNTRIES[m.group(2)]
        city = m.group(1)
        before, after = line[:m.start()], line[m.end():]
        if len(city) <= 3 or STREET_WORD.search(city):
            out.append(Address((None, None, co), False, co))                         # "Pembridge Road, United Kingdom": the city is not there
            continue
        ends = not re.search(r"\w", after) and len(line) <= 160                      # an address ends with its country; a headline goes on
        if ends and (re.search(r"\d", before) or not re.search(r"\w", before)):
            out.append(Address((_title(city), None, co), True, f"{_title(city)}, {co}"))
        else:
            out.append(Address((None, None, co), False, co))
    for m in CITY_PROVINCE.finditer(line):
        if CA_POSTCODE.search(line[m.end():m.end() + 12]):
            out.append(Address((_title(m.group(1)), None, "Canada"), len(line) <= 160, f"{_title(m.group(1))}, Canada"))
    if not out:
        if (m := re.search(rf"\b({WORD}(?: {WORD})?), (?:USA|U\.S\.A?\.?|United States)\W*$", line)) and m.group(1) not in STATES and m.group(1) not in ABBR and not us_addresses(line):
            out.append(Address((None, None, "US"), False, line[-40:]))                # "Jersey City, USA": some place in the U.S., state not given
        if m := re.search(rf"(?<![\w-])(?<!New )({_COUNTRY_RX})(?![\w])", line):
            out.append(Address((None, None, COUNTRIES[m.group(1)]), False, COUNTRIES[m.group(1)]))
        elif UK_POSTCODE.search(line) and not re.search(r"\b\d{5}\b", line):
            out.append(Address((None, None, "United Kingdom"), False, "UK"))
        elif CA_POSTCODE.search(line):
            out.append(Address((None, None, "Canada"), False, "Canada"))
    bare = line.strip(" .,:;|•·-–")
    if bare.lower() in ALONE:
        loc = ALONE[bare.lower()]
        out.append(Address(loc, False, bare))
    return out


# ---- pages -------------------------------------------------------------------------------------------
BLOCKS = ["p", "div", "li", "ul", "ol", "address", "section", "article", "header", "footer", "main", "nav", "table", "tr", "td", "th", "dt", "dd",
          "h1", "h2", "h3", "h4", "h5", "h6", "form", "figure", "figcaption", "blockquote", "button", "label"]
# Parts of a page that talk about somebody else.
ELSEWHERE = re.compile(r"testimonial|review|quote|case-?stud|customer|client|portfolio|news|press|blog|post-|article|event|job|career|opening|"
                       r"team|people|person|founder|leader|advisor|board|bio\b|investor|partner|backer|sponsor|speaker|member|dealer|reseller|store-?locat|cookie|modal-?country", re.I)


@dataclass
class Page:
    url: str
    kind: str                       # home | contact | about | other
    retrieved_at: str
    title: str = ""
    names: list[str] = field(default_factory=list)      # what the site calls itself: title, og:site_name, schema.org name, copyright line
    lines: list[str] = field(default_factory=list)      # the page's own words, without the parts about other people
    footer: list[str] = field(default_factory=list)
    text: str = ""                                      # everything visible, for the identity and trap checks
    jsonld: list[dict] = field(default_factory=list)


def _lines(node) -> list[str]:
    t = node.get_text(" ").replace("\xa0", " ").replace("’", "'").replace("‘", "'").replace("‑", "-").replace("\u200b", "")
    return [x for x in (re.sub(r"\s+([,.;:!?])", r"\1", " ".join(line.split())) for line in t.split("\n")) if x]


def read_page(html: str, url: str, kind: str = "home", retrieved_at: str = "") -> Page:
    soup = BeautifulSoup(html, "lxml")
    pg = Page(url, kind, retrieved_at)
    pg.title = " ".join((soup.title.get_text() if soup.title else "").split())[:300]
    for tag in soup.find_all("script", type=re.compile("ld\\+json", re.I)):
        with_out = re.sub(r"^\s*(//)?\s*<!\[CDATA\[|(//)?\s*\]\]>\s*$|[\x00-\x1f]", " ", tag.string or tag.get_text() or "")
        try:
            pg.jsonld.append(json.loads(with_out))
        except ValueError:
            pass
    og = [m.get("content") or "" for m in soup.find_all("meta") if (m.get("property") or m.get("name") or "").lower() in ("og:site_name", "application-name", "og:title")]
    for t in soup(["script", "style", "noscript", "svg", "template", "select", "option", "iframe", "head"]):
        t.decompose()
    for c in soup.find_all(string=lambda s: isinstance(s, Comment)):
        c.extract()
    for br in soup.find_all("br"):
        br.replace_with("\n")
    for b in soup.find_all(BLOCKS):
        b.insert(0, "\n")
        b.append("\n")
    everything = _lines(soup)
    pg.text = "\n".join(everything)
    size = max(len(pg.text), 1)
    foots = soup.find_all("footer") or [e for e in soup.find_all(["div", "section"], attrs={"class": re.compile(r"(^|[-_ ])(site-?)?footer", re.I)})][:3] \
        or [e for e in soup.find_all(["div", "section"], id=re.compile(r"footer", re.I))][:3]
    pg.footer = [x for f in foots for x in _lines(f)]
    if len("".join(pg.footer)) > 0.6 * size and len(everything) > 40:
        pg.footer = []
    copyright_ = [x for x in everything if re.search(r"©|\(c\)|copyright|all rights reserved", x, re.I)][:3]
    pg.names = [pg.title, *og, *(o["name"] for o in organisations(pg.jsonld) if isinstance(o.get("name"), str)), *copyright_]
    drop = []
    for e in soup.find_all(True):
        if e.name in ("html", "body", "main"):
            continue
        mark = " ".join([*(e.get("class") or []), str(e.get("id") or "")])
        if e.name == "blockquote" or (mark and ELSEWHERE.search(mark) and len(e.get_text()) < 0.5 * size):
            drop.append(e)
    for e in drop:
        if not e.decomposed:
            e.decompose()
    pg.lines = _lines(soup)
    return pg


# ---- structured data ---------------------------------------------------------------------------------
NOT_ORG = {"JobPosting", "Event", "Person", "Review", "Offer", "Product", "Article", "NewsArticle", "BlogPosting", "Residence", "Accommodation"}
ORG = re.compile(r"Organization$|Corporation$|Business$|^NGO$|Store$|Restaurant$|Service$|^LocalBusiness|Agency$|Clinic$|^Brand$|Office$")
OTHERS = {"member", "memberOf", "parentOrganization", "subOrganization", "department", "funder", "sponsor", "client", "review", "reviews", "itemReviewed", "performer",
          "provider", "hiringOrganization", "alumniOf", "worksFor", "affiliation", "customer", "location", "jobLocation", "areaServed", "mentions", "author", "brand"}


def organisations(blocks: list) -> list[dict]:
    """The organisations the page describes as itself, not those it mentions."""
    out, stack = [], list(blocks)
    while stack:
        x = stack.pop()
        if isinstance(x, list):
            stack += x
        elif isinstance(x, dict):
            t = x.get("@type")
            types = [str(i) for i in (t if isinstance(t, list) else [t]) if i]
            if any(i in NOT_ORG for i in types):
                continue
            if any(ORG.search(i) for i in types):
                out.append(x)
            stack += [v for k, v in x.items() if k not in OTHERS and isinstance(v, (dict, list))]
    return out


def structured(orgs: list[dict]) -> list[Address]:
    out = []
    for o in orgs:
        addr = o.get("address")
        for a in addr if isinstance(addr, list) else [addr]:
            if isinstance(a, str):
                out += us_addresses(" ".join(a.split()))
                continue
            if not isinstance(a, dict):
                continue
            get = lambda k: " ".join(str(a.get(k) if not isinstance(a.get(k), dict) else a[k].get("name") or "").split()) if a.get(k) else ""   # noqa: E731
            city, region, country, street = get("addressLocality"), get("addressRegion"), get("addressCountry"), get("streetAddress")
            zip_ = get("postalCode")[:5]
            whole = f"{street}, {city}, {region} {zip_}"
            theirs = not NOT_THEIRS.search(whole) and region.upper() not in REGISTRATION_STATES and region.lower() not in ("delaware", "wyoming")
            city = re.split(r"\s*,\s*", city)[0]
            st = STATE_LOWER.get(region.lower()) or (region.upper() if region.upper() in ABBR else None)
            co = COUNTRIES.get(country) or COUNTRIES.get(country.title())
            iso = {"GB": "United Kingdom", "UK": "United Kingdom", "CA": "Canada", "DE": "Germany", "FR": "France", "IN": "India", "IL": "Israel", "AU": "Australia", "SG": "Singapore",
                   "NL": "Netherlands", "SE": "Sweden", "ES": "Spain", "CH": "Switzerland", "IE": "Ireland", "MX": "Mexico", "BR": "Brazil", "DK": "Denmark", "JP": "Japan"}
            co = co or iso.get(country.upper())
            if st and country.upper() == st and is_place(city, st):       # "CA" given as the country of San Francisco
                country = "US"
            american = country.upper() in ("", "US", "USA", "UNITED STATES", "UNITED STATES OF AMERICA", "U.S.", "U.S.A.")
            if st and american and city and is_place(city, st) and not (zip_.isdigit() and (st == "TX") != (zip_[:2] in ("75", "76", "77", "78", "79") or zip_[:3] == "885")):
                out.append(Address((_title(city), st, "US"), True, f"{_title(city)}, {st}", theirs))
            elif co and not american and city and re.fullmatch(r"[^\d,]{2,40}", city):
                out.append(Address((_title(city), None, co), True, f"{_title(city)}, {co}", theirs))
            elif not american or city or region:
                out.append(Address((None, st, co or "US" if american else country or "?"), False, "", theirs))     # unreadable: counts against, never for
    return out


# ---- who the site belongs to ----------------------------------------------------------------------------
PARKED = re.compile(r"(domain|website)( name)? (is|may be) (for sale|available)|buy this domain|this domain (is|has|was)|domain (has )?expired|parked (free|domain)|hugedomains|sedo(parking)?\b|"
                    r"dan\.com|afternic|account (has been )?suspended|default web page|website coming soon|index of /|related searches|slot gacor|\btogel\b|\bjudi\b|situs slot|online casino", re.I)
TAKEN_OVER = re.compile(r"\btoto\b|toto\b|\bslots?\b|\bgacor\b|\bjackpot\b|\bbetting\b|\bcasino|\bviagra\b", re.I)     # in the title: spam now sits on the site
OWNED = re.compile(r"\b(?:is|are|now)( now)?( a)?( proud)? part of (?!the (?:solution|team|future|community|change|movement|process|conversation|problem)|our|your|a\b|an\b|every|this|something)|"
                   r"\b(?:was|been|is now|now) acquired by|\bacquired by [A-Z]|\bjoin(?:s|ed) forces with|\b(?:a|A) (?:wholly[- ]owned )?(?:subsidiary|division) of|"
                   r"\ban? (?:[A-Z][\w&.'-]+ ){1,3}(?:[Cc]ompany|[Bb]rand)\s*(?:$|\n|[.|©])", re.M)


def name_forms(names: list[str]) -> list[tuple[str, str]]:
    """(name as given, letters only) for every name worth looking for, longest first."""
    out: dict[str, str] = {}
    for n in names:
        for v in (n, *aliases(n)):
            norm = normalize_name(v)
            for key in (squash(norm), squash(core_name(norm))):
                if len(key) >= 3:
                    out.setdefault(key, n)
    return sorted(((n, k) for k, n in out.items()), key=lambda t: -len(t[1]))


def _has_word(key: str, text: str) -> bool:
    """`key` (letters only) appears in `text` as whole words, whatever the spacing: 'dataworld' in 'data.world | Catalog'."""
    toks = re.findall(r"[a-z0-9]+", normalize_name(text.replace("|", " ")) if len(text) < 400 else re.sub(r"[^a-z0-9]+", " ", text.lower()))
    for i in range(len(toks)):
        joined = ""
        for t in toks[i:i + 7]:
            joined += t
            if joined == key:
                return True
            if len(joined) >= len(key):
                break
    return False


def identify(domain: str, names: list[str], pages: list[Page]) -> str | None:
    """The company name this site goes by, or None when it never says it is that company."""
    label = squash(re.sub(r"[^a-z0-9]", "", domain.split(".")[0]))
    whole = squash(re.sub(r"[^a-z0-9]", "", domain))
    own = [t for p in pages for t in p.names if t]
    text = " ".join(p.text for p in pages)[:200_000]
    for name, key in name_forms(names):
        if len(key) >= 4 and any(_has_word(key, t) for t in own) or len(key) == 3 and label == key and any(_has_word(key, t) for t in own):
            return name
        like_address = key == label or key == whole or (len(key) >= 5 and key in label) or (len(label) >= 5 and label in key)
        if like_address and _has_word(key, text):
            return name
    return None


# ---- sentences ------------------------------------------------------------------------------------------
_ABBREV = re.compile(r"\b(St|Ft|Mt|Inc|Ltd|Co|Corp|Dr|Mr|Ms|Mrs|U\.S|D\.C|No|vs|approx|Ave|Blvd|Ste|[A-Z])\.$")
# Words between the company and "based in" that hand the sentence to somebody else, or to another time.
BAD_GAP = re.compile(
    r"\b(teams?|offices?|employees|engineers|staff|customers?|clients?|partners?|partnered|partnership|members?|investors?|investment|invested|backed|funded|led by|parent|founders?|co-founders?|ceo|president|director|"
    r"subsidiary|division|unit|portfolio|acquired|joined|merged|companies|businesses|startups|start-ups|firms|organi[sz]ations|people|families|patients|users|students|schools?|university|"
    r"hospitals?|brands|manufacturers|facility|facilities|plant|factory|warehouse|lab|laborator\w+|store|stores|restaurants?|operations|servers?|data cent\w+|who|whose|he|she|his|her|you|your|nonprofit|"
    r"not|formerly|originally|previously|once|used to|until|before|moved from|began|started|will be|soon|if|for (?:sale|rent)|clinics?|agency|sister|affiliate|distributor|supplier|made by|"
    r"available|serves?|serving|hosted|governed|laws?|courts?|incorporated|registered|born|raised|grew|projects?|homes?|properties)\b", re.I)
OTHER_HQ = r"(?:US|U\.S\.|USA|United States|North[- ]America\w*|America\w*|Americas|regional|Europe\w*|EMEA|APAC|Asia\w*|LATAM|UK|sales|satellite|second|dual|former|previous|old|international|division|operational|Texas|California)"
_BASED = r"(?:head-?quartered|proudly based|based|HQ'?e?d|located and headquartered)\s+(?:right\s+here\s+)?(?:(?:out\s+of|in|at|near|from)\s+)(?:and\s+\w+\s+in\s+)?"
HQ_WORD = r"(?:head-?quarters|HQ|head office)"


def _name_rx(names: list[str], called: str) -> str:
    """The company's name as it may be written in running text."""
    seen = []
    for n in dict.fromkeys([called, *names]):
        bare = re.sub(r"\s*\([^)]*\)", "", n)
        for v in (bare, normalize_name(n), core_name(normalize_name(n))):
            toks = re.findall(r"[A-Za-z0-9À-ÿ]+", v)
            if toks and len("".join(toks)) >= 3:
                seen.append(r"[\s.,&+'\-]{0,3}".join(map(re.escape, toks)))
    seen = sorted(dict.fromkeys(s.lower() for s in seen), key=len, reverse=True)
    return r"(?:(?i:" + "|".join(seen or [r"\Zx"]) + r")(?:\.(?:com|io|ai|co))?(?:,?\s*(?i:Inc|LLC|Corp|Corporation|Ltd|Co|PBC|LP)\b\.?)?\s*[®™]?)"


def sentences(line: str) -> list[str]:
    out, cur = [], ""
    for part in re.split(r"(?<=[.!?])\s+", line):
        cur = f"{cur} {part}".strip()
        if not _ABBREV.search(cur):
            out.append(cur)
            cur = ""
    return out + ([cur] if cur else [])


@dataclass(frozen=True)
class Claim:
    loc: Loc
    quote: str
    url: str
    when: str
    strong: bool = True


def _after(text: str) -> list[Loc] | None:
    """The places listed at the start of `text`: 'Austin, Dallas and Houston' -> three. None when it starts with no place."""
    got = place_at(text)
    if not got:
        return None
    locs, end = [got[0]], got[1]
    while m := re.match(r"\s*(?:,\s*and|,\s*with|,|and|&|/|or|\+)\s+(?:in\s+)?", text[end:]):
        more = place_at(text[end + m.end():])
        if not more:
            break
        locs.append(more[0])
        end += m.end() + more[1]
    return locs


def _one(locs: list[Loc]) -> Loc | None:
    if len({where(x) for x in locs}) != 1:
        return None
    return locs[0] if len({x[0] for x in locs}) == 1 else (None, *locs[0][1:])


def _stranger(gap: str, name_rx: str) -> bool:
    """The words right before 'based in' name another organisation: '... with Beta Corp, based in'."""
    tail = re.sub(name_rx, " ", gap).strip(" ,").split()[-2:]
    fine = {"AI", "SaaS", "B2B", "We", "The", "A", "An", "Series", "Company", "Inc", "LLC", "IoT", "US", "Texas", "American", "Corporation", "Benefit", "FinTech", "ML", "R&D", "PropTech"}
    return any(w[:1].isupper() and w.strip(".,()®™") not in fine and not w.isupper() for w in tail)


def _scrub(q: str) -> str:
    q = re.sub(r"\S+@\S+", "…", q)
    return re.sub(r"\+?\(?\d{3}\)?[\s.\-]\d{3}[\s.\-]\d{4}", "…", q)


PEOPLE_NEXT = re.compile(r"[\s,;(]+(?:and\s+|which\s+|that\s+)?(?:(?:is|was|were|are)\s+)?(?:co-?)?(?:founded|led|run|started|created|headed|owned|backed|funded)\s+(?:in\s+\d{4}\s+)?by\b.*$", re.I | re.S)


def _cut(s: str, start: int, end: int) -> str:
    """s[start:end] ending on a whole word, and before any 'founded by ...', which may name a person."""
    part = s[start:end]
    if end < len(s) and re.match(r"\w\w", s[end - 1:end + 1]):
        part = part[:part.rfind(" ")] if " " in part else part
    return PEOPLE_NEXT.sub("", part)


def _quote(subject: str, gap: str, rest: str) -> str:
    """The company's words, cut to the claim. The middle is dropped when it is long or may name a person."""
    rest = _cut(" ".join(rest.split()), 0, 90).rstrip(" ,;")
    if len(gap) > 60 or re.search(r"found|led|by|with|Dr\.|Mr\.|Ms\.", gap):
        gap = " … "
    return _scrub(" ".join(f"{subject}{gap}{rest}".split()))[:160]


def claims_in(page: Page, name_rx: str) -> tuple[list[Claim], bool]:
    """(what this page says about the company's headquarters, whether it said something that cannot be settled)."""
    out, muddled = [], False
    we = r"(?:\b[Ww]e(?:'re| are|'ve been| have been)|\b[Oo]ur (?:company|firm|startup)(?: is| was)?" + (r"|\b[Tt]he [Cc]ompany(?: is)?" if page.kind == "about" else "") + ")"
    subject = rf"(?P<subj>{we}|(?<![\w@./-]){name_rx}(?!'s?\b)(?!\w))"
    based = re.compile(rf"{subject}(?P<gap>(?:[^.!?]|\.(?=\w)){{0,170}}?)\b(?P<trig>{_BASED})")
    fronted = re.compile(rf"(?:^|(?<=[.:;|–-] ))(?P<trig>(?:Proudly\s+)?(?:Head-?quartered|Based|HQ'?d)\s+(?:out\s+of|in|at|near)\s+)")
    possessive = re.compile(rf"(?P<subj>\b[Oo]ur|{name_rx}'s?|\b[Tt]he [Cc]ompany's)\s+(?P<mid>(?:[\w-]+\s+){{0,3}}?)(?P<trig>{HQ_WORD}(?:\s+(?:is|are))?(?:\s+(?:currently|now|proudly|located|based|situated))*\s*(?:,|:)?\s+(?:in|at|near)\s+)")
    label = re.compile(rf"^(?:(?:our|global|corporate|world|worldwide|main|company|the)\s+)*(?:{HQ_WORD}|corporate office|headquarters? address|headquartered in)\s*(?:[:|–—-]|\b(?:in|at)\b|$)\s*(?P<rest>.*)$", re.I)
    be = lambda gap: re.match(rf"(?:\s+(?:{'|'.join(sorted(GENERIC_TOKENS))})\b){{0,2}}\s*(?:,|\(|is\b|was founded|has been|are\b|®|™|$)", gap, re.I) is not None     # noqa: E731
    lines = page.lines
    for i, line in enumerate(lines):
        for s in sentences(line):
            if len(s) > 1200 or s.endswith("?"):
                continue
            for m in based.finditer(s):
                gap = m.group("gap")
                if BAD_GAP.search(gap) or _stranger(gap, name_rx) or not (be(gap) or re.match(we, m.group("subj"))):
                    continue
                locs = _after(s[m.end():])
                if not locs:
                    continue
                loc = _one(locs)
                if not loc:
                    muddled = True
                    continue
                out.append(Claim(loc, _quote(m.group("subj"), gap, _cut(s, m.start("trig"), m.end() + 60)), page.url, page.retrieved_at, "eadquarter" in m.group("trig")))
            for m in fronted.finditer(s):
                got = place_at(s[m.end():])
                if not got:
                    continue
                tail = s[m.end() + got[1]:]
                who = re.match(rf"\s*,?\s*(?:(?:and|with|USA|Texas|the US)\b[^,.]{{0,70}},\s*)?(?:we\b|our (?:company|firm|team|mission|goal)\b|{name_rx}(?!'s?\b)(?!\w))", tail)
                fragment = s == line and i >= 0 and not re.search(r"\w", tail) and (page.kind == "contact" or line in page.footer)
                if not (who or fragment):
                    continue
                locs = _after(s[m.end():])
                loc = _one(locs) if locs else None
                if loc:
                    out.append(Claim(loc, _quote("", "", _cut(s, m.start("trig"), m.end() + got[1] + 30)), page.url, page.retrieved_at, "eadquarter" in m.group("trig")))
                else:
                    muddled = True
            for m in possessive.finditer(s):
                if re.search(rf"\b(?:{OTHER_HQ})\b", m.group("mid"), re.I) or BAD_GAP.search(m.group("mid")):
                    continue
                rest = s[m.end():]
                locs = _after(rest) or [a.loc for a in us_addresses(rest[:120]) if a.theirs][:1]
                loc = _one(locs) if locs else None
                if loc:
                    shown = _quote(m.group("subj") + " ", m.group("mid"), m.group("trig") + (_cut(rest, 0, 60) if _after(rest) else "… " + f"{loc[0]}, {loc[1]}"))
                    out.append(Claim(loc, shown, page.url, page.retrieved_at))
            out += _dash_based(s, name_rx, page)
        m = label.match(line)
        if m and (page.kind in ("contact", "about", "other") or line in page.footer):
            near = [m.group("rest"), *lines[i + 1:i + 6]]
            for j, x in enumerate(near):
                if j and re.search(r"\b(offices?|headquarters|hq)\b", x, re.I):
                    break
                abroad = [a for a in other_places(x) if a.loc[2] != "US" or a.loc[1]]
                hit = [a.loc for a in us_addresses(x) if a.theirs] or [a.loc for a in abroad if a.firm and a.loc[0]]
                bare = place_at(x) if len(x) < 60 else None
                if not hit and j < 2 and bare and bare[0][0] and not re.search(r"[A-Za-z]{3}", x[bare[1]:]):      # "Headquarters / San Francisco"
                    hit = [bare[0]]
                if not hit and j + 1 < len(near) and x[:1].isupper():      # city and state split over two lines
                    hit = [a.loc for a in us_addresses(f"{x} {near[j + 1]}") if a.theirs]
                if not hit and (abroad or re.search(r"@|\d{3}[)\s.-]+\d{3}[\s.-]\d{4}", x)):       # the next office, or past the address
                    break
                if len({where(x_) for x_ in hit}) > 1:
                    muddled = True
                    break
                if hit:
                    out.append(Claim(hit[0], _scrub(f"{line[:m.start('rest')].strip(' :|–—-') or 'Headquarters'}: {hit[0][0] or ''}, {hit[0][1] or hit[0][2]}")[:160], page.url, page.retrieved_at))
                    break
    return out, muddled


def _dash_based(s: str, name_rx: str, page: Page) -> list[Claim]:
    """'Acme is an Austin-based startup', 'As a Houston, Texas-based company, we', 'Austin-based Acme'."""
    out = []
    for m in re.finditer(r"[- ]based\b(?! (?:in|on|out|at|around|upon)\b)", s):
        words = list(re.finditer(r"\S+", s[:m.start()]))[-5:]
        for w in words:
            got = place_at(s[w.start():m.start()]) if s[w.start()].isupper() else None
            if not got or w.start() + got[1] != m.start():
                continue
            before, after = s[:w.start()], s[m.end():]
            lead = re.search(rf"(?:(?P<we>\b[Ww]e(?:'re| are))|(?<![\w@./-])(?P<name>{name_rx})(?!'s?\b)(?:\s*\([^)]*\))?\s*(?:,|is|was founded as)|^\s*(?P<as>As))\s+(?:proud(?:ly)? (?:to be )?)?(?:a|an|the)\s+(?P<gap>(?:[\w-]+,?\s+){{0,4}})$", before)
            if lead:
                if re.search(r"\b(of|by|with|from|for|to|and|former|team|group)\b", lead.group("gap"), re.I):
                    break
                if lead.group("as") and not re.match(rf"[^,.]{{0,60}},\s*(?:we\b|our\b|{name_rx})", after):
                    break
                if re.match(r"\s*(?:\w+\s+){0,3}(?:team of|group of|subsidiary|division|affiliate|investors?|fund|vc|venture capital)\b", after, re.I):
                    break
                out.append(Claim(got[0], _quote(s[lead.start():w.start()], "", _cut(s, w.start(), m.end() + 40)), page.url, page.retrieved_at, False))
            elif re.match(rf"\s+(?:\w[\w-]*\s+){{0,3}}(?:startup|start-up|company|firm)?\s*{name_rx}(?!'s?\b)(?!\w)", after) and (page.kind == "about" or page.kind == "home") \
                    and not re.search(r"\b(with|by|from|via|through|at)\s+$", before):
                out.append(Claim(got[0], _quote("", "", _cut(s, w.start(), m.end() + 60)), page.url, page.retrieved_at, False))
            break
    return out


# ---- the decision -------------------------------------------------------------------------------------
# An office with a qualifier is not the headquarters, and neither is a list of offices.
SIDE_OFFICE = re.compile(rf"\b{OTHER_HQ}\s+(?:head-?quarters|HQ|head office|offices?|branch)\b|\b(?:branch|satellite|remote|local|field|engineering|design|austin|dallas|houston|san antonio|new york|san francisco|london)\s+office\b|"
                         r"\b(?:our|global|other|worldwide|multiple|all)\s+(?:office )?(?:offices|locations)\b|\boffices\s+in\b|\blocations\s+in\b|\b(?:distributors|dealers|resellers|franchise)\b|"
                         r"\b(?:remote-first|fully remote|fully distributed|distributed team|remote team|100% remote)\b", re.I)
LOOSE_HQ = re.compile(r"\b(?:head-?quartered|head-?quarters|HQ)\s*(?:is|are)?\s*(?:located)?\s*(?:in|at|:)\s+")
CREDIT = re.compile(r"(site|website|web|design\w*|develop\w*|built|powered|made|hosted|created|photo\w*|crafted)\s*(&|and \w+\s*)?(with .{0,12} )?(by|in|with)\b|serving|service area|we serve|governed by|laws of|jurisdiction|court|venue|conference|booth", re.I)


def decide(domain: str, names: list[str], pages: list[Page], exited: bool = False) -> tuple[str, dict | None]:
    """(outcome, row). Outcomes: placed | parked | not_named | ambiguous | not_stated.

    `exited`: an investor lists the company as sold. Its old web address may have a new owner with a similar name, so only a
    stated headquarters counts, never an address."""
    if not pages:
        return "not_stated", None
    home = pages[0]
    if PARKED.search(home.title) or TAKEN_OVER.search(home.title) or (len(home.text) < 3000 and PARKED.search(home.text)):
        return "parked", None
    called = identify(domain, names, pages)
    if not called:
        return "not_named", None
    name_rx = _name_rx(names, called)

    def row(loc: Loc, basis: str, quote: str, url: str, when: str) -> tuple[str, dict]:
        return "placed", {"domain": domain, "name": called, "city": loc[0], "state": loc[1], "country": loc[2], "basis": basis,
                          "quote": quote[:160], "page_url": url, "retrieved_at": when}

    # everything the pages say
    claims, muddled = [], False
    for p in pages:
        got, bad = claims_in(p, name_rx)
        claims += got
        muddled |= bad
    owned = any(not re.search(name_rx, m.group(0)) for p in pages for m in OWNED.finditer("\n".join([p.title, *p.lines[:40], *p.footer])))
    org_addr = [(a, p) for p in pages for a in structured([o for o in organisations(p.jsonld)
                if not isinstance(o.get("name"), str) or identify(domain, names, [Page("", "", "", names=[o["name"]])])])]
    block = []
    for p in pages:
        for lines in ([p.lines, p.footer] if p.kind == "contact" else [p.footer]):
            for i, x in enumerate(lines):
                nxt, above = " ".join(lines[i + 1:i + 2]), " ".join(y for y in lines[max(0, i - 3):i] if len(y) < 80)
                if len(x) > 400 or CREDIT.search(x):
                    continue
                here = us_addresses(x, above)
                if not here and len(x) < 60 and len(nxt) < 40:                      # "Austin," / "TX 78701"
                    here = us_addresses(f"{x} {nxt}", above) if not us_addresses(nxt) else []
                block += [(a, p) for a in here + other_places(x)]
    addressed = {where(a.loc) for a, _ in org_addr + block if a.firm and a.theirs}
    loose = set()
    for p in pages:
        for m in LOOSE_HQ.finditer(p.text):
            if (got := place_at(p.text[m.end():m.end() + 80])) and got[0]:
                loose.add(where(got[0]))

    # 1. the company says so
    if muddled:
        return "ambiguous", None
    if owned or exited:             # the page may be giving its owner's address: only a stated headquarters counts, and with an owner only one that names the company
        claims = [c for c in claims if c.strong and (not owned or re.search(name_rx, c.quote))]
        if not claims:
            return "ambiguous" if addressed else "not_stated", None
    if claims:
        states = {where(c.loc) for c in claims}
        if len(states) > 1 or (loose - states) or (addressed and not addressed & states):
            return "ambiguous", None
        cities = {geo.city_key(c.loc[0]) for c in claims if c.loc[0]}
        pick = claims
        if len(cities) > 1:
            strong = {geo.city_key(c.loc[0]) for c in claims if c.loc[0] and c.strong}
            if len(strong) != 1:
                return "ambiguous", None
            pick = [c for c in claims if c.strong and c.loc[0]]
        best = max(pick, key=lambda c: (c.loc[0] is not None, c.strong, -len(c.quote)))
        if best.loc[0] or not addressed:
            return row(best.loc, "sentence", best.quote, best.url, best.when)

    # 2 and 3 need one place and nothing pointing elsewhere
    everywhere = {where(a.loc) for a, _ in org_addr + block if a.theirs}
    said = {where(c.loc) for c in claims}
    side = any(SIDE_OFFICE.search(p.text) for p in pages)
    everywhere |= {where(a.loc) for a, _ in org_addr + block if not a.theirs and len({where(b.loc) for b, _ in org_addr + block}) > 1}
    settled = len(everywhere) == 1 and not (loose - everywhere) and not (said - everywhere) and not side
    if settled:
        firm_org = [(a, p) for a, p in org_addr if a.firm and a.theirs]
        cities = {geo.city_key(a.loc[0]) for a, _ in org_addr + block if a.theirs and a.loc[0]}
        if len(cities) == 1:
            if firm_org:
                a, p = firm_org[0]
                return row(a.loc, "structured_data", f"schema.org address: {a.text}", p.url, p.retrieved_at)
            # a bare "Austin, TX" may be a caption; it needs a ZIP, a street above it, or to be in the footer of two pages
            pages_with = {p.url for _, p in block}
            firm = [(a, p) for a, p in block if a.firm and a.theirs and (re.search(r"\d", a.text) or a.street or not a.loc[1] or len(pages_with) > 1)]
            if firm:
                a, p = max(firm, key=lambda t: len(t[0].text))
                return row(a.loc, "contact_block", a.text, p.url, p.retrieved_at)
    if claims:                      # "based in Texas" with several Texas addresses: the state is stated, the city is not
        best = claims[0]
        return row(best.loc, "sentence", best.quote, best.url, best.when)
    return ("ambiguous" if everywhere else "not_stated"), None


# ---- into the database ------------------------------------------------------------------------------------
SOURCE = "company_site"
CORRECTIONS = config.DATA / "curated" / "hq_corrections.csv"


def corrected(rows: list[dict], fixes: list[dict]) -> list[dict]:
    """Apply what a checker found wrong, by web address, so that a later crawl cannot bring the error back."""
    by = {f["domain"]: f for f in fixes}
    if bad := {f["action"] for f in fixes} - {"replace", "drop"}:
        raise ValueError(f"hq_corrections.csv: unknown action {sorted(bad)}")
    out = []
    for r in rows:
        f = by.get(r["domain"])
        if f is None:
            out.append(r)
        elif f["action"] == "replace":
            out.append({**r, "city": f["city"] or None, "state": f["state"] or None, "country": f["country"], "basis": "reviewed",
                        "quote": f["reason"], "page_url": f["source_url"], "retrieved_at": f["checked_on"]})
    return out


def load(con) -> dict:
    """One mention and one location statement per website. The mention carries a name another source already gives this web
    address, so it joins that company (see `resolve.score_pair`) and can neither create a tracked company nor link two others."""
    from .db import reset_source
    reset_source(con, SOURCE)
    df = pd.read_parquet(OUT)
    df = df.astype(object).where(df.notna(), None)
    ms, ls = [], []
    fixes = pd.read_csv(CORRECTIONS, dtype=str, keep_default_na=False).to_dict("records") if CORRECTIONS.exists() else []
    for r in corrected(df.to_dict("records"), fixes):
        mid, when = f"{SOURCE}:{r['domain']}", pd.Timestamp(r["retrieved_at"]).date()
        ms.append({"mention_id": mid, "source": SOURCE, "family": SOURCE, "kind": "company", "name": r["name"], "name_norm": normalize_name(r["name"]),
                   "website": f"https://{r['domain']}", "domain": r["domain"], "city": r["city"], "state": r["state"], "country": r["country"],
                   "source_url": r["page_url"], "retrieved_at": when, "extra": json.dumps({"basis": r["basis"], "quote": r["quote"]})})
        ls.append({"mention_id": mid, "city": r["city"], "state": r["state"], "country": r["country"], "obs_date": None, "basis": "stated_hq",
                   "source": SOURCE, "source_url": r["page_url"], "retrieved_at": when})
    if ms:
        mdf, ldf = pd.DataFrame(ms), pd.DataFrame(ls)       # noqa: F841  DuckDB reads them by name
        con.execute("INSERT INTO clean.mention BY NAME SELECT * FROM mdf")
        con.execute("INSERT INTO clean.location_obs BY NAME SELECT * FROM ldf")
    return {"mentions": len(ms), "texas": sum(r["state"] == "TX" for r in ms)}


# ---- the run ---------------------------------------------------------------------------------------------
def page_kind(url: str, first: bool) -> str:
    from .hq_crawl import KINDS
    if first:
        return "home"
    path = re.sub(r"^https?://[^/]+", "", url).replace("_", "-")
    return next((k if k != "imprint" else "contact" for k, rx in KINDS if rx.search(path)), "other")


def _one_site(args: tuple[dict, list[str], bool]) -> tuple[str, str, dict | None]:
    rec, names, exited = args
    if rec["status"] != "read":
        return rec["domain"], rec["status"], None
    f, pages, seen = Fetcher(), [], set()
    for i, p in enumerate(rec["pages"]):
        if p["final"] in seen:
            continue
        seen.add(p["final"])
        path, _ = f._cache_paths(p["url"])
        if not path.exists() or normalize_domain(p["final"]) != rec["domain"]:
            continue
        try:
            pages.append(read_page(path.read_bytes().decode("utf-8", errors="replace"), p["final"], page_kind(p["final"], i == 0), p["retrieved_at"]))
        except (ValueError, RecursionError, AssertionError):
            continue
    try:
        outcome, row = decide(rec["domain"], names, pages, exited)
    except RecursionError:
        outcome, row = "not_stated", None
    return rec["domain"], outcome, row


def build(workers: int = 4) -> pd.DataFrame:
    import multiprocessing as mp

    from .hq_crawl import exited, finished, targets
    names, recs, sold = targets(), finished(), exited()
    jobs = [(recs[d], names[d], d in sold) for d in sorted(names) if d in recs]
    with mp.Pool(workers) as pool:
        results = pool.map(_one_site, jobs, chunksize=20)
    df = pd.DataFrame([r for _, _, r in results if r], columns=COLS)
    tally = Counter(o if not o.startswith("http_") else "http_error" for _, o, _ in results)
    tally["sites"], tally["read"] = len(jobs), sum(1 for rec, *_ in jobs if rec["status"] == "read")
    tally["texas"], tally["elsewhere"] = int((df["state"] == "TX").sum()), int((df["state"] != "TX").sum())
    STATS.write_text(json.dumps({"tally": tally, "outcome": {d: o for d, o, _ in results}}, indent=1))
    df.to_parquet(OUT, index=False, compression="zstd")
    print(json.dumps(tally), df["basis"].value_counts().to_dict(), flush=True)
    return df


def draw_sample(df: pd.DataFrame, n: int = 60, seed: int = 7) -> pd.DataFrame:
    """n Texas rows and n from elsewhere, for someone other than the author to check against the pages."""
    df = df.sort_values("domain")
    tx = df["state"] == "TX"
    return pd.concat([df[tx].sample(n, random_state=seed), df[~tx].sample(n, random_state=seed)])


if __name__ == "__main__":
    rows = build()
    SAMPLE.parent.mkdir(parents=True, exist_ok=True)
    draw_sample(rows).to_csv(SAMPLE, index=False)
