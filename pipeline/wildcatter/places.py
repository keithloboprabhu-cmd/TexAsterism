"""Real business locations for the map.

Sources of a street address, each kept only when it reads as a business address:
  * SEC Form D issuer address (latest filing)          key: CIK
  * SBIR.gov award address (latest Texas award)        key: company name
  * SEC Form ADV main office (investors)               key: CRD number; the SEC's own private-residence flag is obeyed
  * the organisation's own website                     key: web domain (places_web.py)

Privacy (SPEC 1.6): an address that could be a home is dropped before anything is written. It is stored nowhere
in the repository, and that organisation stays at its ZIP or city centre on the map.
Geocoding: U.S. Census Bureau batch geocoder (public, no key).
"""
from __future__ import annotations

import csv
import io
import re
import time
import zipfile
from pathlib import Path

import pandas as pd
import requests

from . import config
from .names import normalize_domain, normalize_name, zip5
from .sources.adv import match_key

OUT = config.EXTRACTS / "places_tx.parquet"
CURATED = config.DATA / "curated" / "addresses.csv"      # researched by hand or by an agent, each with its page
CURATED_OUT = config.EXTRACTS / "places_curated.parquet"
GEOCODER = "https://geocoding.geo.census.gov/geocoder/locations/addressbatch"
SEC_LANDING = "https://www.sec.gov/data-research/sec-markets-data/form-d-data-sets"
ADV_LANDING = ("https://www.sec.gov/data-research/sec-markets-data/"
               "information-about-registered-investment-advisers-exempt-reporting-advisers")

# homes, rented mailboxes ("Suite 150-1964", "Box 12", "PMB1470") and care-of lines, which name someone else's office
NEVER = re.compile(r"\b(p\.? ?o\.? ?box|post office box|box\s*#?\s*\d+|mail ?box|pmb\s*#?\s*\d*|no\.\s*\d{3,}|apt\.?|apartment|lot|trlr|trailer|rural route|rr \d)\b"
                   r"|(?:suite|ste\.?|#)\s*#?\s*\d{2,4}\s*-\s*\d{3,}|(?:suite|ste\.?|#)\s*#?\s*\d{5,}|\bc/o\b"
                   # buildings the checks found to be mail drops, virtual offices or registered-agent suites
                   r"|5900 balcones\D+100\b|3723 greenville|1401 lavaca\D+#?155\b|2221 justin|1606 headway|9901 brodie\D+160\b"
                   r"|440 louisiana\D+900\b|1700 s(?:outh|\.)? lamar\D+338\b", re.I)
# street types houses are on: without a suite or a word like 'plaza', never taken for a business
HOME_TYPES = re.compile(r"\b(dr|drive|ln|lane|ct|court|cir|circle|cv|cove|trail|trl|run|bend|pass|way|pl|place|ter|terrace|hollow|xing)\b\.?", re.I)
SUITE = re.compile(r"\b(suite|ste\.?|floor|fl\.?|\d+(st|nd|rd|th) floor|building|bldg\.?)(?=\W|\d|$)", re.I)
UNIT = re.compile(r"(#|\bunit\b)", re.I)
COMMERCIAL = re.compile(
    r"\b(plaza|center|centre|tower|technology|research|industrial|commerce|corporate|business|enterprise|innovation|"
    r"science|executive|fwy|freeway|expy|expressway)\b", re.I)


def current(row: dict) -> bool:
    """Filing and award addresses are shown only as 'filed from here': in spot checks about 1 in 4 recent ones
    and most old ones were out of date or a virtual office. Other sources count unless they cite an old filing."""
    if row.get("source") in ("SEC Form D filing", "SBIR.gov award record"):
        return False
    old = re.search(r"sec\.gov/Archives/edgar/data/\d+/\d{10}(\d\d)", str(row.get("source_url") or ""))
    return not old or int(old.group(1)) >= 25


MAJOR_ROAD = re.compile(r"\b(blvd|boulevard|pkwy|parkway|hwy|highway|fwy|freeway|expy|expressway|congress|loop(?=\s*\d))\b", re.I)


def house_like(street: str) -> bool:
    """A residential street type with nothing to say it is an office."""
    return bool(HOME_TYPES.search(street)) and not (SUITE.search(street) or COMMERCIAL.search(street))


