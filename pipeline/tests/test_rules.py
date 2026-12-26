"""One test per definition in SPEC.md that the pipeline enforces."""
from datetime import date

from wildcatter import classify, names, rounds, startup


def verdict(**kw):
    base = dict(name="Acme Robotics", families=["sec"], tx_families=["sec"], tx_historical=True, has_any_location=True,
                implied_tx=False, founded_year=2019, first_seen_year=2020, first_signal_year=2020,
                signal_types=["formd_equity"], formd_groups=["Other Technology"])
    base.update(kw)
    return startup.evaluate(**base)


def test_formd_only_tech_company_is_likely_not_verified():
    v = verdict()
    assert v["tracked"] and v["label"] == "LIKELY"


def test_two_source_families_verify():
    v = verdict(families=["sec", "investor_page"], tx_families=["investor_page", "sec"], signal_types=["formd_equity", "portfolio"])
    assert v["label"] == "VERIFIED"


def test_age_rule():
    assert not verdict(founded_year=1998)["tracked"]
    assert not verdict(founded_year=2001, first_signal_year=2020)["tracked"]


def test_funds_and_property_vehicles_excluded():
    assert not verdict(name="Acme Fund II")["tracked"]
    assert not verdict(formd_groups=["Commercial"])["tracked"]
    assert not verdict(entity_types=["Limited Partnership"])["tracked"]


def test_general_industry_formd_needs_recent_incorporation():
    assert not verdict(formd_groups=["Other"])["tracked"]
    assert verdict(formd_groups=["Other"], formd_recent=True)["tracked"]


def test_established_business_excluded():
    assert not verdict(large_revenue=True)["tracked"]


def test_no_signal_no_track():
    assert not verdict(signal_types=[])["tracked"]


def test_inferred_texas_presence_is_unconfirmed():
    v = verdict(families=["program_page"], tx_families=[], tx_historical=False, has_any_location=False,
                implied_tx=True, signal_types=["program"], formd_groups=[])
    assert v["label"] == "UNCONFIRMED"


def ev(i, type_, when, amount, stage=None, kind="equity"):
    return {"event_id": str(i), "type": type_, "event_date": when, "amount": amount, "amount_kind": kind, "subtype": stage,
            "source": type_, "source_url": "https://example.org", "retrieved_at": "2026-01-01", "confidence": 0.9}


def test_formd_and_announcement_are_one_round():
    out = rounds.reconcile("c", [ev(1, "round", date(2024, 3, 1), 10_000_000, "series-a"), ev(2, "formd", date(2024, 2, 10), 9_500_000)])
    assert len(out) == 1
    assert out[0]["amount"] == 10_000_000 and out[0]["has_formd"] and out[0]["has_announcement"]


def test_two_reports_of_one_round_merge():
    out = rounds.reconcile("c", [ev(1, "round", date(2024, 3, 1), 10_000_000), ev(2, "round", date(2024, 3, 5), 10_000_000)])
    assert len(out) == 1 and out[0]["n_sources"] == 2


def test_distant_events_stay_separate_and_debt_never_merges():
    out = rounds.reconcile("c", [ev(1, "round", date(2022, 1, 1), 5_000_000), ev(2, "formd", date(2024, 1, 1), 5_000_000),
                                 ev(3, "formd", date(2024, 1, 2), 2_000_000, kind="debt")])
    assert len(out) == 3
    assert sorted(r["amount_kind"] for r in out) == ["debt", "equity", "equity"]


def test_name_and_domain_normalisation():
    assert names.normalize_name("The Acme Company, Inc.") == "acme"
    assert names.normalize_domain("https://www.acme.io/about") == "acme.io"
    assert names.normalize_domain("https://linkedin.com/company/acme") is None


def test_classifier_basics():
    assert classify.classify("Silicon carbide power semiconductors")[0] == "semiconductors"
    assert classify.classify("Zero trust identity platform")[0] == "cybersecurity"
    assert classify.classify("") == ["other"]


