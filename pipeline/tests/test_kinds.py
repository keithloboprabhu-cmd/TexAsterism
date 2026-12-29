"""Rounds that are on record and not venture equity: sales by listed companies, no new money, raised outside Texas."""
import csv
from datetime import date

import pytest

from wildcatter import config
from wildcatter.kinds import LABELS, listing_of, load_labels, load_listings, relabel

LISTED = {"listed_on": date(2020, 6, 10), "delisted_on": None, "exchange": "Nasdaq", "date_basis": "exact", "source_url": "https://example.org/ipo"}


def rnd(day, kind="equity", *more, amount=1e7):
    days = [day, *more]
    return {"round_id": f"c:{day}", "date": day, "amount": amount, "amount_kind": kind, "event_ids": [f"formd:{day}"],
            "sources": [{"date": d} for d in days]}


def kinds(rounds, **kw):
    return [r["amount_kind"] for r in relabel(rounds, **kw)]


def test_money_raised_from_the_listing_day_on_is_a_listed_sale():
    rs = [rnd(date(2020, 6, 9)), rnd(date(2020, 6, 10)), rnd(date(2023, 1, 1), "undisclosed"), rnd(date(2023, 1, 1), "mixed")]
    assert kinds(rs, listing=LISTED) == ["equity", "listed_sale", "listed_sale", "listed_sale"]
    assert "Nasdaq from 2020-06-10" in rs[1]["kind_reason"] and rs[1]["kind_url"] == "https://example.org/ipo"
    assert rs[1]["amount"] == 1e7 and rs[0]["kind_reason"] is None          # the record keeps its amount


def test_debt_stays_debt_and_a_company_with_no_listing_is_untouched():
    assert kinds([rnd(date(2023, 1, 1), "debt")], listing=LISTED) == ["debt"]
    assert kinds([rnd(date(2023, 1, 1))]) == ["equity"]


def test_a_round_opened_before_the_listing_stays_venture_money():
    assert kinds([rnd(date(2020, 7, 1), "equity", date(2020, 5, 1))], listing=LISTED) == ["equity"]
    assert kinds([{**rnd(None), "sources": [{"date": None}]}], listing=LISTED) == ["equity"]      # no date, no claim


def test_the_rule_ends_when_the_company_is_taken_private():
    gone = {**LISTED, "delisted_on": date(2021, 4, 22)}
    assert kinds([rnd(date(2021, 4, 21)), rnd(date(2021, 12, 1))], listing=gone) == ["listed_sale", "equity"]


def test_a_listing_may_come_from_an_exit():
    ex = lambda kind, day: {"subtype": kind, "event_date": day, "source_url": "u"}  # noqa: E731
    assert listing_of(None, [ex("acquired", date(2019, 1, 1)), ex("ipo", date(2021, 1, 1)), ex("spac", None)])["listed_on"] == date(2021, 1, 1)
    assert listing_of(None, [ex("acquired", date(2019, 1, 1)), ex("ipo", None)]) is None
    assert listing_of(LISTED, [ex("ipo", date(2010, 1, 1))]) is LISTED                              # the sourced list comes first


def test_a_label_read_by_a_person_wins_and_a_stale_one_is_reported():
    label = {"ref": "formd:2023-01-01", "label": "no_new_money", "reason": "shares were exchanged", "source_url": "https://example.org/p"}
    stale = {**label, "ref": "formd:gone"}
    r, unused = rnd(date(2023, 1, 1)), []
    assert kinds([r], listing=LISTED, labels=[label, stale], unused=unused) == ["no_new_money"]
    assert r["kind_reason"] == "shares were exchanged" and unused == [stale]


def test_an_unknown_label_stops_the_build(tmp_path):
    f = tmp_path / "round_labels.csv"
    f.write_text("company,ref,label,reason,source_url,decided_on\nAcme,formd:1,odd,because,https://example.org,2026-12-29\n")
    with pytest.raises(ValueError, match="odd"):
        load_labels(f)


def test_the_curated_files_load_and_no_label_adds_money():
    assert "equity" not in LABELS and load_labels() is not None
    ls = load_listings()
    assert len(ls) >= 60 and all(x["listed_on"] and x["source_url"].startswith("http") for x in ls.values())
    with (config.CURATED / "listings.csv").open(newline="", encoding="utf-8") as fh:
        assert len(ls) == sum(1 for _ in csv.DictReader(fh))                    # no two rows name one company
