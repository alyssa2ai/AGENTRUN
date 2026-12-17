"""Deterministic tool environment, outcome classes, and parser equivalence."""

import json
import re
from pathlib import Path

import pytest

from agentrun_v2.env import world
from agentrun_v2.env.toolenv import OK, TOOL_ERROR, VALIDATION_ERROR, ToolEnv
from agentrun_v2.parser import parse_model_output, server_parse

REPO = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def env():
    return ToolEnv()


def test_env_data_regenerates_byte_for_byte(tmp_path):
    paths = world.write_env_data(tmp_path)
    for name in ("corpus.jsonl", "weather.json", "entities.json"):
        assert paths[name.split(".")[0]].read_bytes() == (world.DATA_DIR / name).read_bytes(), name


def test_search_is_deterministic_and_finds_entity(env):
    town = json.loads((world.DATA_DIR / "entities.json").read_text())["towns"][0]["name"]
    a = env.call("web_search", {"query": f"population of {town}"})
    b = env.call("web_search", {"query": f"population of {town}"})
    assert a.status == OK and a.observation == b.observation
    assert town in json.loads(a.observation)["results"][0]["title"]


def test_outcome_classes(env):
    assert env.call("calculator", {"expression": "7 * 6"}).status == OK
    dz = env.call("calculator", {"expression": "5 / 0"})
    assert dz.status == TOOL_ERROR and dz.observation.startswith("ERROR")
    assert env.call("calculator", {"expression": "2 ^ 3"}).status == TOOL_ERROR  # invalid characters
    assert env.call("get_weather", {"city": "Atlantis"}).status == TOOL_ERROR
    for name, args in [("calculator", {"expr": "1"}), ("calculator", {"expression": 5}), ("nope", {}),
                       ("word_count", "text"), ("web_search", {"query": "x", "extra": 1})]:
        out = env.call(name, args)
        assert out.status == VALIDATION_ERROR and out.observation.startswith("ERROR"), (name, args)


def test_weather_is_frozen_and_case_insensitive(env):
    a = json.loads(env.call("get_weather", {"city": "KRAKOW"}).observation)
    assert a["city"] == "Kraków" and a["source"] == "frozen-snapshot"


def _server_parser():
    src = (REPO / "serving" / "colab_server_v2.py").read_text(encoding="utf-8")
    start = src.index("TOOL_CALL_CLOSED = ")
    end = src.index("@app.post")
    ns = {"re": re, "json": json}
    exec(src[start:end], ns)
    return ns["parse_model_output"]


@pytest.mark.parametrize("raw", [
    "The answer is 42.",
    '<tool_call>\n{"name": "calculator", "arguments": {"expression": "2+2"}}\n</tool_call>',
    '<tool_call>{"name": "a", "arguments": {}}</tool_call><tool_call>{"name": "b", "arguments": {"x": 1}}</tool_call>',
    '<tool_call>\n{"name": "web_search", "arguments": {"query": "x"}}\n<tool_call>\n<tool_call>',
    '<tool_call>{not json}</tool_call> trailing',
    '<tool_call>{"arguments": {}}</tool_call>',
    "",
])
def test_server_stage_matches_server_v2_parser(raw):
    assert server_parse(raw) == _server_parser()(raw)


def test_client_fallback_matches_ft_agent_for_bare_json():
    raw = 'Sure. {"name": "calculator", "arguments": {"expression": "2+2"}}'
    assert _server_parser()(raw)["tool_calls"] == []  # server misses it ...
    out = parse_model_output(raw)  # ... ft_agent's client fallback catches it
    assert out["parse_path"] == "client_bare_json"
    assert out["tool_calls"] == [{"name": "calculator", "arguments": {"expression": "2+2"}}]
