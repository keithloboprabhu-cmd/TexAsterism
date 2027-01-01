"""Paths, identity and politeness settings shared by every pipeline stage."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW = DATA / "raw"            # large downloads, never committed
CACHE = DATA / "cache"        # HTTP cache, never committed
EXTRACTS = DATA / "extracts"  # Texas-only slices of bulk sources, committed (parquet)
CURATED = DATA / "curated"    # small hand/agent-collected fact files, committed
LABELS = DATA / "labels"      # labelled pairs and held-out lists, committed
SITE = ROOT / "site"
SITE_DATA = SITE / "data"
DB_PATH = Path(os.environ.get("WILDCATTER_DB", DATA / "wildcatter.duckdb"))

START_YEAR = 2015  # headline coverage window starts here; older facts are kept as history

PROJECT_NAME = "TexAsterism"
GENERIC_UA = "TexAsterism-Dashboard/0.1 (public-data research project)"

# Hosts we never fetch, whatever a caller asks for (terms, paywalls, logins, bot checks).
DENY_HOSTS = (
    "crunchbase.com", "pitchbook.com", "linkedin.com", "tracxn.com", "cbinsights.com",
    "dealroom.co", "zoominfo.com", "bizjournals.com", "wellfound.com", "angel.co",
)


class MissingContact(RuntimeError):
    pass


def sec_user_agent() -> str:
    """SEC fair-access policy requires a declared contact in the User-Agent.

    The address comes from the SEC_CONTACT_EMAIL environment variable and is never
    written to the repo. Without it every SEC fetch refuses to run.
    """
    email = os.environ.get("SEC_CONTACT_EMAIL", "").strip()
    if not email or "@" not in email:
        raise MissingContact(
            "SEC_CONTACT_EMAIL is not set. SEC.gov requires a real contact email in the "
            "User-Agent (https://www.sec.gov/os/accessing-edgar-data). Export it and re-run."
        )
    return f"{PROJECT_NAME} Texas Startup Dashboard {email}"
