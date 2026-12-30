"""Where an investor is based: which statement wins, and what is left unknown. Every firm here is invented."""
import pandas as pd

from wildcatter.build import investor_place
from wildcatter.names import normalize_name
from wildcatter.sources import adv, curated


def m(name, source="news:x", city=None, state=None, country=None):
    return {"name": name, "source": source, "city": city, "state": state, "country": country, "source_url": "https://profile.test"}


def hq(name, city, state, country="US", url="https://firm.test/contact"):
    return {normalize_name(name): {"name": name, "hq_city": city, "hq_state": state, "hq_country": country, "source_url": url}}


ADV = {"made up": {"city": "RENO", "state": "NV", "country": "United States"}}


def test_a_profile_with_a_place_beats_one_without_and_the_hq_file():
    ms = [m("Made Up", "investor_list"), m("Made Up Ventures", "investor_list", "Waco", "TX", "US")]
    assert investor_place(ms, hq("Made Up", "Boise", "ID"), ADV)[:4] == ("Waco", "TX", "US", "own_site")


def test_the_hq_file_beats_the_adviser_register_and_says_which_kind_of_source_it_used():
    assert investor_place([m("Made Up")], hq("Made Up", "Boise", "ID"), ADV) == ("Boise", "ID", "US", "own_site", "https://firm.test/contact")
    assert investor_place([m("Made Up")], hq("Made Up", "Boise", "ID", url="https://www.sec.gov/x"), ADV)[3] == "form_adv"
    assert investor_place([m("Made Up")], hq("Made Up", "Boise", "ID", url="https://www.sec.gov/Archives/edgar/data/1/2/"), ADV)[3] == "form_d"
    assert investor_place([m("Made Up")], hq("Made Up", "Oslo", "", "Norway"), ADV)[:3] == ("Oslo", None, "Norway")


def test_the_adviser_register_answers_last_and_no_source_means_unknown():
    assert investor_place([m("Made Up Management")], {}, ADV)[:4] == ("Reno", "NV", "US", "form_adv")
    assert investor_place([m("Another Name")], {}, ADV) == (None, None, None, None, None)


def test_an_adviser_whose_office_is_withheld_has_no_place(tmp_path, monkeypatch):
    row = {"country": "United States", "kind": "era", "website": None}
    pd.DataFrame([{**row, "business_name": "HIDDEN OAK", "legal_name": "HIDDEN OAK", "city": None, "state": None},
                  {**row, "business_name": "OPEN OAK", "legal_name": "OPEN OAK", "city": "RENO", "state": "NV"}]).to_parquet(tmp_path / "a.parquet")
    monkeypatch.setattr(adv, "EXTRACT", tmp_path / "a.parquet")
    assert list(adv.lookup()) == ["open oak"]


def test_the_hq_file_is_keyed_by_name(tmp_path):
    f = tmp_path / "hq.csv"
    f.write_text("slug,name,hq_city\nmade-up,Made Up LLC,Boise\n")
    assert curated.investor_places(f)["made up"]["hq_city"] == "Boise"
    assert curated.investor_places(tmp_path / "none.csv") == {}
