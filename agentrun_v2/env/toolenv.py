"""Deterministic tool environment with explicit outcome classes.

Every tool call is executed and classified as exactly one of:

  OK                 the tool ran and returned a normal result
  VALIDATION_ERROR   the call itself was malformed: unknown tool name,
                     non-object arguments, missing / unexpected / wrongly
                     typed argument (the tool never ran)
  TOOL_ERROR         the call was well formed but the tool failed or rejected
                     the input (e.g. division by zero, invalid characters in
                     an expression, unknown city)

The observation string the model sees keeps the legacy convention: errors
start with "ERROR" (ft_agent.py marks is_error that way), so the agent-facing
behaviour matches the original setup.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from tools import calculator, word_count

DATA_DIR = Path(__file__).resolve().parent / "env_data"
ENV_VERSION = "frozen-env-v1"

OK, VALIDATION_ERROR, TOOL_ERROR = "OK", "VALIDATION_ERROR", "TOOL_ERROR"

# Same names, descriptions and parameter schemas as the live MCP server, so
# the tools block the model sees is unchanged (see mcp_server.py).
TOOL_SCHEMAS = [
    {"type": "function", "function": {
        "name": "calculator", "description": "Evaluate a basic arithmetic expression, e.g. '12 * (3 + 4)'.",
        "parameters": {"type": "object", "properties": {"expression": {"type": "string", "title": "Expression"}},
                       "required": ["expression"], "title": "calculatorArguments"}}},
    {"type": "function", "function": {
        "name": "word_count", "description": "Count the number of words in a piece of text.",
        "parameters": {"type": "object", "properties": {"text": {"type": "string", "title": "Text"}},
                       "required": ["text"], "title": "word_countArguments"}}},
    {"type": "function", "function": {
        "name": "web_search", "description": "Search the live web for current information and return structured JSON.",
        "parameters": {"type": "object", "properties": {"query": {"type": "string", "title": "Query"}},
                       "required": ["query"], "title": "web_searchArguments"}}},
    {"type": "function", "function": {
        "name": "get_weather", "description": "Get current real-time weather for a city.",
        "parameters": {"type": "object", "properties": {"city": {"type": "string", "title": "City"}},
                       "required": ["city"], "title": "get_weatherArguments"}}},
]
_SIGNATURES = {t["function"]["name"]: t["function"]["parameters"] for t in TOOL_SCHEMAS}


@dataclass
class ToolOutcome:
    tool_name: str
    arguments: object
    status: str  # OK | VALIDATION_ERROR | TOOL_ERROR
    observation: str  # exactly what the model sees
    detail: str = ""  # machine-readable reason for non-OK outcomes


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.lower()


_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = {"the", "a", "an", "of", "in", "is", "what", "who", "for", "to", "and", "on", "by", "does", "did", "how",
         "many", "much", "which", "was", "it", "its", "search", "web", "find", "look", "up", "tell", "me", "please",
         "current", "currently", "about", "are", "do", "with"}


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(normalize(text)) if t not in _STOP]


class FrozenSearch:
    """BM25 over title + text of the frozen corpus. Deterministic: ties are
    broken by doc_id."""

    def __init__(self, docs: list[dict], k1: float = 1.2, b: float = 0.75):
        self.docs = docs
        self.k1, self.b = k1, b
        self.toks = [tokenize(d["title"] + " " + d["text"]) for d in docs]
        self.avgdl = sum(map(len, self.toks)) / len(self.toks)
        df = Counter(t for toks in self.toks for t in set(toks))
        n = len(docs)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
        self.tf = [Counter(toks) for toks in self.toks]

    def search(self, query: str, k: int = 5) -> list[dict]:
        q = tokenize(query)
        scored = []
        for i, tf in enumerate(self.tf):
            dl = len(self.toks[i])
            s = 0.0
            for t in q:
                if t in tf:
                    f = tf[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
            if s > 0:
                scored.append((-s, self.docs[i]["doc_id"], i))
        scored.sort()
        return [self.docs[i] for _, _, i in scored[:k]]


class ToolEnv:
    def __init__(self, data_dir: Path = DATA_DIR):
        corpus_path, weather_path = data_dir / "corpus.jsonl", data_dir / "weather.json"
        self.docs = [json.loads(line) for line in corpus_path.read_text(encoding="utf-8").splitlines() if line]
        self.weather = json.loads(weather_path.read_text(encoding="utf-8"))["readings"]
        self._weather_norm = {normalize(k): (k, v) for k, v in self.weather.items()}
        self.search_index = FrozenSearch(self.docs)
        h = hashlib.sha256()
        h.update(corpus_path.read_bytes())
        h.update(weather_path.read_bytes())
        self.data_hash = h.hexdigest()

    # -- individual tools (inputs already validated) --
    def _web_search(self, query: str) -> tuple[str, str, str]:
        hits = self.search_index.search(query, k=5)
        results = [{"title": d["title"], "url": d["url"], "snippet": d["text"][:500], "source": "frozen-corpus"}
                   for d in hits]
        if not results:
            return OK, json.dumps({"query": query, "results": [], "note": "no results found"}), ""
        return OK, json.dumps({"query": query, "results": results}), ""

    def _get_weather(self, city: str) -> tuple[str, str, str]:
        key = normalize(city).strip()
        key = key.split(",")[0].strip()
        if key not in self._weather_norm:
            return TOOL_ERROR, f"ERROR running tool 'get_weather': unknown city {city!r}", "unknown_city"
        name, r = self._weather_norm[key]
        return OK, json.dumps({"city": name, "temperature_c": r["temperature_c"], "condition": r["condition"],
                               "source": "frozen-snapshot"}), ""

    def _calculator(self, expression: str) -> tuple[str, str, str]:
        try:
            out = calculator(expression)
        except ZeroDivisionError as e:
            return TOOL_ERROR, f"ERROR running tool 'calculator': {e}", "division_by_zero"
        except Exception as e:  # SyntaxError, ValueError, OverflowError ...
            return TOOL_ERROR, f"ERROR running tool 'calculator': {e}", f"calc_{type(e).__name__}"
        if out == "Invalid characters in expression.":
            # Legacy behaviour returned this as a normal string; here it is
            # classified as a tool-level rejection but the text is unchanged.
            return TOOL_ERROR, out, "invalid_characters"
        return OK, out, ""

    def _word_count(self, text: str) -> tuple[str, str, str]:
        return OK, word_count(text), ""

    def call(self, name: object, arguments: object) -> ToolOutcome:
        if not isinstance(name, str) or name not in _SIGNATURES:
            return ToolOutcome(str(name), arguments, VALIDATION_ERROR,
                               f"ERROR calling MCP tool '{name}': Unknown tool", "unknown_tool")
        if not isinstance(arguments, dict):
            return ToolOutcome(name, arguments, VALIDATION_ERROR,
                               f"ERROR calling MCP tool '{name}': arguments must be an object", "args_not_object")
        sig = _SIGNATURES[name]
        missing = [p for p in sig["required"] if p not in arguments]
        extra = [p for p in arguments if p not in sig["properties"]]
        wrong = [p for p in sig["properties"] if p in arguments and not isinstance(arguments[p], str)]
        if missing or extra or wrong:
            detail = f"missing={missing} unexpected={extra} wrong_type={wrong}"
            return ToolOutcome(name, arguments, VALIDATION_ERROR,
                               f"ERROR calling MCP tool '{name}': invalid arguments ({detail})", "invalid_arguments")
        (arg,) = (arguments[p] for p in sig["required"])
        status, obs, detail = getattr(self, "_" + name)(arg)
        return ToolOutcome(name, arguments, status, obs, detail)
