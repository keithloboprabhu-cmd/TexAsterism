"""Headquarters read from companies' own websites. Every page and company here is made up."""
import contextlib
import json
import re

import pandas as pd
import pytest

from wildcatter import build, db, hq_crawl, hq_web, resolve
from wildcatter.fetch import Blocked, Fetcher, Unreachable
from wildcatter.resolve import ACCEPT, prepare, score_pair


# ---- fetching -------------------------------------------------------------------------------------
class FakeReply:
    def __init__(self, status=200, body=b"<html>ok</html>", location=None):
        self.status_code, self.content, self.headers = status, body, {"location": location} if location else {}
        self.text = body.decode()

    def iter_content(self, _):
        yield self.content


class FakeWeb:
    """Stands in for requests.Session: a dict of url -> reply, and a list of what was asked for."""
    headers: dict = {}

    def __init__(self, pages):
        self.pages, self.asked = pages, []

    def get(self, url, **_):
        self.asked.append(url)
        r = self.pages.get(url, FakeReply(404, b""))
        if isinstance(r, Exception):
            raise r
        return contextlib.nullcontext(r) if _.get("stream") else r

    def close(self):
        pass


def fetcher(tmp_path, pages):
    f = Fetcher(min_interval=0, cache_dir=tmp_path)
    f.session = FakeWeb(pages)
    return f


def test_redirect_off_the_domain_is_noted_but_not_followed(tmp_path):
    f = fetcher(tmp_path, {"https://acme.test/": FakeReply(301, b"", "https://bigparent.test/acme")})
    r = f.get("https://acme.test/", stay_on="acme.test")
    assert r.status == 301 and r.final_url == "https://bigparent.test/acme"
    assert not any("bigparent" in u for u in f.session.asked)


def test_redirect_within_the_domain_is_followed_and_robots_checked(tmp_path):
    pages = {"https://acme.test/": FakeReply(301, b"", "https://www.acme.test/"), "https://www.acme.test/": FakeReply()}
    r = fetcher(tmp_path, pages).get("https://acme.test/", stay_on="acme.test")
    assert r.status == 200 and r.final_url == "https://www.acme.test/"
    pages["https://www.acme.test/robots.txt"] = FakeReply(200, b"User-agent: *\nDisallow: /")
    with pytest.raises(Blocked):
        fetcher(tmp_path / "b", pages).get("https://acme.test/", stay_on="acme.test")


def test_a_dead_host_is_not_reported_as_a_refusal(tmp_path):
    import requests
    with pytest.raises(Unreachable):
        fetcher(tmp_path, {"https://gone.test/robots.txt": requests.ConnectionError()}).get("https://gone.test/", stay_on="gone.test")
    with pytest.raises(Blocked) as e:
        fetcher(tmp_path, {"https://shut.test/robots.txt": FakeReply(403, b"")}).get("https://shut.test/", stay_on="shut.test")
    assert not isinstance(e.value, Unreachable)


def test_pages_to_read_picks_contact_about_and_imprint_on_the_same_host():
    html = """<a href="/blog/contact-lenses">Contact lenses</a><a href="/company/team/contact">x</a><a href="/contact">Contact</a>
              <a href="https://other.test/about">About</a><a href="/about-us">About</a><a href="/impressum">Impressum</a><a href="/terms">Terms</a>"""
    assert hq_crawl.pages_to_read(html, "https://www.acme.test/") == [
        "https://www.acme.test/contact", "https://www.acme.test/about-us", "https://www.acme.test/impressum"]
    assert hq_crawl.pages_to_read("<p>app</p>", "https://acme.test/") == ["https://acme.test/contact", "https://acme.test/about"]


def test_an_interrupted_line_is_read_again(tmp_path, monkeypatch):
    monkeypatch.setattr(hq_crawl, "LOG", tmp_path / "sites.jsonl")
    hq_crawl.LOG.write_text('{"domain": "a.test", "status": "read"}\n{"domain": "b.test", "sta')
    assert set(hq_crawl.finished()) == {"a.test"}


