"""
fixture_cassette.py -- HTTP-level record/replay for the two live tools
(web_search -> Tavily, get_weather -> Open-Meteo).

ANTIC 2026 revision, Experiment C. NOT part of the historical stack.

Design: the original provider code (providers/tavily_search.py,
providers/openmeteo_weather.py, snapshot of commit f9e6c60) is left byte-for-byte
unchanged. Only the module-level `requests` object those providers use is
replaced by a proxy that answers from a recorded cassette. Everything the
provider does with the HTTP response (field selection, the 500-character
snippet truncation, weather-code mapping, JSON serialisation in tools.py) is
therefore the historical code path.

Modes (env FIXTURE_MODE):
  replay  - strict: a request absent from the cassette raises a
            ConnectionError inside the provider. The provider's own error
            handling turns that into its historical failure output
            (empty result list / None). Every miss is written to
            FIXTURE_MISS_LOG and the analysis marks the run INVALID.
  record  - a request absent from the cassette is sent to the live API and
            appended to the cassette (with capture timestamp and host).
            Requests already in the cassette are replayed, never re-fetched.

Keys never include the API key. Responses are stored verbatim (parsed JSON
of the HTTP body) with a SHA-256 of their canonical JSON form.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import socket
import threading

import requests as _real_requests

_LOCK = threading.Lock()
_SECRET_FIELDS = {"api_key", "apikey", "key", "token"}


def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def request_key(method: str, url: str, params=None, json_body=None) -> dict:
    """Canonical, secret-free description of one HTTP request."""
    def clean(d):
        if not d:
            return {}
        return {k: (str(v) if not isinstance(v, (int, float, bool)) else v)
                for k, v in sorted(d.items()) if k.lower() not in _SECRET_FIELDS}
    return {"method": method.upper(), "url": url, "params": clean(params), "json": clean(json_body)}


def fixture_id(key: dict) -> str:
    return "fx_" + hashlib.sha256(_canon(key).encode("utf-8")).hexdigest()[:16]


class Cassette:
    def __init__(self, path: str):
        self.path = path
        self.entries: dict[str, dict] = {}
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    if line.strip():
                        e = json.loads(line)
                        self.entries[e["fixture_id"]] = e

    def get(self, fid: str):
        return self.entries.get(fid)

    def add(self, entry: dict) -> None:
        with _LOCK:
            self.entries[entry["fixture_id"]] = entry
            with open(self.path, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(_canon(entry) + "\n")


class _FakeResponse:
    def __init__(self, status: int, body):
        self.status_code = status
        self._body = body
        self.text = _canon(body)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise _real_requests.HTTPError(f"{self.status_code} (replayed)")

    def json(self):
        # Fresh copy each call so callers cannot mutate the cassette.
        return json.loads(_canon(self._body))


class CassetteRequests:
    """Drop-in for the `requests` module as used by the providers (get/post)."""

    HTTPError = _real_requests.HTTPError
    ConnectionError = _real_requests.ConnectionError

    def __init__(self, cassette: Cassette, mode: str, hit_log: str | None, miss_log: str | None,
                 source_label: str):
        assert mode in ("replay", "record"), mode
        self.cassette, self.mode = cassette, mode
        self.hit_log, self.miss_log = hit_log, miss_log
        self.source_label = source_label

    def _log(self, path, rec):
        if path:
            with _LOCK, open(path, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(_canon(rec) + "\n")

    def _do(self, method, url, params=None, json=None, timeout=None):
        key = request_key(method, url, params, json)
        fid = fixture_id(key)
        now = _dt.datetime.now(_dt.timezone.utc).isoformat()
        entry = self.cassette.get(fid)
        if entry is not None:
            self._log(self.hit_log, {"t": now, "fixture_id": fid, "key": key, "result": "hit"})
            return _FakeResponse(entry["status"], entry["response"])
        if self.mode == "replay":
            self._log(self.miss_log, {"t": now, "fixture_id": fid, "key": key, "result": "MISS"})
            raise _real_requests.ConnectionError(f"FIXTURE_MISS {fid}")
        # record mode: cross-process lock, re-read the cassette (another process may
        # have recorded this request meanwhile), and only then go live once.
        try:
            import fcntl
        except ImportError:  # Windows (local capture only): single process, no lock needed
            fcntl = None
        with open(self.cassette.path + ".lock", "a") as lockf:
            if fcntl:
                fcntl.flock(lockf, fcntl.LOCK_EX)
            try:
                fresh = Cassette(self.cassette.path)
                self.cassette.entries.update(fresh.entries)
                entry = self.cassette.get(fid)
                if entry is not None:
                    self._log(self.hit_log, {"t": now, "fixture_id": fid, "key": key, "result": "hit"})
                    return _FakeResponse(entry["status"], entry["response"])
                fn = _real_requests.post if method.upper() == "POST" else _real_requests.get
                try:
                    resp = fn(url, params=params, json=json, timeout=timeout)
                except Exception as exc:
                    self._log(self.miss_log, {"t": now, "fixture_id": fid, "key": key,
                                              "result": "LIVE_FETCH_FAILED", "error": type(exc).__name__})
                    raise _real_requests.ConnectionError(f"LIVE_FETCH_FAILED {fid}")
                if resp.status_code != 200:
                    # never freeze an API error as a fixture; the run is marked invalid
                    self._log(self.miss_log, {"t": now, "fixture_id": fid, "key": key,
                                              "result": "LIVE_HTTP_ERROR", "status": resp.status_code})
                    raise _real_requests.ConnectionError(f"LIVE_HTTP_{resp.status_code} {fid}")
                try:
                    body = resp.json()
                except Exception:
                    body = {"_non_json_body": resp.text}
                return self._store(fid, key, resp.status_code, body, now)
            finally:
                if fcntl:
                    fcntl.flock(lockf, fcntl.LOCK_UN)

    def _store(self, fid, key, status, body, now):
        entry = {
            "fixture_id": fid,
            "key": key,
            "status": status,
            "response": body,
            "response_sha256": hashlib.sha256(_canon(body).encode("utf-8")).hexdigest(),
            "captured_at_utc": now,
            "capture_host": socket.gethostname(),
            "provenance": self.source_label,
        }
        self.cassette.add(entry)
        self._log(self.hit_log, {"t": now, "fixture_id": fid, "key": key, "result": "recorded"})
        return _FakeResponse(entry["status"], entry["response"])

    def get(self, url, params=None, timeout=None, **_):
        return self._do("GET", url, params=params, timeout=timeout)

    def post(self, url, json=None, timeout=None, **_):
        return self._do("POST", url, json=json, timeout=timeout)


def install(cassette_path: str, mode: str, hit_log: str | None = None, miss_log: str | None = None,
            source_label: str = "live_capture_antic_revision_2026-12") -> CassetteRequests:
    """Patch the providers' `requests` reference. Call before providers are used."""
    import providers.openmeteo_weather as ow
    import providers.tavily_search as ts

    proxy = CassetteRequests(Cassette(cassette_path), mode, hit_log, miss_log, source_label)
    ts.requests = proxy
    ow.requests = proxy
    return proxy
