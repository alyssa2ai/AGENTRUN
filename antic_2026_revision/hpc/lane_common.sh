# sourced by lane_*.sbatch -- shared settings (ANTIC 2026 revision)
set -euo pipefail
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONHASHSEED=0 TOKENIZERS_PARALLELISM=false
REV=$HOME/AGENTRUN_HPC/antic_2026_revision_20261201
PY=$REV/venv/bin/python
BASE_MODEL=$HOME/.cache/huggingface/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28
cd "$REV"
# Tavily key for record-on-first-use (file is chmod 600; the key is never logged and is
# stripped from fixture keys by fixture_cassette.request_key).
if [ -f secrets/tavily.env ]; then set -a; . secrets/tavily.env; set +a; fi
PORT=$((20000 + SLURM_JOB_ID % 10000))
STATUS=$REV/logs/status_${SLURM_JOB_NAME}.txt
mkdir -p logs experiments backups

log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$STATUS"; }

envdump() {
  {
    echo "job=$SLURM_JOB_ID name=$SLURM_JOB_NAME node=$(hostname) start=$(date -u +%FT%TZ)"
    "$PY" -c "import torch;print('torch',torch.__version__,'cuda',torch.version.cuda,'gpu',torch.cuda.get_device_name(0),'free_GB',round(torch.cuda.mem_get_info()[0]/1e9,1))" 2>&1 | grep -v Warn
    "$PY" -c "import importlib.metadata as m;[print(d.metadata['Name'],d.version) for d in sorted(m.distributions(),key=lambda d:d.metadata['Name'].lower())]"
  } > "logs/env_${SLURM_JOB_NAME}_${SLURM_JOB_ID}.txt" 2>&1
}

# matrix <conds.json> <runs> <exp_dir> <legacy23|heldout>
matrix() {
  local extra=""
  if [ "$4" = heldout ]; then extra="--heldout-file heldout/tasks_heldout.py"; fi
  "$PY" hpc/eval_matrix.py --conditions "$1" --runs "$2" --exp-dir "$3" \
    --stack-dir stack_f9e6c60 --cassette frozen_tool_fixtures/cassette.jsonl --fixture-mode record \
    --tasks "$4" $extra --base-model "$BASE_MODEL" --port "$PORT" || log "matrix $3 returned non-zero"
}

# backup <label>: tarball of results on the HPC, keep the newest 3 per label
backup() {
  tar -czf "backups/${1}_$(date -u +%Y%m%dT%H%M%SZ).tar.gz" --exclude='*.lock' \
    experiments frozen_tool_fixtures logs tables configs 2>/dev/null || true
  ls -1t backups/${1}_*.tar.gz 2>/dev/null | tail -n +4 | xargs -r rm -f
}