# ---- reading a page -------------------------------------------------------------------------------
FOOT = "<footer>© 2026 Acme Robotics</footer>"


def read(*bodies, name="Acme Robotics", domain="acmerobotics.test", title="Acme Robotics | Home", kinds=("home", "contact", "about")):
    pages = [hq_web.read_page(f"<html><head><title>{title}</title></head><body>{b}</body></html>", f"https://{domain}/{k}", k, "2026-12-29")
             for b, k in zip(bodies, kinds)]
    return hq_web.decide(domain, [name], pages)


def place(result):
    outcome, row = result
    assert outcome == "placed", outcome
    return row["city"], row["state"], row["country"], row["basis"]


@pytest.mark.parametrize("text, want", [
    ("Acme Robotics is headquartered in Austin, Texas.", ("Austin", "TX", "US")),
    ("Acme Robotics, Inc. is headquartered in Austin, TX, with offices in Boston, MA.", ("Austin", "TX", "US")),
    ("We're based in Denver and build robots.", ("Denver", "CO", "US")),
    ("Acme Robotics is a Houston-based maker of arms.", ("Houston", "TX", "US")),
    ("As a Plano, Texas-based company, we build arms.", ("Plano", "TX", "US")),
    ("Headquartered in Round Rock, Texas, Acme Robotics builds arms.", ("Round Rock", "TX", "US")),
    ("Our headquarters is located in St. Louis, Missouri.", ("St. Louis", "MO", "US")),
    ("Our headquarters are at 200 Elm Street, Suite 4, Waco, TX 76701.", ("Waco", "TX", "US")),
    ("Acme Robotics is based in Tallinn, Estonia.", ("Tallinn", None, "Estonia")),
    ("Acme Robotics is based in Toronto, Ontario.", ("Toronto", None, "Canada")),
    ("We are based in the San Francisco Bay Area.", (None, "CA", "US")),
    ("Based in South San Francisco, Acme Robotics builds arms.", ("South San Francisco", "CA", "US")),
    ("We are headquartered in Texas.", (None, "TX", "US")),
])
def test_a_sentence_that_says_so(text, want):
    got = place(read(f"<p>{text}</p>{FOOT}"))
    assert got == (*want, "sentence")


@pytest.mark.parametrize("text", [
    "Our Texas office is in Austin, TX.",
    "We have a team based in Austin, Texas.",
    "Our engineering team is based in Austin, Texas.",
    "We serve customers based in Houston, Texas.",
    "Acme Robotics works with companies headquartered in Dallas, Texas.",
    "Acme Robotics is backed by Lone Fund, based in Austin, Texas.",
    "Acme Robotics is a portfolio company of Austin-based Lone Fund.",
    "Acme Robotics is a subsidiary of Big Parent, headquartered in Dallas, Texas.",
    "Acme Robotics founder Jo Doe is based in Austin, Texas.",
    "Acme Robotics' supplier is headquartered in Houston, Texas.",
    "Acme Robotics was formerly based in Austin, Texas.",
    "Our US headquarters is in Austin, Texas.",
    "Our North American headquarters is located in Austin, Texas.",
    "Is Acme Robotics based in Austin, Texas?",
    "These terms are governed by the laws of the State of Texas, and courts in Travis County.",
    "Acme Robotics is based in Austin, Texas and Boston, Massachusetts.",
    "Acme Robotics is based in Nowhereville, Texas.",
    "Acme Robotics is an equity-based platform. Texas customers welcome.",
])
def test_sentences_about_something_else_place_nothing(text):
    assert read(f"<p>{text}</p>{FOOT}")[1] is None


def test_testimonials_and_team_bios_are_not_the_company_speaking():
    assert read(f'<div class="testimonial"><p>We are based in Dallas, Texas and love it.</p></div><p>{"Robots. " * 40}</p>{FOOT}')[1] is None
    assert read(f'<section class="team-member"><p>Based in Austin, Texas</p></section><p>{"Robots. " * 40}</p>{FOOT}')[1] is None


