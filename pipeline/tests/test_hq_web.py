"""Headquarters read from companies' own websites. Every page and company here is made up."""
import contextlib

import pytest

from wildcatter import hq_crawl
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
