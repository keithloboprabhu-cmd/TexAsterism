"""SBIR/STTR awards (SBIR.gov bulk award file).

Access: https://www.sbir.gov/data-resources -> award_data.csv (public, no key, ~370 MB).
Terms: U.S. government work, public domain.

What we keep: awards to firms with at least one Texas-addressed award, including those firms'
awards at non-Texas addresses (that is how a move in or out of Texas is seen).
What we drop at ingest: street address, contact and principal-investigator names, phones, emails.
"""
from __future__ import annotations

import json
import re

import duckdb
import pandas as pd
from rapidfuzz import fuzz

from .. import config
from ..fetch import utc_today
from ..names import aliases, clean_display_name, normalize_domain, normalize_name, zip5

URL = "https://data.www.sbir.gov/awarddatapublic/award_data.csv"
LANDING = "https://www.sbir.gov/data-resources"
RAW_FILE = config.RAW / "sbir" / "award_data.csv"
EXTRACT = config.EXTRACTS / "sbir_tx.parquet"
SOURCE = "sbir"
FAMILY = "federal_awards"

KEEP = """
    Company AS company, "Award Title" AS title, Agency AS agency, Branch AS branch, Phase AS phase,
    Program AS program, "Agency Tracking Number" AS tracking_no, Contract AS contract_no,
    try_strptime("Proposal Award Date", '%m/%d/%Y')::DATE AS award_date,
    try_strptime("Contract End Date", '%m/%d/%Y')::DATE AS end_date,
    try_cast("Award Year" AS INTEGER) AS award_year,
    try_cast(replace("Award Amount", ',', '') AS DOUBLE) AS amount,
    nullif(regexp_replace(coalesce(Duns, ''), '[^0-9]', '', 'g'), '') AS duns,
    try_cast("Number Employees" AS INTEGER) AS employees,
    "Company Website" AS website, City AS city, upper(State) AS state, Zip AS zip,
    "Topic Code" AS topic_code, left(Abstract, 700) AS abstract
"""


def download(max_age_days: int = 25) -> str:
    """Fetch the bulk file (streamed, with the project UA). Returns retrieval date."""
    import time

    import requests
    RAW_FILE.parent.mkdir(parents=True, exist_ok=True)
    stamp = RAW_FILE.with_suffix(".retrieved")
    if RAW_FILE.exists() and stamp.exists() and (time.time() - RAW_FILE.stat().st_mtime) < max_age_days * 86400:
        return stamp.read_text().strip()
    with requests.get(URL, headers={"User-Agent": config.GENERIC_UA}, stream=True, timeout=120) as r:
        r.raise_for_status()
        with RAW_FILE.open("wb") as fh:
            for chunk in r.iter_content(1 << 20):
                fh.write(chunk)
    stamp.write_text(utc_today())
    return utc_today()


EMAIL_RE = re.compile(r"[A-Za-z0-9_.+-]+@([A-Za-z0-9-]+\.[A-Za-z0-9.-]*[A-Za-z]{2,})")
PHONE_RE = re.compile(r"\(?\b[2-9]\d{2}\)?[-. ]\d{3}[-. ]\d{4}\b")


def scrub(df: pd.DataFrame) -> pd.DataFrame:
    """No personal contact details: an email typed as a website keeps only its domain;
    emails and phone numbers inside free text are removed."""
    for col in df.columns:
        if df[col].dtype == object or str(df[col].dtype) in ("str", "string"):
            fix = (lambda v: EMAIL_RE.sub(r"\1", v)) if col == "website" else (lambda v: EMAIL_RE.sub("[removed]", v))
            df[col] = df[col].map(lambda v: PHONE_RE.sub("[removed]", fix(v)) if isinstance(v, str) else v)
    return df


