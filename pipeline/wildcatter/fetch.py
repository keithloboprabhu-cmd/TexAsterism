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
from urllib.parse import urlparse

import requests

from . import config


class Blocked(RuntimeError):
    """Raised when policy (deny list or robots.txt) forbids a fetch."""


@dataclass
class Response:
    url: str
    status: int
    content: bytes
    retrieved_at: str  # ISO date (UTC) the bytes were actually downloaded
    from_cache: bool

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

    def get(self, url: str, *, method: str = "GET", json_body=None, max_age_days: float | None = 30,
            headers: dict | None = None, timeout: int = 60) -> Response:
        if self.denied(url):
            raise Blocked(f"deny-listed host: {url}")
        key = url if json_body is None else url + "\n" + json.dumps(json_body, sort_keys=True)
        body_path, meta_path = self._cache_paths(key)
        if max_age_days is not None and body_path.exists() and meta_path.exists():
            meta = json.loads(meta_path.read_text())
            age = (time.time() - meta["ts"]) / 86400
            if age <= max_age_days:
                return Response(url, meta["status"], body_path.read_bytes(), meta["retrieved_at"], True)
        if not self.allowed_by_robots(url):
            raise Blocked(f"robots.txt disallows: {url}")
        host = urlparse(url).netloc
        for attempt in range(4):
            self._wait(host)
            try:
                if method == "POST":
                    r = self.session.post(url, json=json_body, headers=headers, timeout=timeout)
                else:
                    r = self.session.get(url, headers=headers, timeout=timeout)
            except requests.RequestException:
                if attempt == 3:
                    raise
                time.sleep(5 * (attempt + 1))
                continue
            if r.status_code in (429, 500, 502, 503, 504) and attempt < 3:
                time.sleep(15 * (attempt + 1))
                continue
            break
        resp = Response(url, r.status_code, r.content, utc_today(), False)
        if r.status_code == 200:
            body_path.parent.mkdir(parents=True, exist_ok=True)
            body_path.write_bytes(r.content)
            meta_path.write_text(json.dumps({"url": url, "status": 200, "ts": time.time(),
                                             "retrieved_at": resp.retrieved_at}))
        return resp