def ld(**address):
    return '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "Organization", "name": "Acme Robotics", "address": {
        "@type": "PostalAddress", **address}}) + "</script>"


def test_structured_data_of_the_organisation():
    got = read(ld(streetAddress="9 Oak Ave", addressLocality="Lubbock", addressRegion="Texas", postalCode="79401", addressCountry="US") + FOOT)
    assert place(got) == ("Lubbock", "TX", "US", "structured_data")
    assert "Oak" not in got[1]["quote"]                                                       # the street is never stored
    assert place(read(ld(addressLocality="Lyon", addressCountry="France") + FOOT)) == ("Lyon", None, "France", "structured_data")


def test_structured_data_about_others_is_ignored():
    job = {"@type": "JobPosting", "jobLocation": {"@type": "Place", "address": {"addressLocality": "Austin", "addressRegion": "TX"}},
           "hiringOrganization": {"@type": "Organization", "name": "Acme Robotics", "address": {"addressLocality": "Austin", "addressRegion": "TX"}}}
    assert read(f'<script type="application/ld+json">{json.dumps(job)}</script>{FOOT}')[1] is None
    other = ld(addressLocality="Austin", addressRegion="TX").replace("Acme Robotics", "Web Agency Partners")
    assert read(other + FOOT)[1] is None


def test_the_only_address_in_the_contact_block():
    got = read("<p>Robots.</p>" + FOOT, "<p>Visit us</p><p>12 Oak Ave<br>Suite 5<br>Austin, TX 78701</p>" + FOOT)
    assert place(got) == ("Austin", "TX", "US", "contact_block")
    assert got[1]["quote"] == "Austin, TX 78701" and got[1]["page_url"].endswith("/contact")


@pytest.mark.parametrize("block", [
    "<p>1 Oak Ave, Austin, TX 78701</p><p>5 Pine St, Boston, MA 02110</p>",                  # two states
    "<p>1 Oak Ave, Austin, TX 78701</p><p>5 Pine St, Houston, TX 77002</p>",                 # two cities
    "<p>1 Oak Ave, Austin, TX 78701</p><p>London</p>",                                       # an office list
    "<p>1 Oak Ave, Austin, TX 78701</p><p>Kaiserstrasse 1, 10115 Berlin, Germany</p>",
    "<h3>Austin office</h3><p>1 Oak Ave, Austin, TX 78701</p>",                              # an office is not a headquarters
    "<h3>US Headquarters</h3><p>1 Oak Ave, Austin, TX 78701</p>",
    "<p>We are a fully remote company.</p><p>1 Oak Ave, Austin, TX 78701</p>",
    "<p>123 Main Street, Austin, TX 78701</p>",                                              # template text
    "<p>5900 Balcones Drive</p><p>Suite 100</p><p>Austin, TX 78731</p>",                     # a registered agent's address
    "<p>2202 Oak Rd. PO Box 210129</p><p>Dallas, TX 75211</p>",                              # where payments go
    "<p>Mailing address</p><p>2 Oak Ave</p><p>Austin, TX 78701</p>",
    "<p>Returns: 2 Oak Ave</p><p>Austin, TX 78701</p>",
    "<p>4 bed, 3484 sq ft</p><p>2912 Oak Pkwy, Flower Mound, TX 75022</p><p>View home</p>",    # something they sell
    "<p>2 Oak Ave, PMB 311</p><p>Austin, TX 78701</p>",                                      # a rented mailbox
    "<p>8 Oak Ave, Wilmington, DE 19801</p>",                                                # where companies register
    "<p>1 Oak Ave, Austin, TX 02110</p>",                                                    # ZIP and state disagree
    "<p>Website by Pixel Shop, Austin, TX 78701</p>",
    "<p>Photo of a street</p><p>Austin, TX</p>",                                             # a caption
    "<p>1 Oak Ave, Austin, TX 78701</p><p>Acme Robotics is a Big Parent company</p>",        # may be the owner's address
])
def test_contact_blocks_that_settle_nothing(block):
    assert read("<p>Robots.</p>" + FOOT, block + FOOT)[1] is None


