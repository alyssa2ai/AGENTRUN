"""Build the blinded E0 annotation sheets.

    python scripts/e0_build_sheets.py --salt <private string> --out annotation/e0

Writes e0_sheet_A.csv, e0_sheet_B.csv (independently shuffled; no condition,
score or task-id columns) and key/e0_key.csv. Give each annotator ONLY their
own sheet plus docs/annotation_guide.md. Keep the key and the salt private
until both sheets are returned.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agentrun_v2.e0 import write_sheets  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--salt", required=True, help="private string; fixes item IDs and shuffles")
    p.add_argument("--out", type=Path, default=Path("annotation/e0"))
    args = p.parse_args(argv)
    paths = write_sheets(args.out, args.salt)
    for k, v in paths.items():
        print(f"{k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