def mention(name, source="portfolio:x", state=None, remote=False, domain=None):
    import pandas as pd

    from wildcatter import resolve
    rec = resolve.prepare(pd.DataFrame([{"mention_id": name + source, "source": source, "family": "investor_page", "name": name,
                                         "name_norm": names.normalize_name(name), "aliases": None, "state": state, "city": None,
                                         "zip": None, "domain": domain}]))[0]
    rec["remote"] = remote
    return rec


def test_bare_remote_listing_needs_a_distinctive_exact_name():
    from wildcatter import resolve
    tx = mention("NANOTEX CORP", "sbir", "TX")
    assert resolve.score_pair(mention("Nano-Tex", remote=True), tx)[0] < resolve.ACCEPT
    tx = mention("Elligo Health Research, Inc.", "formd", "TX")
    assert resolve.score_pair(mention("Elligo Health Research", remote=True), tx)[0] >= resolve.ACCEPT


def test_placeholder_duns_is_not_an_identifier():
    from wildcatter.sources import sbir
    assert sbir.valid_duns("000000000") is None and sbir.valid_duns("999999999") is None
    assert sbir.valid_duns("33171534") == "033171534"


def test_shared_domain_identifies_nobody():
    from wildcatter import resolve
    recs = [mention(n, domain="bigco.com") for n in ("Alpha One", "Bravo Two", "Charlie Three", "Delta Four")]
    resolve.drop_shared_domains(recs, set())
    assert all(r["domain"] is None for r in recs)


def test_numbered_vehicles_are_not_startups_or_one_company():
    from wildcatter import resolve
    assert not verdict(name="North Texas Renal Management VIII")["tracked"]
    assert verdict(name="Studio 54 Labs")["tracked"]
    a, b = mention("Renal Management VI", "formd", "TX"), mention("Renal Management IX", "formd", "TX")
    assert resolve.score_pair(a, b)[0] == 0.0


def test_private_equity_holding_is_not_a_startup():
    assert not verdict(signal_types=["formd_equity", "pe_holding"])["tracked"]
    assert not verdict(families=["investor_page"], tx_families=["investor_page"], signal_types=["pe_holding"])["tracked"]
    assert verdict(signal_types=["formd_equity", "pe_holding", "sbir"])["tracked"]


def test_undated_and_repeat_reports_do_not_double_count():
    out = rounds.reconcile("c", [ev(1, "round", date(2024, 3, 1), 10_000_000, "seed"), ev(2, "round", None, 10_000_000)])
    assert len(out) == 1
    out = rounds.reconcile("c", [ev(1, "round", date(2026, 2, 27), 100_000_000, "series-d"), ev(2, "round", date(2026, 4, 20), 100_000_000, "series-d")])
    assert len(out) == 1


def test_investor_names_merge_with_their_profiles():
    from wildcatter import resolve
    def inv(name, core):
        r = mention(name)
        r["core"], r["sqcore"] = core, core.replace(" ", "")
        r["dist"] = resolve._distinctive(core)   # as resolve.run does for investors
        return r
    assert resolve.score_investor(inv("S3 Ventures", "s3"), inv("S3 Ventures", "s3"))[0] >= resolve.ACCEPT
    assert resolve.score_investor(inv("Live Oak Venture Partners", "live oak"), inv("LiveOak Ventures", "liveoak"))[0] >= resolve.ACCEPT
    assert resolve.score_investor(inv("Apex Ventures", "apex"), inv("Apex Capital", "apex"))[0] < resolve.ACCEPT
    assert resolve.score_investor(inv("Insight Equity", "insight"), inv("Insight Partners", "insight"))[0] < resolve.ACCEPT
    assert resolve.score_investor(inv("Founders Equity Partners", "founders"), inv("Founders Fund", "founders"))[0] < resolve.ACCEPT


def test_adviser_names_reduce_to_the_firm():
    from wildcatter.sources import adv
    assert adv.firm_key("Lux Capital Management, LLC") == adv.firm_key("Lux Capital") == "luxcapital"
    assert adv.firm_key("Insight Equity") != adv.firm_key("Insight Partners")


def test_lettered_vehicles_are_different():
    from wildcatter import resolve
    a, b = mention("DW BBX Eagle Ford #2B", "formd", "TX"), mention("DW BBX Eagle Ford #2C", "formd", "TX")
    assert resolve.score_pair(a, b)[0] == 0.0
