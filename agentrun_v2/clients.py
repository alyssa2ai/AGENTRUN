"""Model clients for the v2 runner, plus record/replay.

A client maps (messages, tools) -> {"raw_text": str, "meta": {...}}.
Parsing is done by the runner (agentrun_v2.parser), never by the client, so
the raw generation is always logged.

RecordingClient stores every request/response pair in a JSONL "cassette".
ReplayClient serves responses from a cassette and refuses any request it has
not seen, so a replay either reproduces the original run exactly or fails
loudly.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict, deque
from pathlib import Path
from typing import Callable, Protocol


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def request_hash(messages: list[dict], tools: list[dict]) -> str:
    return hashlib.sha256(canonical({"messages": messages, "tools": tools}).encode("utf-8")).hexdigest()


class ModelClient(Protocol):
    def describe(self) -> dict: ...

    def generate(self, messages: list[dict], tools: list[dict]) -> dict: ...


class ScriptedClient:
    """Deterministic stand-in model for tests and dry runs: `policy` maps the
    conversation so far to raw model text."""

    def __init__(self, policy: Callable[[list[dict]], str], name: str = "scripted"):
        self.policy, self.name = policy, name

    def describe(self) -> dict:
        return {"client": "ScriptedClient", "name": self.name}

    def generate(self, messages, tools):
        return {"raw_text": self.policy(messages), "meta": {"scripted": True}}


class HttpRawClient:
    """Client for serving/colab_server_v3.py (POST /generate returns the raw
    generation and generation metadata). Imports httpx lazily so the CPU-only
    test suite does not need it."""

    def __init__(self, url: str, timeout: float = 180.0):
        self.url = url.rstrip("/")
        self.timeout = timeout
        self._health: dict | None = None

    def describe(self) -> dict:
        if self._health is None:
            import httpx
            r = httpx.get(self.url + "/health", timeout=30)
            r.raise_for_status()
            self._health = r.json()
        return {"client": "HttpRawClient", "url_redacted": True, "server": self._health}

    def generate(self, messages, tools):
        import httpx
        r = httpx.post(self.url + "/generate", json={"messages": messages, "tools": tools}, timeout=self.timeout)
        r.raise_for_status()
        body = r.json()
        if "raw_text" not in body:
            raise RuntimeError("server did not return raw_text; use serving/colab_server_v3.py")
        return {"raw_text": body["raw_text"], "meta": body.get("meta", {})}


class RecordingClient:
    def __init__(self, inner: ModelClient, cassette: Path):
        self.inner, self.cassette = inner, Path(cassette)
        if self.cassette.exists():
            raise FileExistsError(f"{self.cassette} exists; use a new cassette path per run")
        self.cassette.parent.mkdir(parents=True, exist_ok=True)

    def describe(self) -> dict:
        return {**self.inner.describe(), "recording_to": self.cassette.name}

    def generate(self, messages, tools):
        resp = self.inner.generate(messages, tools)
        with open(self.cassette, "a", encoding="utf-8") as f:
            f.write(canonical({"request_sha256": request_hash(messages, tools), "response": resp}) + "\n")
        return resp


class ReplayMiss(RuntimeError):
    pass


class ReplayClient:
    def __init__(self, cassette: Path):
        self.cassette = Path(cassette)
        self._q: dict[str, deque] = defaultdict(deque)
        for line in self.cassette.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                self._q[rec["request_sha256"]].append(rec["response"])

    def describe(self) -> dict:
        h = hashlib.sha256(self.cassette.read_bytes()).hexdigest()
        return {"client": "ReplayClient", "cassette": self.cassette.name, "cassette_sha256": h}

    def generate(self, messages, tools):
        key = request_hash(messages, tools)
        if not self._q[key]:
            raise ReplayMiss(f"no recorded response for request {key[:12]}")
        return self._q[key].popleft()

    def unused(self) -> int:
        return sum(len(q) for q in self._q.values())