def reads_as_business(street: str, shared_by: int = 1) -> bool:
    """True when a street line is very unlikely to be a home."""
    s = " ".join(str(street or "").split())
    if not s or not re.search(r"\d", s) or NEVER.search(s):
        return False
    if SUITE.search(s):
        return True
    if UNIT.search(s):
        return False                      # '#1204' is as likely a condo as an office
    if HOME_TYPES.search(s) and not COMMERCIAL.search(s):
        return False                      # one person can file for many companies from the same house
    return bool(COMMERCIAL.search(s)) or shared_by >= 3


def _line(a, b) -> str:
    parts = [str(x).strip() for x in (a, b) if isinstance(x, str) and x.strip() and x.strip().lower() not in ("none", "n/a", "na", "-")]
    return ", ".join(parts)


def _key_street(s: str) -> str:
    """Building key: the street line without its suite, for counting how many organisations share it."""
    return re.sub(r"[^a-z0-9]", "", re.split(r"\b(?:suite|ste|floor|fl|unit|bldg|building)\b|#", s.lower())[0])


def from_formd(raw_dir: Path) -> list[dict]:
    latest: dict[str, dict] = {}
    for path in sorted(raw_dir.glob("20*.zip")):
        z = zipfile.ZipFile(path)
        read = lambda stem: pd.read_csv(z.open(next(n for n in z.namelist() if n.upper().split("/")[-1].startswith(stem))),  # noqa: E731
                                        sep="\t", dtype=str, encoding="utf-8", encoding_errors="replace", quoting=3, on_bad_lines="skip")
        iss, off = read("ISSUERS"), read("OFFERING")
        iss = iss[iss["IS_PRIMARYISSUER_FLAG"].fillna("").str.upper().str[:1].isin(["Y", "T", "1"])]
        pooled = set(off.loc[off["INDUSTRYGROUPTYPE"].fillna("") == "Pooled Investment Fund", "ACCESSIONNUMBER"])
        iss = iss[~iss["ACCESSIONNUMBER"].isin(pooled)]
        for r in iss.itertuples(index=False):
            cik = str(r.CIK).lstrip("0")
            latest[cik] = {"kind": "cik", "key": cik, "org": normalize_name(str(r.ENTITYNAME or "")), "street": _line(r.STREET1, r.STREET2), "city": str(r.CITY or ""),
                           "state": str(r.STATEORCOUNTRY or "").upper(), "zip": zip5(r.ZIPCODE), "source": "SEC Form D filing",
                           "source_url": SEC_LANDING, "as_of": path.stem}
    return [v for v in latest.values() if v["state"] == "TX"]      # moved away = not placed


def from_sbir(csv_path: Path) -> list[dict]:
    latest: dict[str, tuple] = {}
    with csv_path.open(newline="", encoding="utf-8", errors="replace") as fh:
        for r in csv.DictReader(fh):
            name = normalize_name(r.get("Company") or "")
            if not name:
                continue
            year = (r.get("Award Year") or "0").strip()
            if year >= latest.get(name, ("0",))[0]:
                latest[name] = (year, {"kind": "name", "key": name, "org": name, "street": _line(r.get("Address1"), r.get("Address2")),
                                       "city": r.get("City") or "", "state": (r.get("State") or "").upper(), "zip": zip5(r.get("Zip")),
                                       "source": "SBIR.gov award record", "source_url": "https://www.sbir.gov/data-resources", "as_of": year})
    return [v for _, v in latest.values() if v["state"] == "TX" and v["as_of"] >= "2015"]


def from_adv(raw_dir: Path) -> list[dict]:
    out = []
    for name in ("exempt", "registered"):
        z = zipfile.ZipFile(raw_dir / f"{name}.zip")
        df = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), dtype=str, encoding="latin-1", low_memory=False)
        df = df[df["Main Office State"] == "TX"]
        for _, r in df.iterrows():
            if str(r.get("Main Office Private Residence Flag") or "").upper() == "Y":
                continue
            base = {"street": _line(r.get("Main Office Street Address 1"), r.get("Main Office Street Address 2")),
                    "city": str(r.get("Main Office City") or ""), "state": "TX", "zip": zip5(r.get("Main Office Postal Code")),
                    "source": "SEC Form ADV main office", "source_url": ADV_LANDING, "as_of": str(r.get("Latest ADV Filing Date") or ""),
                    "declared_business": True}
            for firm in {match_key(str(r.get("Primary Business Name") or "")), match_key(str(r.get("Legal Name") or ""))} - {""}:
                out.append({**base, "kind": "adviser", "key": firm, "org": normalize_name(str(r.get("Primary Business Name") or ""))})
    return out


