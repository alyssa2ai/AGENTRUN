"""
parser_tests.py -- what the single-pass and two-pass parsers actually do on a
fixed corpus of well-formed and malformed model outputs (ANTIC 2026 revision).

Parsers are extracted verbatim (AST) from the historical server files by
hpc/serve.py:load_parser, so this tests the exact code that served each
condition. The full historical pipeline also includes ft_agent.py's client-side
re-parse, which runs only when the server returns text and no tool_calls; that
is tested too ("pipeline" columns).

Writes ../tables/parser_behaviour.csv and ../tables/parser_behaviour.md.
"""

from __future__ import annotations

import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REV = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(REV, "hpc"))
sys.path.insert(0, os.path.join(REV, "stack_f9e6c60"))
from serve import load_parser  # noqa: E402

SERV = os.path.join(REV, "stack_f9e6c60", "serving")
single, _, _ = load_parser(os.path.join(SERV, "colab_server.py"))
single_base, _, _ = load_parser(os.path.join(SERV, "colab_server_base.py"))
two, _, _ = load_parser(os.path.join(SERV, "colab_server_v2.py"))
two_e4, _, _ = load_parser(os.path.join(SERV, "colab_server_e4.py"))

# ft_agent client-side fallback, copied from ft_agent.QwenRemoteClient._parse_tool_calls_from_text
# (imported rather than copied, to test the real code):
import importlib.util  # noqa: E402
spec = importlib.util.spec_from_file_location("ft_agent_src", os.path.join(REV, "stack_f9e6c60", "ft_agent.py"))
try:
    ft = importlib.util.module_from_spec(spec)
    sys.modules["ft_agent_src"] = ft  # dataclasses need the module registered
    spec.loader.exec_module(ft)
    client_reparse = lambda text: [(c.tool_name, c.arguments) for c in ft.QwenRemoteClient._parse_tool_calls_from_text(None, text)]  # noqa: E731
except Exception as exc:  # mcp/httpx not installed -> report, do not fake
    client_reparse = None
    CLIENT_ERR = repr(exc)

O, C = "<tool_call>", "</tool_call>"
CALC = '{"name": "calculator", "arguments": {"expression": "2+2"}}'
SRCH = '{"name": "web_search", "arguments": {"query": "x"}}'
NESTED = '{"name": "web_search", "arguments": {"query": "x", "filters": {"year": 2007}}}'

CASES = [
    ("well_formed_single", f"{O}\n{CALC}\n{C}"),
    ("well_formed_parallel_2", f"{O}\n{CALC}\n{C}\n{O}\n{SRCH}\n{C}"),
    ("missing_close_single", f"{O}\n{CALC}"),
    ("missing_close_then_repeated_open (motivating case)", f"{O}\n{SRCH}\n{O}\n{O}\n"),
    ("first_unclosed_second_closed", f"{O}\n{SRCH}\n{O}\n{CALC}\n{C}"),
    ("nested_arguments_closed", f"{O}\n{NESTED}\n{C}"),
    ("nested_arguments_unclosed", f"{O}\n{NESTED}"),
    ("invalid_json_closed (single quotes)", f"{O}\n{{'name': 'calculator', 'arguments': {{'expression': '2+2'}}}}\n{C}"),
    ("invalid_json_unclosed (trailing comma)", f'{O}\n{{"name": "calculator", "arguments": {{"expression": "2+2"}},}}'),
    ("no_name_field_closed", f'{O}\n{{"arguments": {{"expression": "2+2"}}}}\n{C}'),
    ("bare_json_no_tags", CALC),
    ("prose_then_closed_call", f"Let me compute that.\n{O}\n{CALC}\n{C}"),
    ("code_fenced_json_no_tags", f"```json\n{CALC}\n```"),
    ("plain_final_answer", "The answer is 4."),
    ("unclosed_name_only_no_arguments", f'{O}\n{{"name": "get_weather"}}'),
    ("unclosed_empty_arguments", f'{O}\n{{"name": "get_weather", "arguments": {{}}}}'),
    ("unclosed_arguments_first", f'{O}\n{{"arguments": {{"city": "Oslo"}}, "name": "get_weather"}}'),
    ("unclosed_then_prose", f'{O}\n{CALC}\nI will now wait for the result.'),
]


def describe(res):
    if res["tool_calls"]:
        return "calls=" + ";".join(f"{c['name']}({json.dumps(c['arguments'], sort_keys=True)})" for c in res["tool_calls"])
    return "final_answer_text"


def pipeline(server_parser, text):
    res = server_parser(text)
    if res["tool_calls"]:
        return describe(res)
    if client_reparse is None:
        return "client re-parse not testable here"
    calls = client_reparse(res["text"] or "")
    if calls:
        return "client_reparse_calls=" + ";".join(f"{n}({json.dumps(a, sort_keys=True)})" for n, a in calls)
    return "final_answer_text"


def main():
    rows = []
    for name, text in CASES:
        s, t = single(text), two(text)
        assert single_base(text) == s, f"base vs v1 single-pass parsers differ on {name}"
        assert two_e4(text) == t, f"E4 vs V2 two-pass parsers differ on {name}"
        rows.append({
            "case": name,
            "input": text.replace("\n", "\\n"),
            "single_pass_server": describe(s),
            "two_pass_server": describe(t),
            "single_pass_pipeline_with_ft_agent": pipeline(single, text),
            "two_pass_pipeline_with_ft_agent": pipeline(two, text),
        })
    with open(os.path.join(REV, "tables", "parser_behaviour.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(REV, "tables", "parser_behaviour.md"), "w", encoding="utf-8") as fh:
        fh.write("| case | single-pass server | two-pass server | single-pass + ft_agent | two-pass + ft_agent |\n|---|---|---|---|---|\n")
        for r in rows:
            fh.write(f"| {r['case']} | {r['single_pass_server']} | {r['two_pass_server']} | "
                     f"{r['single_pass_pipeline_with_ft_agent']} | {r['two_pass_pipeline_with_ft_agent']} |\n")
    for r in rows:
        print(f"{r['case'][:48]:48} | S: {r['single_pass_server'][:45]:45} | T: {r['two_pass_server'][:45]:45} | "
              f"S+c: {r['single_pass_pipeline_with_ft_agent'][:40]:40} | T+c: {r['two_pass_pipeline_with_ft_agent'][:40]}")
    if client_reparse is None:
        print("client re-parse unavailable:", CLIENT_ERR)


if __name__ == "__main__":
    main()
