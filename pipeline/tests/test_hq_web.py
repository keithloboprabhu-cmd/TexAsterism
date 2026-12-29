"""Headquarters read from companies' own websites. Every page and company here is made up."""
import contextlib
import json
import re

import pytest

from wildcatter import hq_crawl, hq_web
from wildcatter.fetch import Blocked, Fetcher, Unreachable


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
    "<p>2 Oak Ave, PMB 311</p><p>Austin, TX 78701</p>",                                      # a rented mailbox
    "<p>8 Oak Ave, Wilmington, DE 19801</p>",                                                # where companies register
    "<p>1 Oak Ave, Austin, TX 02110</p>",                                                    # ZIP and state disagree
    "<p>Website by Pixel Shop, Austin, TX 78701</p>",
    "<p>Photo of a street</p><p>Austin, TX</p>",                                             # a caption
    "<p>1 Oak Ave, Austin, TX 78701</p><p>Acme Robotics is a Big Parent company</p>",        # may be the owner's address
])
def test_contact_blocks_that_settle_nothing(block):
    assert read("<p>Robots.</p>" + FOOT, block + FOOT)[1] is None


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
    assert read("<p>This domain is for sale. Austin, TX 78701</p>")[0] == "parked"


def test_quotes_carry_no_contact_details_or_people():
    _, row = read(f"<p>Acme Robotics was founded by Jo Doe and is based in Austin, Texas, call 512-555-0100 or jo@acme.test now.</p>{FOOT}")
    if row:
        assert not re.search(r"Jo Doe|555|@", row["quote"]) and len(row["quote"]) <= 160
