"""DuckDB connection and the clean-layer schema shared by every source."""
from __future__ import annotations

import duckdb

from . import config

CLEAN_DDL = """
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS clean;
CREATE SCHEMA IF NOT EXISTS analytics;

-- One organisation as one source sees it. Entity resolution merges mentions into companies/investors.
CREATE TABLE IF NOT EXISTS clean.mention (
    mention_id   VARCHAR PRIMARY KEY,   -- '<source>:<key within source>'
    source       VARCHAR NOT NULL,      -- e.g. 'sbir', 'formd', 'portfolio:s3-ventures', 'program:yc-texas'
    family       VARCHAR NOT NULL,      -- source family (SPEC 1.8)
    kind         VARCHAR NOT NULL,      -- 'company' | 'investor'
    name         VARCHAR NOT NULL,
    name_norm    VARCHAR NOT NULL,
    aliases      VARCHAR[],
    website      VARCHAR,
    domain       VARCHAR,
    city         VARCHAR,
    state        VARCHAR,
    zip          VARCHAR,
    country      VARCHAR,
    duns         VARCHAR,
    uei          VARCHAR,
    cik          VARCHAR,
    founded_year INTEGER,
    description  VARCHAR,
    sector_hint  VARCHAR,               -- sector/industry exactly as the source words it
    first_date   DATE,                  -- earliest dated record behind this mention
    last_date    DATE,
    people       VARCHAR[],             -- names of officers/directors as filed; used for matching only
    source_url   VARCHAR,
    retrieved_at DATE,
    extra        JSON
);

-- Dated location statements (a company can move; a filing address is only an observation).
CREATE TABLE IF NOT EXISTS clean.location_obs (
    mention_id   VARCHAR NOT NULL,
    city         VARCHAR,
    state        VARCHAR,
    zip          VARCHAR,
    country      VARCHAR,
    obs_date     DATE,
    basis        VARCHAR,               -- 'filing_address' | 'award_address' | 'stated_hq' | 'listing'
    source       VARCHAR,
    source_url   VARCHAR,
    retrieved_at DATE
);

-- Money and milestone events attached to a mention.
CREATE TABLE IF NOT EXISTS clean.event (
    event_id     VARCHAR PRIMARY KEY,
    mention_id   VARCHAR NOT NULL,
    type         VARCHAR NOT NULL,      -- 'formd' | 'round' | 'grant' | 'contract' | 'patent' | 'program' | 'exit' | 'fund_raise' | 'status'
    subtype      VARCHAR,               -- e.g. 'sbir-phase-1', 'series-a', 'acquired'
    event_date   DATE,
    date_precision VARCHAR,             -- 'day' | 'month' | 'year'
    amount       DOUBLE,
    amount_kind  VARCHAR,               -- 'equity' | 'debt' | 'grant' | 'contract' | 'fund' | 'acquisition' | 'mixed' | 'undisclosed'
    label        VARCHAR,
    detail       JSON,
    source       VARCHAR,
    source_url   VARCHAR,
    source_date  DATE,
    retrieved_at DATE,
    confidence   DOUBLE
);

-- An investor <-> company relationship exactly as a source states it.
CREATE TABLE IF NOT EXISTS clean.link (
    link_id             VARCHAR PRIMARY KEY,
    investor_mention_id VARCHAR NOT NULL,
    company_mention_id  VARCHAR NOT NULL,
    relation            VARCHAR NOT NULL,   -- 'portfolio' | 'round_participant' | 'round_lead' | 'cohort'
    event_id            VARCHAR,            -- the round event when relation is round_*
    link_date           DATE,
    status              VARCHAR,
    source              VARCHAR,
    source_url          VARCHAR,
    retrieved_at        DATE,
    confidence          DOUBLE
);
"""


def connect(path=None, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    p = path or config.DB_PATH
    if str(p) != ":memory:":
        config.DATA.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(p), read_only=read_only)
    if not read_only:
        con.execute(CLEAN_DDL)
    return con


def reset_source(con, source_prefix: str) -> None:
    """Remove every clean-layer row a source wrote, so a stage can be re-run idempotently."""
    like = source_prefix + "%"
    con.execute("DELETE FROM clean.link WHERE source LIKE ?", [like])
    con.execute("DELETE FROM clean.event WHERE source LIKE ?", [like])
    con.execute("DELETE FROM clean.location_obs WHERE source LIKE ?", [like])
    con.execute("DELETE FROM clean.mention WHERE source LIKE ?", [like])
