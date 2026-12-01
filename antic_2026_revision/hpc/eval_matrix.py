"""
eval_matrix.py -- run a matrix of (condition x run) evaluations on one GPU,
sequentially. ANTIC 2026 revision, Experiments A, B, D (eval), E.

For every (run, condition) pair, in interleaved order
(r1: C1 C2 C3 ..., r2: C1 C2 C3 ...), it:
  1. starts a fresh serve.py process (fresh model load, fresh CUDA context),
  2. waits for /health,
  3. runs run_condition.py (historical client + frozen MCP tools),
  4. stops the server.
Each run gets its own directory with server manifest, raw-generation log,
results.json (per task + per turn), fixture hit/miss logs, stdout/stderr.

Conditions file (JSON list): [{"name": "V1", "adapter": "/path|none",
                               "parser": "single_pass_v1"}, ...]
Resumable: a run directory that already holds a valid results.json is skipped.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request


def wait_health(url, proc, timeout=900):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if proc.poll() is not None:
            raise RuntimeError(f"server exited early with code {proc.returncode}")
        try:
            with urllib.request.urlopen(url + "/health", timeout=5) as r:
                if r.status == 200:
                    return json.loads(r.read())
        except Exception:
            time.sleep(5)
    raise TimeoutError("server did not become healthy")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--conditions", required=True)
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--run-offset", type=int, default=0)
    ap.add_argument("--exp-dir", required=True)
    ap.add_argument("--stack-dir", required=True)
    ap.add_argument("--cassette", required=True)
    ap.add_argument("--fixture-mode", default="replay", choices=["replay", "record"])
    ap.add_argument("--tasks", default="legacy23", choices=["legacy23", "heldout"])
    ap.add_argument("--heldout-file", default=None)
    ap.add_argument("--base-model", default="Qwen/Qwen2.5-7B-Instruct")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    args.cassette = os.path.abspath(args.cassette)
    args.stack_dir = os.path.abspath(args.stack_dir)
    args.exp_dir = os.path.abspath(args.exp_dir)
    if args.heldout_file:
        args.heldout_file = os.path.abspath(args.heldout_file)
    conds = json.load(open(args.conditions, encoding="utf-8"))
    os.makedirs(args.exp_dir, exist_ok=True)
    url = f"http://127.0.0.1:{args.port}"
    summary_path = os.path.join(args.exp_dir, "matrix_log.jsonl")

    for k in range(args.run_offset + 1, args.run_offset + args.runs + 1):
        for c in conds:
            run_id = f"r{k}"
            rdir = os.path.join(args.exp_dir, c["name"], run_id)
            res = os.path.join(rdir, "results.json")
            if os.path.exists(res) and json.load(open(res, encoding="utf-8")).get("valid"):
                print(f"skip {c['name']}/{run_id} (valid results exist)")
                continue
            if os.path.exists(rdir):
                # keep the failed/invalid attempt for the audit trail
                os.rename(rdir, rdir + f".attempt_{int(time.time())}")
            os.makedirs(rdir)
            seed = 1000 * k  # recorded; greedy decoding does not consume it
            srv_cmd = [sys.executable, os.path.join(here, "serve.py"),
                       "--base-model", args.base_model, "--adapter", c["adapter"],
                       "--parser", c["parser"], "--serving-dir", os.path.join(args.stack_dir, "serving"),
                       "--port", str(args.port), "--raw-log", os.path.join(rdir, "raw_generations.jsonl"),
                       "--manifest-out", os.path.join(rdir, "server_manifest.json"), "--seed", str(seed)]
            cli_cmd = [sys.executable, os.path.join(here, "run_condition.py"),
                       "--condition", c["name"], "--run-id", run_id, "--server", url,
                       "--stack-dir", args.stack_dir, "--out-dir", rdir, "--cassette", args.cassette,
                       "--fixture-mode", args.fixture_mode, "--tasks", args.tasks]
            if args.heldout_file:
                cli_cmd += ["--heldout-file", args.heldout_file]
            with open(os.path.join(rdir, "commands.json"), "w", encoding="utf-8") as fh:
                json.dump({"server": srv_cmd, "client": cli_cmd, "seed": seed}, fh, indent=2)
            t0 = time.time()
            srv_log = open(os.path.join(rdir, "server.log"), "w", encoding="utf-8")
            srv = subprocess.Popen(srv_cmd, stdout=srv_log, stderr=subprocess.STDOUT)
            status = "ok"
            try:
                health = wait_health(url, srv)
                with open(os.path.join(rdir, "client.log"), "w", encoding="utf-8") as cl:
                    rc = subprocess.call(cli_cmd, stdout=cl, stderr=subprocess.STDOUT)
                status = f"client_exit_{rc}"
            except Exception as exc:  # noqa: BLE001
                status = f"error:{type(exc).__name__}:{exc}"
                health = None
            finally:
                srv.terminate()
                try:
                    srv.wait(timeout=60)
                except subprocess.TimeoutExpired:
                    srv.kill()
                srv_log.close()
            passed = None
            if os.path.exists(res):
                d = json.load(open(res, encoding="utf-8"))
                passed, valid = d["passed"], d["valid"]
            else:
                valid = False
            rec = {"condition": c["name"], "run_id": run_id, "status": status, "passed": passed,
                   "valid": valid, "health": health, "seconds": round(time.time() - t0, 1),
                   "t_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
            with open(summary_path, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(rec) + "\n")
            print(json.dumps(rec), flush=True)


if __name__ == "__main__":
    main()
