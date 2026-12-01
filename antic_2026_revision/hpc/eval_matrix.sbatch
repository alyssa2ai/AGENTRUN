#!/usr/bin/env bash
#SBATCH --job-name=antic-eval
#SBATCH --partition=gpu-nodes
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=04:00:00
#SBATCH --output=%x_%j.out
# ANTIC 2026 revision: sequential evaluation matrix on ONE GPU (cluster policy: one AGENTRUN GPU job at a time).
# Required env (export before sbatch, or --export): REV PY BASE_MODEL CONDS RUNS EXP [RUN_OFFSET TASKS HELDOUT FIXTURE_MODE]
set -euo pipefail
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONHASHSEED=0 TOKENIZERS_PARALLELISM=false
cd "$REV"
mkdir -p "$EXP"
{
  echo "job=$SLURM_JOB_ID node=$(hostname) start=$(date -u +%FT%TZ) CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-}"
  "$PY" -c "import torch,sys;print('torch',torch.__version__,'cuda',torch.version.cuda,'gpu',torch.cuda.get_device_name(0),'free_GB',round(torch.cuda.mem_get_info()[0]/1e9,1))"
  "$PY" -m pip freeze 2>/dev/null
} > "$EXP/env_job_${SLURM_JOB_ID}.txt" 2>&1
"$PY" hpc/eval_matrix.py --conditions "$CONDS" --runs "$RUNS" --run-offset "${RUN_OFFSET:-0}" \
  --exp-dir "$EXP" --stack-dir stack_f9e6c60 --cassette frozen_tool_fixtures/cassette.jsonl \
  --fixture-mode "${FIXTURE_MODE:-replay}" --tasks "${TASKS:-legacy23}" ${HELDOUT:+--heldout-file "$HELDOUT"} \
  --base-model "$BASE_MODEL" --port $((20000 + SLURM_JOB_ID % 10000))
echo "end=$(date -u +%FT%TZ)" >> "$EXP/env_job_${SLURM_JOB_ID}.txt"