@pytest.mark.parametrize("block", [
    "<h4>United States</h4><p>HQ</p><p>+1 (877) 555-0100</p><h4>United Kingdom</h4>",                      # the label belongs to the office above
    "<h4>Headquarters</h4><p>1 King Street</p><p>1-416-555-0100</p><p>London</p>",
    "<h4>Headquarters</h4><p>New York, NY and Miami, FL</p>",
    "<p>Influence network targets the 2027 US Midterms, Israel's election</p>",                            # a headline
    "<p>11 Pembridge Road, United Kingdom</p>",
    "<p>Jersey City, USA</p><p>Athens, Greece</p>",
])
def test_labels_and_lists_that_settle_nothing(block):
    assert read("<p>Robots.</p>" + FOOT, block + FOOT)[1] is None


def test_canadian_headquarters_label():
    assert place(read("<p>Robots.</p>" + FOOT, "<h4>Headquarters</h4><p>1 King Street</p><p>Toronto, ON M5H 3T9, Canada</p><h4>London</h4>" + FOOT)) == ("Toronto", None, "Canada", "sentence")


def test_a_sold_company_needs_its_own_sentence():
    def sold(body):
        return hq_web.decide("acme.test", ["Acme"], [hq_web.read_page(f"<title>Acme</title><body>{body}</body>", "https://acme.test/", "home", "2026-12-29")], exited=True)
    assert sold("<footer>Acme, 1 Oak Ave, Austin, TX 78701</footer>")[1] is None
    assert sold("<p>Acme is headquartered in Austin, Texas.</p>")[1]["state"] == "TX"


def test_a_city_split_over_two_lines():
    assert place(read("<p>Robots.</p>" + FOOT, "<p>195 Oak St, New</p><p>York, NY 10002, USA</p>" + FOOT))[:2] == ("New York", "NY")


def test_a_named_headquarters_settles_several_addresses():
    offices = "<p>Offices</p><p>5 Pine St, Boston, MA 02110</p><h3>Headquarters</h3><p>1 Oak Ave</p><p>Austin, TX 78701</p>"
    assert place(read("<p>Robots.</p>" + FOOT, offices + FOOT)) == ("Austin", "TX", "US", "sentence")


def test_a_sentence_that_the_address_contradicts_is_ambiguous():
    assert read("<p>We are based in Austin, Texas.</p>" + FOOT, "<p>5 Pine St, Boston, MA 02110</p>" + FOOT)[0] == "ambiguous"
    assert read("<p>We are based in Austin, Texas.</p>", "<p>Acme Robotics is headquartered in Miami, Florida.</p>")[0] == "ambiguous"


def test_the_site_must_be_the_companys_own():
    page = "<p>We are headquartered in Austin, Texas.</p>"
    assert read(page, title="Big Parent", name="Widgetry", domain="bigparent.test")[0] == "not_named"
    assert read(page + "<p>Widgetry joined us in 2020.</p>", title="Big Parent", name="Widgetry", domain="bigparent.test")[0] == "not_named"
    assert read(page, title="ACMETOTO Slot Online | Acme Robotics")[0] == "parked"
    assert read("<p>This domain is for sale. Austin, TX 78701</p>")[0] == "parked"


def test_quotes_carry_no_contact_details_or_people():
    _, row = read(f"<p>Acme Robotics was founded by Jo Doe and is based in Austin, Texas, call 512-555-0100 or jo@acme.test now.</p>{FOOT}")
    if row:
        assert not re.search(r"Jo Doe|555|@", row["quote"]) and len(row["quote"]) <= 160


@pytest.mark.parametrize("said,kept", [
    ("Acme Robotics is an Austin-based robotics company founded by Jordan Doe.", "Acme Robotics is an Austin-based robotics company"),
    ("Acme Robotics is headquartered in Austin, Texas, and is led by Jordan Doe.", "Acme Robotics is headquartered in Austin, Texas"),
    ("Acme Robotics is headquartered in Austin, Texas, and builds arms for international manufacturers of parts.",
     "Acme Robotics is headquartered in Austin, Texas, and builds arms for international"),
])
def test_quotes_stop_before_people_and_on_a_whole_word(said, kept):
    assert read(f"<p>{said}</p>")[1]["quote"] == kept