def build_extract(retrieved_at: str | None = None) -> pd.DataFrame:
    """Raw CSV -> Texas-linked slice without personal fields -> committed parquet."""
    retrieved_at = retrieved_at or utc_today()
    con = duckdb.connect()
    con.execute(f"""
        CREATE TABLE s AS SELECT {KEEP} FROM read_csv('{RAW_FILE}', all_varchar=true, header=true,
            quote='"', escape='"', max_line_size=20000000, strict_mode=false, parallel=false)
    """)
    df = con.execute("""
        WITH tx AS (SELECT DISTINCT duns FROM s WHERE state = 'TX' AND duns IS NOT NULL),
             txn AS (SELECT DISTINCT upper(company) AS c FROM s WHERE state = 'TX')
        SELECT s.* FROM s
        WHERE state = 'TX' OR duns IN (SELECT duns FROM tx) OR upper(company) IN (SELECT c FROM txn)
        ORDER BY award_date, tracking_no
    """).df()
    df = scrub(df)
    df["retrieved_at"] = retrieved_at
    config.EXTRACTS.mkdir(parents=True, exist_ok=True)
    df.to_parquet(EXTRACT, index=False, compression="zstd")
    return df


MAX_NAMES_PER_DUNS = 3


def valid_duns(v) -> str | None:
    """Nine digits (leading zeros restored); repeated or sequential filler values are rejected."""
    if not isinstance(v, str) or not v.isdigit() or not 7 <= len(v) <= 9:
        return None
    v = v.zfill(9)
    return None if len(set(v)) <= 2 or v in ("123456789", "987654321") else v


def _phase(p: str | None) -> str:
    p = (p or "").lower()
    if "ii" in p and "iii" not in p:
        return "phase-2"
    if "iii" in p:
        return "phase-3"
    if "i" in p:
        return "phase-1"
    return "phase-unknown"


