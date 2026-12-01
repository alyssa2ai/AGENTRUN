"""
capture_fixtures.py -- record live web_search / get_weather responses into the
cassette, through the unchanged tools.py + providers code (record mode).

ANTIC 2026 revision, Experiment C. Run on a machine with internet access and a
TAVILY_API_KEY in the environment (never written to any log or fixture).

Sources of requests to capture:
  --from-history   every web_search query / get_weather city found in the
                   committed historical result files (Base, V1, V2, E4)
  --from-misses    every request listed in fixture_misses.jsonl files under
                   the given run directories (closing the record/replay loop)
  --extra FILE     JSON list of {"tool": ..., "arg": ...}

Everything captured here is labelled provenance=live_capture_antic_revision_2026-12
with a UTC timestamp. Historical (Sept 2026) tool responses are NOT recoverable
in full: the committed results keep only a 200-character preview. Those previews
are archived separately by archive_historical_previews.py and are never served.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stack-dir", required=True)
    ap.add_argument("--cassette", required=True)
    ap.add_argument("--results-dir", default=None, help="historical results/ dir")
    ap.add_argument("--from-history", action="store_true")
    ap.add_argument("--from-misses", nargs="*", default=[])
    ap.add_argument("--extra", default=None)
    ap.add_argument("--log", required=True)
    args = ap.parse_args()

    stack = os.path.abspath(args.stack_dir)
    for a in ("cassette", "results_dir", "extra", "log"):
        if getattr(args, a):
            setattr(args, a, os.path.abspath(getattr(args, a)))
    args.from_misses = [os.path.abspath(d) for d in args.from_misses]
    sys.path.insert(0, stack)
    os.chdir(stack)
    from dotenv import load_dotenv
    load_dotenv(os.environ.get("DOTENV_PATH") or None)
    import fixture_cassette
    proxy = fixture_cassette.install(os.path.abspath(args.cassette), "record", hit_log=args.log)

    from providers.openmeteo_weather import OpenMeteoWeatherProvider
    from providers.tavily_search import TavilySearchProvider
    from tools import make_web_search_tool, make_weather_tool

    search_tool = make_web_search_tool(TavilySearchProvider())
    weather_tool = make_weather_tool(OpenMeteoWeatherProvider())

    wanted: list[tuple[str, str]] = []
    if args.from_history:
        for c in ["base", "v1", "v2", "e4", "e4_notebook_raw"]:
            p = os.path.join(args.results_dir, f"eval_results_{c}.json")
            if not os.path.exists(p):
                continue
            d = json.load(open(p, encoding="utf-8"))
            rows = d["results"] if isinstance(d, dict) and "results" in d else []
            for r in rows:
                for tc in (r.get("tool_calls") or []):
                    a = tc.get("arguments") or {}
                    if tc.get("tool_name") == "web_search" and "query" in a:
                        wanted.append(("web_search", a["query"]))
                    if tc.get("tool_name") == "get_weather" and "city" in a:
                        wanted.append(("get_weather", a["city"]))
    for d in args.from_misses:
        for p in glob.glob(os.path.join(d, "**", "fixture_misses.jsonl"), recursive=True):
            for line in open(p, encoding="utf-8"):
                k = json.loads(line)["key"]
                if "tavily" in k["url"]:
                    wanted.append(("web_search", k["json"]["query"]))
                elif "geocoding" in k["url"]:
                    wanted.append(("get_weather", k["params"]["name"]))
                elif "forecast" in k["url"]:
                    # forecast misses follow a geocode hit; re-running the city re-requests it
                    wanted.append(("geo_forecast", json.dumps(k["params"])))
    if args.extra:
        for e in json.load(open(args.extra, encoding="utf-8")):
            wanted.append((e["tool"], e["arg"]))

    seen = set()
    for tool, arg in wanted:
        if (tool, arg) in seen:
            continue
        seen.add((tool, arg))
        if tool == "web_search":
            out = search_tool.run(query=arg)
        elif tool == "get_weather":
            out = weather_tool.run(city=arg)
        else:
            params = json.loads(arg)
            proxy.get(OpenMeteoWeatherProvider.FORECAST_URL, params=params, timeout=10)
            out = "(forecast captured)"
        print(f"{tool}({arg!r}) -> {out[:120]!r}")
    print(f"captured/verified {len(seen)} requests; cassette entries: {len(proxy.cassette.entries)}")


if __name__ == "__main__":
    main()