def test_the_sample_is_half_texas_and_repeats():
    df = pd.DataFrame({"domain": [f"d{i}.test" for i in range(40)], "state": ["TX", "CA", None, "TX"] * 10})
    got = hq_web.draw_sample(df, n=5)
    assert (got["state"] == "TX").sum() == 5 and len(got) == 10 and got["domain"].is_unique
    assert got["domain"].tolist() == hq_web.draw_sample(df.iloc[::-1], n=5)["domain"].tolist()


# ---- what a stated headquarters does to a company -----------------------------------------------------
def site_rec(**kw):
    base = dict(mention_id="m", source="portfolio:x", family="investor_page", name="Acme", name_norm="acme", aliases=None, domain="acme.test", city=None, state=None,
                zip=None, duns=None, uei=None, cik=None, kind="company")
    return {**base, **kw}


def test_a_website_joins_only_the_company_that_uses_it():
    site = site_rec(mention_id="s", source="company_site", family="company_site", city="Austin", state="TX")
    others = [site_rec(), site_rec(mention_id="b", name="Beta Labs", name_norm="beta labs"),
              site_rec(mention_id="c", domain=None, city="Austin", state="TX"), site_rec(mention_id="d", domain="acme.example")]
    recs = prepare(pd.DataFrame([site, *others]))
    assert [score_pair(recs[0], r)[0] >= ACCEPT for r in recs[1:]] == [True, False, False, False]


def test_a_website_joins_a_company_from_an_added_out_of_state_list():
    recs = prepare(pd.DataFrame([site_rec(mention_id="s", source="company_site", family="company_site", city="Austin", state="TX"), site_rec()]))
    recs[1]["added"] = recs[1]["remote"] = True
    assert score_pair(*recs)[:2] == (0.97, "own_website")


def small_db(tmp_path, monkeypatch, rows, extra_locations=()):
    """Three made-up companies in a Texas accelerator, then the website rows, through load, matching and the definition."""
    con = db.connect(":memory:")
    con.execute("CREATE TABLE raw.formd (cik VARCHAR, name VARCHAR, people VARCHAR, fund_type VARCHAR, city VARCHAR, state VARCHAR, filing_date DATE, accession VARCHAR, file_num VARCHAR)")
    con.execute("CREATE TABLE raw.program_index AS SELECT 'p' AS slug, 'Prog' AS name, 'accelerator' AS type, 'Austin' AS hq_city, 'TX' AS hq_state")
    for n in ("Acmelytics", "Bravonix", "Cobaltier"):
        mid, d = f"program:p:{n.lower()}", f"{n.lower()}.test"
        con.execute("INSERT INTO clean.mention BY NAME SELECT ? AS mention_id, 'program:p' AS source, 'program_page' AS family, 'company' AS kind, ? AS name, ? AS name_norm, "
                    "? AS website, ? AS domain, 'https://p.test' AS source_url, DATE '2026-01-01' AS retrieved_at, '{}' AS extra", [mid, n, n.lower(), d, d])
        con.execute("INSERT INTO clean.event BY NAME SELECT ? AS event_id, ? AS mention_id, 'program' AS type, DATE '2024-01-01' AS event_date, 'Prog' AS label, "
                    "'{\"program\": \"p\"}' AS detail, 'program:p' AS source, 'https://p.test' AS source_url", [mid, mid])
    con.execute("INSERT INTO clean.mention BY NAME SELECT 'investor_list:lone' AS mention_id, 'investor_list' AS source, 'investor_page' AS family, 'investor' AS kind, "
                "'Lone Fund' AS name, 'lone fund' AS name_norm, 'https://l.test' AS source_url, DATE '2026-01-01' AS retrieved_at, '{}' AS extra")
    for mid, city, st in extra_locations:
        con.execute("INSERT INTO clean.location_obs BY NAME SELECT ? AS mention_id, ? AS city, ? AS state, 'US' AS country, 'listing' AS basis, 'program:p' AS source, "
                    "'https://p.test' AS source_url, DATE '2026-01-01' AS retrieved_at", [mid, city, st])
    monkeypatch.setattr(hq_web, "OUT", tmp_path / "hq.parquet")
    monkeypatch.setattr(build, "load_decisions", dict)          # the real decisions name real companies, which this made-up world does not have
    monkeypatch.setattr(build, "load_listings", dict)          # nor the real listings and labels
    monkeypatch.setattr(build, "load_labels", dict)
    monkeypatch.setattr(build, "load_support", dict)
    pd.DataFrame([dict(zip(hq_web.COLS, r)) for r in rows], columns=hq_web.COLS).to_parquet(hq_web.OUT)
    hq_web.load(con)
    resolve.run(con, "company")
    resolve.run(con, "investor")
    build.build(con)
    return {r["company_id"]: r for r in build._records(con, "SELECT * FROM analytics.company")}, build._records(con, "SELECT * FROM analytics.conflict WHERE attribute = 'hq'")


