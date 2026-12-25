"""Committed data must hold no contact details; curated files must pass the validator."""
import re
import subprocess
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
EMAIL = r"[A-Za-z0-9_.+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}"


def test_extracts_have_no_emails_or_street_columns():
    con = duckdb.connect()
    for p in (ROOT / "data" / "extracts").glob("*.parquet"):
        cols = con.execute(f"describe select * from '{p}'").fetchall()
        assert not [c for c in cols if re.search(r"street|address1|phone|email", c[0], re.I)], p
        for name, type_, *_ in cols:
            if type_ == "VARCHAR":
                n = con.execute(f"select count(*) from '{p}' where regexp_matches(\"{name}\", '{EMAIL}')").fetchone()[0]
                assert n == 0, (p.name, name, n)


def test_curated_files_validate():
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "validate_curated.py")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-3000:]
