import pytest
from wildcatter.fetch import Blocked, Fetcher


class Page:
    def __init__(self, status=200, text="", to=None):
        self.status_code, self.text, self.content = status, text, text.encode()
        self.headers = {"location": to} if to else {}


def reader(tmp_path, pages):
    f = Fetcher(cache_dir=tmp_path) if "cache_dir" in Fetcher.__init__.__code__.co_varnames else Fetcher()
    f.cache_dir, f.min_interval = tmp_path, 0
    asked = []
    f.session.get = lambda url, **k: asked.append(url) or pages.get(url, Page(404))
    return f, asked


def test_a_redirect_is_followed_when_the_target_allows_it(tmp_path):
    f, _ = reader(tmp_path, {"https://a.example/x": Page(301, to="https://b.example/y"), "https://b.example/y": Page(200, "hello")})
    assert f.get("https://a.example/x").content == b"hello"


def test_a_redirect_into_a_closed_page_is_refused_unread(tmp_path):
    f, asked = reader(tmp_path, {"https://a.example/x": Page(301, to="https://b.example/private"),
                                 "https://b.example/robots.txt": Page(200, "User-agent: *\nDisallow: /private\n"), "https://b.example/private": Page(200, "no")})
    with pytest.raises(Blocked):
        f.get("https://a.example/x")
    assert "https://b.example/private" not in asked


def test_a_redirect_to_a_site_that_refuses_its_rules_is_refused(tmp_path):
    f, asked = reader(tmp_path, {"https://a.example/x": Page(302, to="https://c.example/"), "https://c.example/robots.txt": Page(403)})
    with pytest.raises(Blocked):
        f.get("https://a.example/x")
    assert "https://c.example/" not in asked