def from_curated(path: Path = CURATED) -> list[dict]:
    """One row per researched address. `declared_business`: the page it came from presents it as an office."""
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return [{"kind": "entity", "key": normalize_name(r["name"]), "org": normalize_name(r["name"]), "street": r["street"].strip(),
                 "city": r["city"].strip(), "state": "TX", "zip": zip5(r.get("zip")), "source": "Published office address",
                 "source_url": r["source_url"], "as_of": r.get("retrieved_at") or "", "declared_business": r.get("entity") == "investor"}
                for r in csv.DictReader(fh) if r.get("street") and r.get("source_url")]


def build_curated() -> pd.DataFrame:
    """Geocode data/curated/addresses.csv through the same home-address filter as everything else."""
    rows = [r for r in from_curated() if not NEVER.search(r["street"])]          # each page was read and judged one by one
    df = pd.DataFrame(geocode(rows), columns=["kind", "key", "street", "city", "zip", "lat", "lon", "match", "source", "source_url", "as_of"])
    df.to_parquet(CURATED_OUT, index=False, compression="zstd")
    print(f"placed {len(df)} of {len(rows)} researched addresses")
    return df


def keep_business(rows: list[dict]) -> list[dict]:
    """Drop anything that could be a home. 'Shared' counts distinct organisations at one building."""
    shared: dict[tuple, set] = {}
    for r in rows:
        shared.setdefault((_key_street(r["street"]), r["zip"]), set()).add(r.get("org") or r["key"])   # one firm, one vote
    kept = []
    for r in rows:
        s = r["street"]
        if not s or not re.search(r"\d", s) or NEVER.search(s):
            continue
        n = len(shared[(_key_street(s), r["zip"])])
        if (r.get("declared_business") and not house_like(s) and (SUITE.search(s) or not UNIT.search(s))) or reads_as_business(s, n):
            kept.append(r)
    return kept


def geocode(rows: list[dict], session: requests.Session | None = None, batch: int = 2000) -> list[dict]:
    """Census batch geocoder. Rows that do not match are left out (they stay at ZIP level)."""
    s = session or requests.Session()
    s.headers.setdefault("User-Agent", config.GENERIC_UA)
    unique: dict[tuple, str] = {}
    for r in rows:
        unique.setdefault((r["street"], r["city"], r["zip"] or ""), str(len(unique)))
    hits: dict[str, tuple] = {}
    items = list(unique.items())
    for i in range(0, len(items), batch):
        buf = io.StringIO()
        w = csv.writer(buf)
        for (street, city, z), n in items[i:i + batch]:
            w.writerow([n, street, city, "TX", z])
        for attempt in range(4):
            try:
                resp = s.post(GEOCODER, files={"addressFile": ("a.csv", buf.getvalue(), "text/csv")},
                              data={"benchmark": "Public_AR_Current"}, timeout=600)
                resp.raise_for_status()
                break
            except requests.RequestException:
                if attempt == 3:
                    raise
                time.sleep(20 * (attempt + 1))
        for row in csv.reader(io.StringIO(resp.text)):
            if len(row) > 5 and row[2] == "Match":
                lon, lat = row[5].split(",")
                hits[row[0]] = (float(lat), float(lon), row[3])
        print(f"geocoded {min(i + batch, len(items))}/{len(items)}, matched {len(hits)}", flush=True)
        time.sleep(2)
    out = []
    for r in rows:
        hit = hits.get(unique[(r["street"], r["city"], r["zip"] or "")])
        if hit and 25.7 < hit[0] < 36.6 and -106.8 < hit[1] < -93.4:
            out.append({**r, "lat": round(hit[0], 6), "lon": round(hit[1], 6), "match": hit[2]})
    return out


