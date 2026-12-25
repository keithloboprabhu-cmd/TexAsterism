"""SEC Form D data sets (notices of exempt securities offerings).

Access: https://www.sec.gov/data-research/sec-markets-data/form-d-data-sets (quarterly zips, public).
Terms: SEC fair-access policy; requests carry SEC_CONTACT_EMAIL (never committed).

Form D is used for raises only. It does not name investors.
Kept: filings by any issuer (CIK) that ever gave a Texas address. Dropped at ingest: street
addresses, phone numbers, and every person name (related persons, signers, sales agents).
Amendments share the offering's SEC file number and are collapsed into one raise.
"""
from __future__ import annotations

import io
import json
import re
import zipfile

import duckdb
import pandas as pd

from .. import config
from ..fetch import Fetcher, utc_today
from ..names import clean_display_name, normalize_name, zip5

LANDING = "https://www.sec.gov/data-research/sec-markets-data/form-d-data-sets"
RAW_DIR = config.RAW / "formd"
EXTRACT = config.EXTRACTS / "formd_tx.parquet"
SOURCE = "formd"
FIRST_QUARTER = "2015q1"

SQL = """
SELECT s.ACCESSIONNUMBER AS accession, s.FILE_NUM AS file_num, s.FILING_DATE AS filing_date, s.SUBMISSIONTYPE AS form,
       i.CIK AS cik, i.ENTITYNAME AS name, i.ISSUER_PREVIOUSNAME_1 AS prev_name, i.CITY AS city,
       upper(i.STATEORCOUNTRY) AS state, i.ZIPCODE AS zip, i.ENTITYTYPE AS entity_type,
       i.YEAROFINC_TIMESPAN_CHOICE AS inc_span, i.YEAROFINC_VALUE_ENTERED AS inc_year,
       o.INDUSTRYGROUPTYPE AS industry_group, o.INVESTMENTFUNDTYPE AS fund_type, o.SALE_DATE AS sale_date,
       o.ISEQUITYTYPE AS is_equity, o.ISDEBTTYPE AS is_debt, o.ISOPTIONTOACQUIRETYPE AS is_option,
       o.ISSECURITYTOBEACQUIREDTYPE AS is_underlying, o.ISPOOLEDINVESTMENTFUNDTYPE AS is_pooled,
       o.ISMINERALPROPERTYTYPE AS is_mineral, o.ISTENANTINCOMMONTYPE AS is_tic,
       o.ISBUSINESSCOMBINATIONTRANS AS is_merger, o.TOTALOFFERINGAMOUNT AS offering_amount,
       o.TOTALAMOUNTSOLD AS amount_sold, o.TOTALNUMBERALREADYINVESTED AS n_investors, o.REVENUERANGE AS revenue_range
FROM s JOIN i USING (ACCESSIONNUMBER) JOIN o USING (ACCESSIONNUMBER)
WHERE i.IS_PRIMARYISSUER_FLAG = 'YES'
"""


def download(fetcher: Fetcher | None = None) -> str:
    """Download any quarter not yet on disk. Needs SEC_CONTACT_EMAIL."""
    f = fetcher or Fetcher(user_agent=config.sec_user_agent(), min_interval=0.5)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    page = f.get(LANDING, max_age_days=1).text
    for link in re.findall(r'href="([^"]*\.zip)"', page):
        m = re.search(r"(20\d\dq[1-4])_d", link)
        if not m or m.group(1) < FIRST_QUARTER:
            continue
        out = RAW_DIR / f"{m.group(1)}.zip"
        if not out.exists():
            r = f.get("https://www.sec.gov" + link, max_age_days=None, timeout=180)
            if r.status != 200:
                raise RuntimeError(f"HTTP {r.status} for {link}")
            out.write_bytes(r.content)
    t = f.get("https://www.sec.gov/files/company_tickers.json", max_age_days=7)
    if t.status == 200:
        (RAW_DIR / "tickers.json").write_bytes(t.content)
    (RAW_DIR / "retrieved.txt").write_text(utc_today())
    return utc_today()


def _tsv(z: zipfile.ZipFile, name: str) -> pd.DataFrame:
    member = next(n for n in z.namelist() if n.upper().endswith(name))
    return pd.read_csv(io.BytesIO(z.read(member)), sep="\t", dtype=str, encoding="latin-1", quoting=3, on_bad_lines="skip")


def build_extract(retrieved_at: str | None = None) -> pd.DataFrame:
    stamp = RAW_DIR / "retrieved.txt"
    retrieved_at = retrieved_at or (stamp.read_text().strip() if stamp.exists() else utc_today())
    frames = []
    for path in sorted(RAW_DIR.glob("20*.zip")):
        z = zipfile.ZipFile(path)
        con = duckdb.connect()
        s, i, o = _tsv(z, "FORMDSUBMISSION.TSV"), _tsv(z, "ISSUERS.TSV"), _tsv(z, "OFFERING.TSV")
        for need, df in (("ISBUSINESSCOMBINATIONTRANS", o), ("TOTALNUMBERALREADYINVESTED", o)):
            if need not in df:
                df[need] = None
        con.register("s", s)
        con.register("i", i)
        con.register("o", o)
        q = con.execute(SQL).df()
        q["quarter"] = path.stem
        frames.append(q)
        con.close()
    df = pd.concat(frames, ignore_index=True)
    tx = set(df.loc[df["state"] == "TX", "cik"])
    df = df[df["cik"].isin(tx)].copy()
    df["filing_date"] = pd.to_datetime(df["filing_date"], errors="coerce", format="mixed").dt.date
    df["sale_date"] = pd.to_datetime(df["sale_date"], errors="coerce", format="mixed").dt.date
    df["retrieved_at"] = retrieved_at
    listed = json.loads((RAW_DIR / "tickers.json").read_text()).values()
    tickers: dict[int, str] = {}
    for row in listed:  # first ticker per CIK is the primary listing
        tickers.setdefault(int(row["cik_str"]), row["ticker"])
    df["ticker"] = [tickers.get(int(c)) for c in df["cik"]]
    df = df.sort_values(["filing_date", "accession"]).drop_duplicates("accession")
    config.EXTRACTS.mkdir(parents=True, exist_ok=True)
    df.to_parquet(EXTRACT, index=False, compression="zstd")
    return df