def test_texas_makes_likely_elsewhere_makes_excluded(tmp_path, monkeypatch):
    rows = [("acmelytics.test", "Acmelytics", "Austin", "TX", "US", "sentence", "q", "https://acmelytics.test/", "2026-12-29"),
            ("bravonix.test", "Bravonix", "London", None, "United Kingdom", "sentence", "q", "https://bravonix.test/", "2026-12-29")]
    c, _ = small_db(tmp_path, monkeypatch, rows)
    assert set(c) == {"acmelytics", "bravonix", "cobaltier"}                             # websites add no companies
    assert (c["acmelytics"]["tracked"], c["acmelytics"]["label"], c["acmelytics"]["hq_city"]) == (True, "LIKELY", "Austin")
    assert (c["bravonix"]["tracked"], c["bravonix"]["current_state"]) == (False, "United Kingdom")
    assert c["cobaltier"]["label"] == "UNCONFIRMED"                                      # still only implied by the program


def test_a_second_family_makes_verified_and_a_contradiction_is_logged(tmp_path, monkeypatch):
    rows = [("acmelytics.test", "Acmelytics", "Austin", "TX", "US", "sentence", "q", "https://acmelytics.test/", "2026-12-29"),
            ("bravonix.test", "Bravonix", "Boston", "MA", "US", "sentence", "q", "https://bravonix.test/", "2026-12-29")]
    c, conflicts = small_db(tmp_path, monkeypatch, rows, [("program:p:acmelytics", "Austin", "TX"), ("program:p:bravonix", "Austin", "TX")])
    assert c["acmelytics"]["label"] == "VERIFIED"
    assert [x["entity_id"] for x in conflicts] == ["bravonix"] and "Boston" in conflicts[0]["candidates"] and "Austin" in conflicts[0]["candidates"]


def test_a_checked_headquarters_replaces_or_drops_what_the_crawl_said():
    import pytest

    from wildcatter.hq_web import corrected
    base = {"city": "Ball Ground", "state": "GA", "country": "US", "basis": "sentence", "quote": "q", "page_url": "u", "retrieved_at": "2026-01-01"}
    rows = [{"domain": "a.com", **base}, {"domain": "b.com", **base}, {"domain": "c.com", **base}]
    fix = {"city": "Austin", "state": "TX", "country": "US", "source_url": "v", "reason": "r", "checked_on": "2026-01-02"}
    out = corrected(rows, [{"domain": "a.com", "action": "replace", **fix}, {"domain": "b.com", "action": "drop", **fix}])
    assert [(r["domain"], r["city"], r["basis"]) for r in out] == [("a.com", "Austin", "reviewed"), ("c.com", "Ball Ground", "sentence")]
    with pytest.raises(ValueError):
        corrected(rows, [{"domain": "a.com", "action": "remove", **fix}])
