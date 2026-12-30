"""Form D notices filed since the SEC's newest quarterly data set, read one by one from EDGAR's nightly index.

Access: https://www.sec.gov/Archives/edgar/daily-index/ (public, no key), then each notice listed there. The index does not say
where an issuer is, so every Form D is opened once and only the Texas ones are kept, by the rule formd.py uses. At six a
second a normal week takes about four minutes.

The quarterly data set is the record. As soon as it covers a notice, the copy kept here is dropped.
Street addresses, phone numbers and signatures are never stored; officer names are kept only to match records, as in formd.py.
"""
from __future__ import annotations

import json
import re
import threading
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pandas as pd

from .. import config
from ..names import zip5
from . import formd

EXTRACT = formd.RECENT
STATE = config.EXTRACTS / "formd_recent.json"       # the last index day read in full, and notices that did not open
ROOT = "https://www.sec.gov/Archives/"
PER_SECOND = 6                                      # the SEC ceiling is 10
LINE = re.compile(r"^(D|D/A)\s{2,}.*?(\d{4}-?\d{2}-?\d{2})\s+(edgar/data/\d+/(\d{10}-\d{2}-\d{6})\.txt)\s*$")


BLANK = {"", "n/a", "na", "none", "null", "nan", "#n/a"}      # what filers type for "nothing", and the quarterly file reads as empty


class Stop(RuntimeError):
    """The SEC refuses this reader. Nothing more is asked of it today."""


class Reader:
    """Several requests may be under way, but they start no closer together than the limit."""
    def __init__(self, session=None):
        self.s, self.lock, self.next = session or formd._session(), threading.Lock(), 0.0

    def get(self, path: str):
        for attempt in range(4):
            with self.lock:
                wait = self.next - time.monotonic()
                self.next = max(self.next, time.monotonic()) + 1 / PER_SECOND
            if wait > 0:
                time.sleep(wait)
            r = self.s.get(ROOT + path, timeout=60)
            if r.status_code == 403:
                raise Stop(f"the SEC refused {path}")
            if r.status_code == 404:
                return None
            if r.status_code == 200:
                return r
            print(f"formd recent: answer {r.status_code} for {path}, trying again", flush=True)
            time.sleep(5 * (attempt + 1))
        return None


def quarter(d: date) -> str:
    return f"{d.year}q{(d.month + 2) // 3}"


