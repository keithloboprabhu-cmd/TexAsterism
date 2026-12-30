"""What we may read, and what a row may hold when its page is closed to us."""
import csv
import importlib.util
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[2] / "tools"


def tool(name):
    spec = importlib.util.spec_from_file_location(name, TOOLS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rule_for = tool("robots_audit").rule_for


# ---- robots.txt, read the way RFC 9309 says -------------------------------------------------------
@pytest.mark.parametrize("rules, path, allowed, rule", [
    ("", "/a", True, ""),                                                                                # no rules: allowed
    ("User-agent: *\nDisallow:", "/a", True, ""),                                                        # an empty Disallow forbids nothing
    ("User-agent: *\nDisallow: /", "/a", False, "/"),
    ("User-agent: *\nDisallow: /private", "/public", True, ""),
    ("User-agent: *\nDisallow: /news\nAllow: /news/2024", "/news/2024/x", True, "/news/2024"),            # the longest match wins
    ("User-agent: *\nAllow: /news/2024\nDisallow: /news", "/news/2023/x", False, "/news"),
    ("User-agent: *\nAllow: /\nDisallow: /news/2024", "/news/2024/x", False, "/news/2024"),               # in either order
    ("User-agent: *\nDisallow: /page\nAllow: /page", "/page", True, "/page"),                             # on a tie Allow wins
    ("User-agent: *\nAllow: /page\nDisallow: /page", "/page", True, "/page"),
    ("User-agent: *\nDisallow: /*/amp", "/2024/story/amp", False, "/*/amp"),                              # * stands for anything
    ("User-agent: *\nDisallow: /*?aid=", "/get.php?aid=7", False, "/*?aid="),                             # the query string counts
    ("User-agent: *\nDisallow: /*.pdf$", "/a/deck.pdf", False, "/*.pdf$"),                                # $ is the end of the address
    ("User-agent: *\nDisallow: /*.pdf$", "/a/deck.pdf.html", True, ""),
    ("User-agent: *\nDisallow: /a.b", "/aXb", True, ""),                                                 # a dot is only a dot
    ("User-agent: *\nDisallow: / # keep out", "/a", False, "/"),                                         # comments are dropped
    ("User-agent: *\nDisallow: /\n\nUser-agent: Wildcatter\nDisallow: /admin", "/news", True, ""),       # our own group replaces the general one
    ("User-agent: *\nDisallow:\n\nUser-agent: Wildcatter\nDisallow: /", "/news", False, "/"),
    ("User-agent: OtherBot\nDisallow: /", "/news", True, ""),                                            # a rule for someone else
    ("User-agent: OtherBot\nUser-agent: *\nDisallow: /x", "/x", False, "/x"),                            # two agents share one group
])
def test_robots_rule(rules, path, allowed, rule):
    assert rule_for(rules, path) == (allowed, rule)


# ---- a round whose only page is closed ------------------------------------------------------------
COLS = ("company_name,company_url,hq_city,hq_state,announced_date,amount_usd,amount_kind,stage,investors,lead_investors,"
        "source_url,source_name,source_date,retrieved_at,extraction,notes").split(",")


def round_errors(tmp_path, **kw):
    v = tool("validate_curated")
    p = tmp_path / "rounds.csv"
    row = {**dict.fromkeys(COLS, ""), "company_name": "Acme", "amount_kind": "withdrawn", "retrieved_at": "2026-12-29", "extraction": "ai_extracted",
           "notes": "Its only page is closed to our reader and no other page states the round", **kw}
    with open(p, "w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, COLS); w.writeheader(); w.writerow(row)
    v.ROOT = tmp_path
    v.errors.clear()
    v.check(p, "rounds")
    return list(v.errors)


def test_withdrawn_round_without_a_link_holds_no_facts(tmp_path):
    assert not round_errors(tmp_path)
    for fact in (dict(amount_usd="5000000"), dict(announced_date="2024-01-02"), dict(investors="Some Fund"), dict(hq_city="Austin")):
        assert any("may hold no facts" in e for e in round_errors(tmp_path, **fact)), fact


def test_any_other_round_needs_a_link(tmp_path):
    assert any("missing source_url" in e for e in round_errors(tmp_path, amount_kind="undisclosed"))


def test_a_copy_that_shrank_is_refused(tmp_path):
    import pytest
    from wildcatter.sources import CutShort, held, whole
    whole(14300, 14254, 0.98)
    whole(14200, 14254, 0.98)
    whole(5, held(tmp_path / "none.parquet"), 0.98)
    with pytest.raises(CutShort):
        whole(12433, 14254, 0.98)