def _true(v) -> bool:
    return str(v).strip().lower() in ("true", "1", "yes")


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def filing_url(cik: str, accession: str) -> str:
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/"


def kind_of(r) -> str:
    """Money type of an offering (SPEC 1.3). Convertibles (debt + option to acquire) count as equity."""
    if _true(r.is_merger):
        return "undisclosed"           # securities issued in a merger are not a venture raise
    eq = _true(r.is_equity) or _true(r.is_option) or _true(r.is_underlying)
    if _true(r.is_debt) and not eq:
        return "debt"
    if eq and not _true(r.is_mineral) and not _true(r.is_tic):
        return "equity"
    return "undisclosed"


def load(con) -> dict:
    from ..db import reset_source
    reset_source(con, SOURCE)
    con.execute(f"CREATE OR REPLACE TABLE raw.formd AS SELECT * FROM read_parquet('{EXTRACT}')")
    df = con.execute("SELECT * FROM raw.formd ORDER BY filing_date, accession").df()
    df = df.astype(object).where(df.notna(), None)
    pooled_ciks = set(df.loc[[_true(p) or g == "Pooled Investment Fund" for p, g in zip(df["is_pooled"], df["industry_group"])], "cik"])
    mentions, locs, events = [], [], []
    for cik, g in df[~df["cik"].isin(pooled_ciks)].groupby("cik", sort=False):
        rows = list(g.itertuples(index=False))
        last = rows[-1]
        tx = [r for r in rows if r.state == "TX"]
        ref = tx[-1]
        mid = f"{SOURCE}:{cik}"
        name = clean_display_name(last.name)
        years = [int(r.inc_year) for r in rows if r.inc_year and str(r.inc_year).isdigit()]
        prev = sorted({clean_display_name(r.prev_name) for r in rows
                       if r.prev_name and str(r.prev_name).strip().lower() not in ("none", "n/a")})
        groups = sorted({r.industry_group for r in rows if r.industry_group})
        mentions.append({
            "mention_id": mid, "source": SOURCE, "family": "sec", "kind": "company", "name": name,
            "name_norm": normalize_name(name), "aliases": [p for p in prev if normalize_name(p) != normalize_name(name)] or None,
            "website": None, "domain": None, "city": ref.city, "state": "TX", "zip": zip5(ref.zip), "country": "US",
            "duns": None, "uei": None, "cik": str(int(cik)), "founded_year": min(years) if years else None,
            "description": None, "sector_hint": None, "first_date": rows[0].filing_date, "last_date": last.filing_date,
            "people": None, "source_url": filing_url(cik, last.accession), "retrieved_at": last.retrieved_at,
            "extra": json.dumps({"industry_groups": groups, "entity_type": last.entity_type,
                                 "recently_incorporated": any(r.inc_span in ("withinFiveYears", "yetToBeFormed") for r in rows),
                                 "large_revenue": rows[0].revenue_range == "Over $100,000,000",
                                 "ticker": last.ticker}),
        })
        seen = set()
        for r in rows:
            key = (r.city, r.state, zip5(r.zip), r.filing_date.year if r.filing_date else None)
            if key not in seen:
                seen.add(key)
                locs.append({"mention_id": mid, "city": r.city, "state": r.state, "zip": zip5(r.zip),
                             "country": "US" if r.state and len(r.state) == 2 else None, "obs_date": r.filing_date,
                             "basis": "filing_address", "source": SOURCE, "source_url": filing_url(cik, r.accession),
                             "retrieved_at": r.retrieved_at})
        offerings: dict[str, list] = {}
        for r in rows:
            offerings.setdefault(r.file_num or r.accession, []).append(r)
        for file_num, fr in offerings.items():
            latest = fr[-1]
            sold = _num(latest.amount_sold)
            when = next((r.sale_date for r in fr if r.sale_date), None) or fr[0].filing_date
            if not sold:
                continue  # nothing sold yet: an open offering is not a raise
            events.append({
                "event_id": f"{SOURCE}:{cik}:{file_num}", "mention_id": mid, "type": "formd", "subtype": None,
                "event_date": when, "date_precision": "day", "amount": sold, "amount_kind": kind_of(latest),
                "label": "Form D raise",
                "detail": json.dumps({"industry_group": latest.industry_group, "offering_amount": _num(latest.offering_amount),
                                      "filings": len(fr), "first_filed": str(fr[0].filing_date),
                                      "last_filed": str(latest.filing_date), "n_investors": _num(latest.n_investors),
                                      "pooled_fund": False}),
                "source": SOURCE, "source_url": filing_url(cik, latest.accession), "source_date": latest.filing_date,
                "retrieved_at": latest.retrieved_at, "confidence": 0.95,
            })
    mdf, ldf, edf = pd.DataFrame(mentions), pd.DataFrame(locs), pd.DataFrame(events)
    con.execute("INSERT INTO clean.mention BY NAME SELECT * FROM mdf")
    con.execute("INSERT INTO clean.location_obs BY NAME SELECT * FROM ldf")
    con.execute("INSERT INTO clean.event BY NAME SELECT * FROM edf")
    return {"mentions": len(mdf), "events": len(edf), "pooled_fund_ciks_skipped": len(pooled_ciks)}
