"""Scan a git repository for secrets and private identifiers, in the working tree and in history.

    python secret_scan.py --repo <path> [--rev-range A..B] [--paths p1 p2 ...] [--history] [--json out.json]

Three modes, all usable together:
  (default)     scan the files currently tracked at HEAD (or the paths given)
  --rev-range   scan every blob introduced by the commits in that range
  --history     scan every blob reachable from all refs (slow; use for the release audit)

Identifier patterns come from PHASE5_PUBLICATION/tools/redaction_identifiers.json, so this file holds no real
host name, address or account name.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import redaction

SECRETS = [
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}\b")),
    ("tavily_key", re.compile(r"\btvly-[A-Za-z0-9_\-]{10,}\b")),
    ("hf_token", re.compile(r"\bhf_[A-Za-z0-9]{30,}\b")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b")),
    ("google_key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("private_key_block", re.compile(r"-----BEGIN (RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----")),
    ("ngrok_authtoken", re.compile(r"\b[0-9A-Za-z]{20,30}_[0-9A-Za-z]{20,25}\b(?=.{0,40}ngrok)|ngrok[^\n]{0,40}authtoken[\"'\s:=]+[0-9A-Za-z_]{20,}", re.I)),
    ("ngrok_url", re.compile(r"\b[0-9a-z\-]+\.ngrok(-free)?\.(app|io|dev)\b")),
    ("bearer_literal", re.compile(r"(?i)\b(authorization|bearer)\b[\"'\s:=]+[A-Za-z0-9_\-\.]{24,}")),
    ("api_key_assignment", re.compile(r"(?i)\b(api[_\-]?key|access[_\-]?token|secret[_\-]?key)\b\s*[:=]\s*[\"']?[A-Za-z0-9_\-]{16,}")),
    ("private_ip", re.compile(r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b")),
]

# Documented false positives: the pattern fires on text that is not a secret.
ALLOW = [
    re.compile(r"api[_\-]?key\s*[:=]\s*[\"']?(YOUR|<|\$\{|xxx|REDACTED|example)", re.I),
    re.compile(r"sk-[A-Za-z0-9]*(example|xxxx|placeholder)", re.I),
]

TEXT_EXT = {".py", ".md", ".txt", ".json", ".jsonl", ".sh", ".sbatch", ".yml", ".yaml", ".tex", ".bib",
            ".cfg", ".toml", ".ini", ".ipynb", ".csv", ".dat", ".bst", ".sty", ".out", ".err", ".log", ""}


def git(repo, *args, binary=False):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if r.returncode != 0:
        return b"" if binary else ""
    return r.stdout if binary else r.stdout.decode("utf-8", "replace")


def scan_text(text, where, idpat, findings):
    for name, pat in SECRETS:
        for m in pat.finditer(text):
            s = m.group(0)
            line_start = text.rfind("\n", 0, m.start()) + 1
            line = text[line_start:text.find("\n", m.end()) if text.find("\n", m.end()) > 0 else len(text)]
            if any(a.search(line) for a in ALLOW):
                continue
            findings.append({"kind": name, "where": where,
                             "match": s[:12] + "..." if len(s) > 14 else s,
                             "line": line.strip()[:160]})
    if idpat is not None:
        for m in idpat.finditer(text):
            findings.append({"kind": "cluster_identifier", "where": where, "match": m.group(0), "line": ""})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--rev-range")
    ap.add_argument("--paths", nargs="*")
    ap.add_argument("--history", action="store_true")
    ap.add_argument("--no-identifiers", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args()
    repo = Path(a.repo).resolve()
    idpat = None if a.no_identifiers else redaction.load(required=False)[1]

    findings: list[dict] = []
    scanned = 0

    if a.rev_range or a.history:
        if a.history:
            revs = ["--all"]
        else:
            revs = [a.rev_range]
        out = git(repo, "rev-list", "--objects", *revs)
        seen = set()
        for line in out.splitlines():
            parts = line.split(" ", 1)
            if len(parts) != 2:
                continue
            sha, path = parts
            if sha in seen:
                continue
            seen.add(sha)
            ext = Path(path).suffix.lower()
            if ext not in TEXT_EXT:
                continue
            blob = git(repo, "cat-file", "-p", sha, binary=True)
            if len(blob) > 4_000_000 or b"\0" in blob[:2048]:
                continue
            scanned += 1
            scan_text(blob.decode("utf-8", "replace"), f"history:{path}", idpat, findings)
    else:
        files = a.paths or git(repo, "ls-files").splitlines()
        for rel in files:
            p = repo / rel
            if not p.is_file() or p.suffix.lower() not in TEXT_EXT:
                continue
            try:
                t = p.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            scanned += 1
            scan_text(t, rel, idpat, findings)

    by_kind: dict[str, int] = {}
    for f in findings:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1
    print(f"scanned {scanned} text blobs; {len(findings)} finding(s)")
    for k, n in sorted(by_kind.items(), key=lambda x: -x[1]):
        print(f"  {k}: {n}")
    for f in findings[:25]:
        print(f"    [{f['kind']}] {f['where']}  {f['match']}")
    if len(findings) > 25:
        print(f"    ... {len(findings) - 25} more")
    if a.json:
        Path(a.json).write_text(json.dumps({"scanned": scanned, "by_kind": by_kind, "findings": findings},
                                           indent=1), encoding="utf-8")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