def load(con) -> dict:
    """Extract parquet -> raw.sbir + clean.mention / location_obs / event."""
    from ..db import reset_source
    reset_source(con, SOURCE)
    con.execute(f"CREATE OR REPLACE TABLE raw.sbir AS SELECT * FROM read_parquet('{EXTRACT}')")
    df = con.execute("SELECT * FROM raw.sbir WHERE company IS NOT NULL").df()
    df = df.astype(object).where(df.notna(), None)
    df["name_norm"] = df["company"].map(normalize_name)
    df["zip5"] = df["zip"].map(zip5)
    df["duns"] = df["duns"].map(valid_duns)
    # A DUNS number used under several unrelated names is a placeholder or a typo, not an identifier.
    spread = df.dropna(subset=["duns"]).groupby("duns")["name_norm"].nunique()
    shared = set(spread[spread > MAX_NAMES_PER_DUNS].index)
    df["duns"] = [None if d in shared else d for d in df["duns"]]
    # SBIR rows sometimes carry another firm's DUNS. Keep it only on names that resemble the
    # name it appears with most.
    main = df.dropna(subset=["duns"]).groupby("duns")["name_norm"].agg(lambda s: s.value_counts().index[0]).to_dict()
    df["duns"] = [d if d is None or d not in main or fuzz.token_set_ratio(n, main[d]) >= 70 else None
                  for d, n in zip(df["duns"], df["name_norm"])]
    # One mention per firm: DUNS when present, otherwise normalised name.
    name_duns = (df.dropna(subset=["duns"]).groupby("name_norm")["duns"].agg(lambda s: s.value_counts().index[0]).to_dict())
    df["firm_key"] = [d if isinstance(d, str) and d else name_duns.get(n) or "n-" + n.replace(" ", "-")
                      for d, n in zip(df["duns"], df["name_norm"])]
    mentions, locs, events = [], [], []
    for key, g in df.groupby("firm_key", sort=False):
        g = g.sort_values("award_date", na_position="first")
        last = g.iloc[-1]
        tx = g[g["state"] == "TX"]
        ref = tx.iloc[-1] if len(tx) else last   # latest Texas address describes the Texas presence
        mid = f"{SOURCE}:{key}"
        names = list(dict.fromkeys(clean_display_name(n) for n in g["company"] if isinstance(n, str)))
        display = clean_display_name(last["company"])
        web = next((w for w in reversed(list(g["website"])) if isinstance(w, str) and normalize_domain(w)), None)
        desc_row = g[g["abstract"].notna()].tail(1)
        years = [int(y) for y in g["award_year"].dropna()]
        dates = g["award_date"].dropna()
        alias = [a for n in names for a in ([n] + aliases(n)) if normalize_name(a) != normalize_name(display)]
        emp = [int(e) for e in g["employees"].dropna()]
        mentions.append({
            "mention_id": mid, "source": SOURCE, "family": FAMILY, "kind": "company",
            "name": display, "name_norm": normalize_name(display), "aliases": list(dict.fromkeys(alias)) or None,
            "website": web, "domain": normalize_domain(web), "city": ref["city"], "state": ref["state"],
            "zip": zip5(ref["zip"]), "country": "US", "duns": key if key.isdigit() else None, "uei": None, "cik": None,
            "founded_year": None, "description": None if desc_row.empty else str(desc_row.iloc[0]["title"])[:200],
            "sector_hint": "; ".join(sorted({str(a) for a in g["agency"].dropna()})),
            "first_date": dates.min() if len(dates) else None, "last_date": dates.max() if len(dates) else None,
            "people": None, "source_url": LANDING, "retrieved_at": last["retrieved_at"],
            "extra": json.dumps({"n_awards": int(len(g)), "first_award_year": min(years) if years else None,
                                 "last_award_year": max(years) if years else None,
                                 "max_employees_reported": max(emp) if emp else None}),
        })
        seen = set()
        for _, r in g.iterrows():
            lk = (r["city"], r["state"], r["zip5"])
            if lk not in seen:
                seen.add(lk)
                locs.append({"mention_id": mid, "city": r["city"], "state": r["state"], "zip": r["zip5"],
                             "country": "US", "obs_date": r["award_date"] if pd.notna(r["award_date"]) else None,
                             "basis": "award_address", "source": SOURCE, "source_url": LANDING,
                             "retrieved_at": r["retrieved_at"]})
        for i, r in enumerate(g.itertuples(index=False)):
            ph = _phase(r.phase)
            prog = (r.program or "SBIR").upper()
            rid = re.sub(r"\s+", "_", str(r.tracking_no or r.contract_no or i))
            d = r.award_date if pd.notna(r.award_date) else None
            events.append({
                "event_id": f"{SOURCE}:{key}:{rid}:{ph}:{i}", "mention_id": mid, "type": "grant",
                "subtype": f"{prog.lower()}-{ph}",
                "event_date": d if d is not None else (pd.Timestamp(year=int(r.award_year), month=1, day=1).date() if pd.notna(r.award_year) else None),
                "date_precision": "day" if d is not None else "year",
                "amount": float(r.amount) if pd.notna(r.amount) else None, "amount_kind": "grant",
                "label": f"{prog} {ph.replace('phase-', 'Phase ').replace('1', 'I').replace('2', 'II').replace('3', 'III')} · {r.agency}" + (f" ({r.branch})" if isinstance(r.branch, str) and r.branch else ""),
                "detail": json.dumps({"title": r.title, "agency": r.agency, "branch": r.branch, "tracking_no": r.tracking_no,
                                      "contract_no": r.contract_no, "topic_code": r.topic_code, "award_state": r.state,
                                      "abstract": r.abstract}),
                "source": SOURCE, "source_url": LANDING, "source_date": d, "retrieved_at": r.retrieved_at, "confidence": 0.98,
            })
    mdf, ldf, edf = pd.DataFrame(mentions), pd.DataFrame(locs), pd.DataFrame(events)
    con.execute("INSERT INTO clean.mention BY NAME SELECT * FROM mdf")
    con.execute("INSERT INTO clean.location_obs BY NAME SELECT * FROM ldf")
    con.execute("INSERT INTO clean.event BY NAME SELECT * FROM edf")
    return {"mentions": len(mdf), "events": len(edf)}
