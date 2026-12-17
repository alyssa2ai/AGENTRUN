"""Client-side tool-call parser (version "two-pass-v2+client-fallback").

Reproduces the full legacy parsing pipeline: the two server passes of
parse_model_output() in serving/colab_server_v2.py / colab_server_e4.py, then
ft_agent.py's client-side fallback for bare {"name": ..., "arguments": {...}}
JSON when the server found no tagged call. In the v2 measurement setup the server returns the
raw generation and parsing happens here, so the raw text, the parser version
and the parse result are all logged and replayable.
"""

from __future__ import annotations

import json
import re

PARSER_VERSION = "two-pass-v2+client-fallback"

_OPEN = "<" + "tool_call" + ">"
_CLOSE = "</" + "tool_call" + ">"
TOOL_CALL_CLOSED = re.compile(re.escape(_OPEN) + r"\s*(\{.*?\})\s*" + re.escape(_CLOSE), re.DOTALL)
TOOL_CALL_OPEN = re.compile(re.escape(_OPEN) + r"\s*(\{.*?\})", re.DOTALL)
# ft_agent.QwenRemoteClient._parse_tool_calls_from_text, strategy 2
BARE_JSON = re.compile(r'\{"name":\s*"[^"]+",\s*"arguments":\s*\{.*?\}\}', re.DOTALL)


def server_parse(raw_text: str) -> dict:
    """The server-side two-pass parser exactly as in colab_server_v2.py."""
    out = _two_pass(raw_text)
    return {"tool_calls": out["tool_calls"], "text": out["text"]}


def _two_pass(raw_text: str) -> dict:
    """Return {"tool_calls": [...], "text": None, "parse_path": ...} when a
    tool call is found, else {"tool_calls": [], "text": raw_text.strip(), ...}.

    parse_path is one of "closed", "open_fallback", "none" — extra
    information not returned by the v2 server, used for failure analysis."""
    matches = TOOL_CALL_CLOSED.findall(raw_text)
    if matches:
        calls = []
        for m in matches:
            try:
                parsed = json.loads(m)
            except json.JSONDecodeError:
                continue
            name = parsed.get("name") if isinstance(parsed, dict) else None
            if name:
                calls.append({"name": name, "arguments": parsed.get("arguments", {})})
        if calls:
            return {"tool_calls": calls, "text": None, "parse_path": "closed"}

    first = TOOL_CALL_OPEN.search(raw_text)
    if first:
        try:
            parsed = json.loads(first.group(1))
            name = parsed.get("name") if isinstance(parsed, dict) else None
            if name:
                return {"tool_calls": [{"name": name, "arguments": parsed.get("arguments", {})}],
                        "text": None, "parse_path": "open_fallback"}
        except json.JSONDecodeError:
            pass

    return {"tool_calls": [], "text": raw_text.strip(), "parse_path": "none"}


def parse_model_output(raw_text: str) -> dict:
    """Server two-pass parse, then ft_agent's bare-JSON fallback (only when
    the server found no call). parse_path: closed | open_fallback |
    client_bare_json | none."""
    out = _two_pass(raw_text)
    if out["tool_calls"]:
        return out
    calls = []
    for m in BARE_JSON.findall(out["text"] or ""):
        try:
            data = json.loads(m)
        except Exception:
            continue
        if data.get("name"):
            calls.append({"name": data["name"], "arguments": data.get("arguments", {})})
    if calls:
        return {"tool_calls": calls, "text": None, "parse_path": "client_bare_json"}
    return out