def _near(row: dict, city: str | None, lat: float | None, lon: float | None) -> bool:
    """An address is used only when it agrees with where the record already says the organisation is."""
    if city and row["city"].strip().lower() == city.strip().lower():
        return True
    return lat is not None and ((row["lat"] - lat) ** 2 + ((row["lon"] - lon) * 0.86) ** 2) ** 0.5 * 111 <= 30


class Places:
    """Street-level positions from the two extracts, website first (the organisation's own, current statement)."""

    def __init__(self) -> None:
        self.by: dict[tuple, dict] = {}
        self.old: dict[tuple, dict] = {}      # dated addresses: offered only as 'last filed from here'
        gone = config.DATA / "curated" / "address_withheld.csv"
        self.withheld = {normalize_name(r["name"]) for r in csv.DictReader(gone.open(encoding="utf-8"))} if gone.exists() else set()
        for path in (CURATED_OUT, config.EXTRACTS / "places_web.parquet", OUT):
            if path.exists():
                for r in pd.read_parquet(path).to_dict("records"):
                    if not NEVER.search(r["street"]):
                        (self.by if current(r) else self.old).setdefault((r["kind"], r["key"]), r)

    def _first(self, keys, city, lat, lon, table=None) -> dict | None:
        for k in keys:
            row = (self.by if table is None else table).get(k)
            if row and _near(row, city, lat, lon):
                return row
        return None

    def company(self, c: dict, evidence: list[dict], older: bool = False) -> dict | None:
        if normalize_name(c.get("name") or "") in self.withheld:      # closed, acquired or gone: no office to point at
            return None
        keys = [("entity", normalize_name(c.get("name") or "")), ("domain", normalize_domain(c.get("domain") or ""))]
        keys += [("cik", e["mention_id"].split(":", 1)[1]) for e in evidence if e["mention_id"].startswith("formd:")]
        keys += [("name", normalize_name(e["name_as_seen"])) for e in evidence if e["mention_id"].startswith("sbir:")]
        return self._first(keys, c.get("hq_city"), c.get("lat"), c.get("lon"), self.old if older else None)

    def investor(self, v: dict) -> dict | None:
        if not v.get("tx_based"):
            return None
        keys = [("entity", normalize_name(v["name"])), ("domain", normalize_domain(v.get("website") or "")), ("adviser", match_key(v["name"]))]
        row = self._first(keys, v.get("hq_city"), v.get("lat"), v.get("lon"))
        if row is None and not v.get("hq_city"):
            row = next((self.by[k] for k in keys if k in self.by), None)
        return row


def address_line(row: dict) -> str:
    """'600 Congress Ave, Suite 200, Austin 78701' with tidy capitals."""
    street = re.sub(r"\s*[|•·]\s*", ", ", " ".join(row["street"].split())).strip(" ,")
    street = re.sub(r"(?:\s*,){2,}", ",", street)
    if street.isupper() or street.islower():
        street = re.sub(r"\b(\d+)(St|Nd|Rd|Th)\b", lambda m: m[1] + m[2].lower(), street.title())
    city = row["city"].title() if row["city"].isupper() or row["city"].islower() else row["city"]
    zip_ = row["zip"] if isinstance(row["zip"], str) else ""      # a missing ZIP comes back from parquet as NaN
    return f"{street}, {city} {zip_}".strip()


def build(raw: Path = config.RAW) -> pd.DataFrame:
    rows = from_formd(raw / "formd") + from_sbir(raw / "sbir" / "award_data.csv") + from_adv(raw / "adv")
    kept = keep_business(rows)
    print(f"candidate addresses {len(rows)}, read as business {len(kept)}")
    placed = geocode(kept)
    df = pd.DataFrame(placed, columns=["kind", "key", "street", "city", "zip", "lat", "lon", "match", "source", "source_url", "as_of"])
    web = config.EXTRACTS / "places_web.parquet"
    df.to_parquet(OUT, index=False, compression="zstd")
    print(f"placed {len(df)} at street level" + ("" if not web.exists() else " (plus website addresses in places_web)"))
    return df


if __name__ == "__main__":
    build(Path(__import__("sys").argv[1]) if len(__import__("sys").argv) > 1 else config.RAW)