def index_days(rd: Reader, after: date, until: date) -> list[date]:
    """The days after `after` for which EDGAR has a nightly form index."""
    out, q = [], date(after.year, 3 * ((after.month - 1) // 3) + 1, 1)
    while q <= until:
        r = rd.get(f"edgar/daily-index/{q.year}/QTR{(q.month + 2) // 3}/index.json")
        for x in r.json()["directory"]["item"] if r else []:
            m = re.fullmatch(r"form\.(\d{4})(\d\d)(\d\d)\.idx", x["name"])
            if m and after < (d := date(*map(int, m.groups()))) <= until:
                out.append(d)
        q = (q + timedelta(days=100)).replace(day=1)
        q = date(q.year, 3 * ((q.month - 1) // 3) + 1, 1)
    return sorted(out)


def listed(index: str) -> dict[str, str]:
    """{accession: path} of the Form D notices in one nightly index. A notice with several issuers is listed under each."""
    return {m[4]: m[3] for m in map(LINE.match, index.splitlines()) if m}


def parse(text: str) -> dict | None:
    """One notice as a row of the quarterly extract. None for a test filing."""
    head, xml = text.split("</SEC-HEADER>", 1)
    x = ET.fromstring(re.search(r"<XML>\s*(.*?)\s*</XML>", xml, re.S)[1])
    if (x.findtext("testOrLive") or "LIVE").strip().upper() == "TEST":
        return None
    iss, off = x.find("primaryIssuer"), x.find("offeringData")
    def t(node, path):
        v = (node.findtext(path) or "").strip() if node is not None else ""
        return None if v.lower() in BLANK else v

    h = lambda label: (m[1].strip() if (m := re.search(rf"^\s*{label}:\s*(\S.*)$", head, re.M)) else None)  # noqa: E731
    yes = lambda path: (t(off, path) or "").lower() in ("true", "1", "y", "yes")  # noqa: E731
    num = lambda v: pd.to_numeric(v, errors="coerce")  # noqa: E731
    day = lambda v: d.date() if pd.notna(d := pd.to_datetime(v, errors="coerce")) else None  # noqa: E731
    sec = "typesOfSecuritiesOffered/"
    prev = [v.text.strip() for tag in ("issuerPreviousNameList", "edgarPreviousNameList")
            for v in list(iss.iterfind(f"{tag}/value"))[:3] + list(iss.iterfind(f"{tag}/previousName"))[:3] if v.text and v.text.strip()]
    people = [" ".join(p for p in (t(n, "firstName"), t(n, "lastName")) if p) for n in x.iterfind("relatedPersonsList/relatedPersonInfo/relatedPersonName")]
    span = next((c.tag for c in iss.find("yearOfInc") if c.tag != "value"), None) if iss.find("yearOfInc") is not None else None
    filed = day(h("FILED AS OF DATE"))
    return {
        "accession": h("ACCESSION NUMBER"), "file_num": h("SEC FILE NUMBER"), "form": t(x, "submissionType"), "filing_date": filed,
        "cik": (t(iss, "cik") or "").lstrip("0") or None, "name": t(iss, "entityName"),
        "previous_names": "|".join(dict.fromkeys(p for p in prev if p.lower() not in BLANK)),
        "city": t(iss, "issuerAddress/city"), "state": (t(iss, "issuerAddress/stateOrCountry") or "").upper() or None,
        "zip": zip5(t(iss, "issuerAddress/zipCode")), "jurisdiction": t(iss, "jurisdictionOfInc"), "entity_type": t(iss, "entityType"),
        "year_inc_choice": span, "year_inc": num(t(iss, "yearOfInc/value")),
        "industry_group": t(off, "industryGroup/industryGroupType"), "fund_type": t(off, "industryGroup/investmentFundInfo/investmentFundType"),
        "revenue_range": t(off, "issuerSize/revenueRange"), "sale_date": day(t(off, "typeOfFiling/dateOfFirstSale/value")),
        "is_equity": yes(sec + "isEquityType"), "is_debt": yes(sec + "isDebtType"),
        "is_option": yes(sec + "isOptionToAcquireType") or yes(sec + "isSecurityToBeAcquiredType"),
        "is_pooled": yes(sec + "isPooledInvestmentFundType"), "is_tic": yes(sec + "isTenantInCommonType"),
        "is_mineral": yes(sec + "isMineralPropertyType"),
        "is_merger": yes("businessCombinationTransaction/isBusinessCombinationTransaction"),
        "total_offering": num(t(off, "offeringSalesAmounts/totalOfferingAmount")), "total_sold": num(t(off, "offeringSalesAmounts/totalAmountSold")),
        "n_investors": num(t(off, "investors/totalNumberAlreadyInvested")), "quarter": quarter(filed),
        "people": "|".join(list(dict.fromkeys(p for p in people if p))[:12]) or None,
    }


def wanted(r: dict, known: set[str]) -> bool:
    """A Texas address, or an issuer already on record. An amendment by an issuer not on record waits for the quarterly file,
    because its first notice, and so the date of its raise, is not known here."""
    return r["cik"] in known or (r["state"] == "TX" and r["form"] == "D")


def refresh(retrieved_at: str, until: date | None = None, reader: Reader | None = None) -> pd.DataFrame:
    """Reads every index day since the last one read. Each finished day is saved, so a stopped run goes on where it was."""
    rd = reader or Reader()
    base = pd.read_parquet(formd.EXTRACT, columns=["accession", "cik", "filing_date"])
    covered = pd.Timestamp(base["filing_date"].max()).date()
    held = pd.read_parquet(EXTRACT) if EXTRACT.exists() else pd.DataFrame()
    st = json.loads(STATE.read_text()) if STATE.exists() else {"through": None, "missed": {}}
    if len(held):
        held = held[~held["accession"].isin(set(base["accession"])) & (pd.to_datetime(held["filing_date"]).dt.date > covered)]
    end = date(covered.year, 3 * ((covered.month + 2) // 3), 28) + timedelta(days=4)
    end -= timedelta(days=end.day)                  # the quarterly file covers its whole quarter
    after = max(end, date.fromisoformat(st["through"])) if st["through"] else end
    known, rows, n = set(base["cik"].dropna()), held.to_dict("records"), 0
    known |= {r["cik"] for r in rows}
    missed = {a: p for a, p in st["missed"].items() if a not in set(base["accession"])}

    def save(through: date) -> pd.DataFrame:
        df = pd.DataFrame(rows, columns=[*pd.read_parquet(formd.EXTRACT).columns])
        df = df.drop_duplicates("accession").sort_values(["filing_date", "accession"], key=lambda c: c.astype(str)).reset_index(drop=True)
        df.to_parquet(EXTRACT, index=False, compression="zstd")
        STATE.write_text(json.dumps({"through": through.isoformat(), "missed": dict(sorted(missed.items()))}, indent=1) + "\n")
        return df

    def read(item):
        a, path = item
        try:
            r = rd.get(path)
            return a, path, parse(r.text) if r else False
        except Stop:
            raise
        except Exception as e:      # one odd notice is noted and tried again next time
            print(f"formd recent {a}: {type(e).__name__}: {str(e)[:120]}")
            return a, path, False

    def take(todo: dict[str, str]) -> None:
        with ThreadPoolExecutor(6) as pool:
            for a, path, r in pool.map(read, todo.items()):
                missed.pop(a, None)
                if r is False:
                    missed[a] = path
                elif r and wanted(r, known):
                    known.add(r["cik"])
                    rows.append({**r, "retrieved_at": retrieved_at})

    if missed:
        take(dict(missed))
    out = save(after)
    for d in index_days(rd, after, until or date.fromisoformat(retrieved_at)):
        r = rd.get(f"edgar/daily-index/{d.year}/QTR{(d.month + 2) // 3}/form.{d:%Y%m%d}.idx")
        if r is None:
            print(f"formd recent {d}: the index did not open; stopping here")
            break
        todo = listed(r.text)
        take(todo)
        n += len(todo)
        out = save(d)
        print(f"formd recent {d}: {len(todo)} notices, {len(out)} Texas ones held", flush=True)
    if len(out):
        print(f"formd recent: {n} notices read, {len(out)} Texas ones since {end}, {len(missed)} did not open")
    return out
