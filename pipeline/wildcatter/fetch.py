"""Polite HTTP: robots.txt, per-host rate limits, deny list, on-disk cache.

Every network call in the pipeline goes through `Fetcher.get` so that the rules in
SPEC.md ("respect robots.txt, rate limits, site terms") are enforced in one place.
"""
from __future__ import annotations

import hashlib
import json
import time
import urllib.robotparser
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests

from . import config
from .names import normalize_domain


class Blocked(RuntimeError):
    """Raised when policy (deny list or robots.txt) forbids a fetch."""


class Unreachable(Blocked):
    """robots.txt could not be read because the host did not answer, so the page is not fetched either."""


@dataclass
class Response:
    url: str
    status: int
    content: bytes
    retrieved_at: str  # ISO date (UTC) the bytes were actually downloaded
    from_cache: bool
    final_url: str | None = None  # set by `stay_on` fetches: where the redirects led (possibly not followed)

    @property
    def text(self) -> str:
        return self.content.decode("utf-8", errors="replace")

    def json(self):
        return json.loads(self.content)


def utc_today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


class Fetcher:
    def __init__(self, user_agent: str | None = None, min_interval: float = 2.0,
                 cache_dir: Path | None = None, respect_robots: bool = True):
        self.ua = user_agent or config.GENERIC_UA
        self.min_interval = min_interval
        self.cache_dir = Path(cache_dir or config.CACHE / "http")
        self.respect_robots = respect_robots
        self._last: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self._no_answer: set[str] = set()
        self.session = requests.Session()
        self.session.headers["User-Agent"] = self.ua

    # -- policy ---------------------------------------------------------------
    @staticmethod
    def denied(url: str) -> bool:
        host = (urlparse(url).hostname or "").lower()
        return any(host == d or host.endswith("." + d) for d in config.DENY_HOSTS)

    def allowed_by_robots(self, url: str) -> bool:
        if not self.respect_robots:
            return True
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"
        if base not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                self._wait(p.netloc)
                r = self.session.get(base + "/robots.txt", timeout=20)
                if r.status_code == 200 and "<html" not in r.text[:200].lower():
                    rp.parse(r.text.splitlines())
                    self._robots[base] = rp
                elif r.status_code in (401, 403):
                    # A robots.txt we are not allowed to read means: stay out.
                    self._robots[base] = None
                else:
                    rp.parse([])
                    self._robots[base] = rp
            except requests.RequestException:
                self._robots[base] = None
                self._no_answer.add(base)
        rp = self._robots[base]
        if rp is None:
            return False
        return rp.can_fetch(self.ua, url)

    def _wait(self, host: str) -> None:
        last = self._last.get(host, 0.0)
        delay = self.min_interval - (time.monotonic() - last)
        if delay > 0:
            time.sleep(delay)
        self._last[host] = time.monotonic()

    # -- fetch ----------------------------------------------------------------
    def _cache_paths(self, key: str) -> tuple[Path, Path]:
        h = hashlib.sha1(key.encode()).hexdigest()
        d = self.cache_dir / h[:2]
        return d / (h + ".bin"), d / (h + ".json")

    def _get_within(self, url: str, domain: str, headers, timeout: int, max_bytes: int = 3_000_000,
                    max_seconds: int = 45) -> tuple[int, bytes, str]:
        """GET that follows redirects only while they stay on `domain`, checking robots.txt for every new host.

        A redirect that leaves the domain is returned (status 3xx, target as final URL), never followed."""
        for _ in range(6):
            with self.session.get(url, headers=headers, timeout=timeout, allow_redirects=False, stream=True) as r:
                if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
                    target = urljoin(url, r.headers["location"])
                    if normalize_domain(target) != domain or self.denied(target):
                        return r.status_code, b"", target
                    if target.startswith("http://"):
                        target = "https://" + target[7:]
                else:
                    body, start = b"", time.monotonic()
                    for chunk in r.iter_content(65536):
                        body += chunk
                        if len(body) > max_bytes or time.monotonic() - start > max_seconds:
                            break
                    return r.status_code, body[:max_bytes], url
            if not self.allowed_by_robots(target):
                raise Blocked(f"robots.txt disallows: {target}")
            self._wait(urlparse(target).netloc)
            url = target
        raise requests.TooManyRedirects(url)

    def _follow(self, url: str, headers, timeout: int) -> requests.Response:
        """GET that follows redirects one at a time: every address on the way must be one we may read."""
        for _ in range(10):
            r = self.session.get(url, headers=headers, timeout=timeout, allow_redirects=False)
            if r.status_code not in (301, 302, 303, 307, 308) or not r.headers.get("location"):
                return r
            url = urljoin(url, r.headers["location"])
            if self.denied(url):
                raise Blocked(f"redirects to a deny-listed host: {url}")
            if not self.allowed_by_robots(url):
                raise Blocked(f"robots.txt disallows: {url}")
            self._wait(urlparse(url).netloc)
        raise requests.TooManyRedirects(url)

    def get(self, url: str, *, method: str = "GET", json_body=None, max_age_days: float | None = 30,
            headers: dict | None = None, timeout: int = 60, stay_on: str | None = None) -> Response:
        if self.denied(url):
            raise Blocked(f"deny-listed host: {url}")
        key = url if json_body is None else url + "\n" + json.dumps(json_body, sort_keys=True)
        body_path, meta_path = self._cache_paths(key)
        if max_age_days is not None and body_path.exists() and meta_path.exists():
            meta = json.loads(meta_path.read_text())
            age = (time.time() - meta["ts"]) / 86400
            if age <= max_age_days:
                return Response(url, meta["status"], body_path.read_bytes(), meta["retrieved_at"], True, meta.get("final_url"))
        if not self.allowed_by_robots(url):
            p = urlparse(url)
            if f"{p.scheme}://{p.netloc}" in self._no_answer:
                raise Unreachable(f"no answer from {p.netloc}")
            raise Blocked(f"robots.txt disallows: {url}")
        host = urlparse(url).netloc
        final = None
        for attempt in range(4):
            self._wait(host)
            try:
                if stay_on:
                    status, content, final = self._get_within(url, stay_on, headers, timeout)
                    if status in (429, 500, 502, 503, 504) and attempt < 3:
                        time.sleep(15 * (attempt + 1))
                        continue
                    break
                if method == "POST":
                    r = self.session.post(url, json=json_body, headers=headers, timeout=timeout)
                else:
                    r = self._follow(url, headers, timeout)
            except requests.RequestException:
                if attempt == 3:
                    raise
                time.sleep(5 * (attempt + 1))
                continue
            if r.status_code in (429, 500, 502, 503, 504) and attempt < 3:
                time.sleep(15 * (attempt + 1))
                continue
            status, content = r.status_code, r.content
            break
        resp = Response(url, status, content, utc_today(), False, final)
        if status == 200:
            body_path.parent.mkdir(parents=True, exist_ok=True)
            body_path.write_bytes(content)
            meta_path.write_text(json.dumps({"url": url, "status": 200, "ts": time.time(), "final_url": final,
                                             "retrieved_at": resp.retrieved_at}))
        return resp
