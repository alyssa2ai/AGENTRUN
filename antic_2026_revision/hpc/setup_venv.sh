#!/usr/bin/env bash
# setup_venv.sh -- revision venv on the login node (has internet). Does NOT modify the 20261111 campaign venv.
# The campaign venv's site-packages (torch 2.15 with working CUDA, transformers, peft, accelerate, numpy)
# are appended via a .pth file; packages installed here take precedence.
set -euo pipefail
D=~/AGENTRUN_HPC/antic_2026_revision_20261201
OLD=~/AGENTRUN_HPC/20261111/environment/venv
python3 -m venv "$D/venv"
SP=$("$D/venv/bin/python" -c "import site;print(site.getsitepackages()[0])")
OLDSP=$("$OLD/bin/python" -c "import site;print(site.getsitepackages()[0])")
echo "$OLDSP" > "$SP/zz_campaign_venv.pth"
"$D/venv/bin/python" -m pip install -q --upgrade pip
"$D/venv/bin/python" -m pip install -q "mcp==1.9.4" "pydantic==2.11.7" bitsandbytes fastapi uvicorn httpx python-dotenv google-genai
"$D/venv/bin/python" - <<'PY'
import importlib.metadata as m, sys
print(sys.version)
for p in ["torch","transformers","peft","bitsandbytes","accelerate","fastapi","uvicorn","mcp","pydantic","pydantic-settings","httpx","python-dotenv","requests","google-genai","numpy"]:
    try: print(p, m.version(p))
    except Exception as e: print(p, "MISSING")
import mcp.server.fastmcp, fastapi, uvicorn, httpx, dotenv, google.genai, bitsandbytes, peft, transformers, torch
print("imports ok; torch cuda build", torch.version.cuda)
PY
