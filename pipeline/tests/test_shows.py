"""What a visitor sees beside a round and under a name."""
from wildcatter.build import tidy_description
from wildcatter.export import _shows


def test_the_link_beside_an_amount_goes_to_a_page_that_states_it():
    news = {"type": "round", "source_url": "https://n.example/a", "amount": 5_800_000}
    filed = {"type": "formd", "source_url": "https://f.example/b", "amount": 10_702_000}
    assert _shows([news, filed], 10_702_000) == filed["source_url"]
    assert _shows([filed, news], 5_800_000) == news["source_url"]
    assert _shows([filed, news], 7) == news["source_url"]
    assert _shows([], 7) is None


def test_what_a_company_did_at_an_event_is_not_what_it_does():
    for t in ("Pitching & Office Hours", "Office Hours Company", "Presenting Company", "Participating in Office Hours; named one of the most promising",
              "Student-led team from Rice University at the Rice Business Plan Competition.", "Named one of the Ten Most Promising Life Science Companies",
              "Listed with the year 2013 on Tech Wildcatters' portfolio page."):
        assert tidy_description(t) is None, t
    for t in ("Presenting software for conference rooms", "Student loan software", "Named-entity search for law firms", "Office hours scheduling for professors"):
        assert tidy_description(t) == t
