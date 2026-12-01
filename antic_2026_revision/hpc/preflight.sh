#!/usr/bin/env bash
# preflight.sh -- READ-ONLY checks on the SIT HPC before any GPU job (ANTIC 2026 revision).
# Usage (login node): bash preflight.sh > preflight_$(date -u +%Y%m%dT%H%M%SZ).txt 2>&1
set -u
echo "== identity/time"; hostname; whoami; date -u
echo "== slurm"; sinfo -N 2>&1 | head -20; echo; squeue -a 2>&1 | head -40
echo "== partition"; scontrol show partition gpu-nodes 2>&1 | head -20
for n in $(sinfo -h -p gpu-nodes -N -o %N 2>/dev/null | sort -u); do echo "== node $n"; scontrol show node "$n" 2>&1 | grep -E "State|Gres|AllocTRES|CfgTRES|RealMemory|CPUAlloc"; done
echo "== gpu (nvidia-smi may fail with NVML mismatch; CUDA via torch is checked in the job)"; nvidia-smi 2>&1 | head -25
echo "== disk"; df -h "$HOME" 2>&1; du -sh "$HOME/AGENTRUN_HPC" 2>/dev/null
echo "== my processes"; ps -u "$(whoami)" -o pid,etime,cmd 2>&1 | grep -v "ps -u" | head -30
echo "== project"; cd "$HOME/AGENTRUN_HPC" 2>/dev/null && { ls -la; git -C . rev-parse --show-toplevel 2>&1; git status --short 2>&1 | head; git log --oneline -5 2>&1; git remote -v 2>&1; }
echo "== candidate adapters (V1 = 7B adapter trained on 35 trajectories)"
find "$HOME" -maxdepth 7 -name adapter_model.safetensors 2>/dev/null | while read -r f; do d=$(dirname "$f"); echo "--- $d"; sha256sum "$f"; grep -o '"base_model_name_or_path": *"[^"]*"' "$d/adapter_config.json" 2>/dev/null; ls "$d" | tr '\n' ' '; echo; [ -f "$d/trainer_state.json" ] && grep -o '"global_step": *[0-9]*' "$d/trainer_state.json"; done
echo "== training data copies"; find "$HOME" -maxdepth 6 \( -name 'training_data.jsonl' -o -name 'training_data_augmented.jsonl' \) -exec sha256sum {} \; 2>/dev/null
echo "== HF cache"; ls "$HOME/.cache/huggingface/hub" 2>&1 | head -30; ls "$HOME/.cache/huggingface/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots" 2>&1
echo "== python envs"; ls -d "$HOME"/AGENTRUN_HPC/*/environment/venv "$HOME"/AGENTRUN_HPC/*venv* 2>/dev/null
for py in "$HOME"/AGENTRUN_HPC/*/environment/venv/bin/python; do [ -x "$py" ] || continue; echo "--- $py"; "$py" - <<'PY' 2>&1
import importlib.metadata as m
for p in ["torch","transformers","peft","bitsandbytes","accelerate","trl","fastapi","uvicorn","mcp","pydantic","httpx","python-dotenv","requests","google-genai","numpy","scipy","datasets"]:
    try: print(p, m.version(p))
    except Exception: print(p, "MISSING")
PY
done
echo "== internet from login node"; timeout 8 curl -s -o /dev/null -w "pypi %{http_code}\n" https://pypi.org/simple/ 2>&1; timeout 8 curl -s -o /dev/null -w "open-meteo %{http_code}\n" "https://geocoding-api.open-meteo.com/v1/search?name=Oslo&count=1" 2>&1
echo "== done"
