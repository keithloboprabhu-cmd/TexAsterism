"""Checks on the committed build: totals agree with their records and nothing private leaks."""
import json
import re

import pytest

from wildcatter import config
from wildcatter.export import INVESTOR_SHARDS, _shard

CORE = config.SITE_DATA / "core.json"
pytestmark = pytest.mark.skipif(not CORE.exists(), reason="site data not built")


@pytest.fixture(scope="module")
def core():
    d = json.loads(CORE.read_text())
    return {k: [dict(zip(v["cols"], r)) for r in v["rows"]] if isinstance(v, dict) and "cols" in v else v for k, v in d.items()}


def test_company_totals_equal_their_rounds_and_awards(core):
    eq, gr, un = {}, {}, {}
    for r in core["rounds"]:
        if not r["date"]:                                    # listed on the page, in no total
            continue
        if r["kind"] == "equity":
            eq[r["c"]] = eq.get(r["c"], 0) + (r["amount"] or 0)
        if r["kind"] == "undisclosed" and r["announced"]:    # announced money no source calls equity or debt: kept, counted apart
            un[r["c"]] = un.get(r["c"], 0) + (r["amount"] or 0)
    for g in core["grants"]:
        gr[g["c"]] = gr.get(g["c"], 0) + (g["amount"] or 0)
    for i, c in enumerate(core["companies"]):
        assert abs(c["equity"] - eq.get(i, 0)) < 2, c["name"]
        assert abs(c["unstated"] - un.get(i, 0)) < 2, c["name"]
        assert abs(c["grants"] - gr.get(i, 0)) < 2, c["name"]


def test_every_record_has_a_source(core):
    assert all(r["url"] for r in core["rounds"]) and all(x["url"] for x in core["exits"])
    n = 0
    for f in (config.SITE_DATA / "company").glob("*.json"):
        for cid, d in json.loads(f.read_text()).items():
            assert _shard(cid) == f.stem and d["evidence"] and all(e["url"] for e in d["evidence"]), cid
            n += 1
    assert n == len(core["companies"])
    for v in core["investors"]:
        assert (config.SITE_DATA / "investor" / f"{_shard(v['id'], INVESTOR_SHARDS)}.json").exists()


def test_everyone_on_the_map_is_in_texas(core):
    assert all(25.7 < c["lat"] < 36.6 and -106.8 < c["lon"] < -93.4 for c in core["companies"])


def test_no_contact_details_or_street_addresses():
    mail, phone = re.compile(r"[\w.+-]+@[\w-]+\.(?:com|org|net|edu|gov|io)\b"), re.compile(r"\(\d{3}\) ?\d{3}-\d{4}")
    for f in [CORE, *(config.SITE_DATA / "company").glob("*.json"), *(config.SITE_DATA / "investor").glob("*.json")]:
        t = f.read_text()
        assert not mail.search(t), (f.name, mail.search(t).group(0)[-12:])
        assert not phone.search(t), f.name


def test_site_never_says_all_startups():
    for f in (config.SITE / "js").rglob("*.js"):
        assert not re.search(r"\ball (?:Texas )?startups\b", f.read_text(), re.I), f.name


def test_a_company_excluded_by_a_written_rule_has_a_page_and_is_not_on_the_site(core):
    """DECISIONS 137: property and single-project developers (A), groups a private equity owner builds by purchase (B), financial issuers (C)."""
    import csv

    from wildcatter.names import normalize_name
    with (config.CURATED / "exclusions.csv").open(newline="", encoding="utf-8") as fh:
        ruled = [r for r in csv.DictReader(fh) if "in DECISIONS 137" in r["reason"]]
    names = {normalize_name(c["name"]) for c in core["companies"]}
    assert len(ruled) >= 9
    for r in ruled:
        assert "(rule A " in r["reason"] or "(rule B " in r["reason"] or "(rule C " in r["reason"], r["name"]
        assert r["source"].startswith("https://") and normalize_name(r["name"]) not in names, r["name"]
