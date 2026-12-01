"""
mcp_server_frozen.py -- runs the UNCHANGED mcp_server.py (commit f9e6c60) with the
live HTTP layer of its two providers replaced by a recorded cassette.

ANTIC 2026 revision, Experiment C. Tool names, docstrings, input schemas, tool
code and result formatting are those of mcp_server.py/tools.py, because that
file is executed as-is (runpy). Only `requests` inside providers/ is swapped.

Env:
  FIXTURE_CASSETTE   path to cassette.jsonl (required)
  FIXTURE_MODE       replay (default) | record
  FIXTURE_HIT_LOG    optional JSONL log of hits/recordings
  FIXTURE_MISS_LOG   optional JSONL log of misses (replay mode)
"""

import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.chdir(HERE)

import fixture_cassette  # noqa: E402

if os.environ.get("FIXTURE_MODE", "replay") == "replay":
    # The Tavily provider refuses to start without a key; in replay mode the key
    # is never sent anywhere, so a placeholder is enough.
    os.environ.setdefault("TAVILY_API_KEY", "REPLAY_MODE_NO_KEY")

fixture_cassette.install(
    os.environ["FIXTURE_CASSETTE"],
    os.environ.get("FIXTURE_MODE", "replay"),
    os.environ.get("FIXTURE_HIT_LOG"),
    os.environ.get("FIXTURE_MISS_LOG"),
)

runpy.run_path(os.path.join(HERE, "mcp_server.py"), run_name="__main__")
