#!/usr/bin/env bash
#SBATCH --job-name=antic-smokeT
#SBATCH --partition=gpu-nodes
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=01:00:00
#SBATCH --output=/home/gpuuser12/AGENTRUN_HPC/antic_2026_revision_20261201/logs/%x_%j.out
source "$HOME/AGENTRUN_HPC/antic_2026_revision_20261201/hpc/lane_common.sh"
log "smoke train start"
mkdir -p ADAPTERS/controlled
"$PY" hpc/train_controlled.py --data inputs/training_data.jsonl --arm D35 --seed 42 --expect-n 35 \
  --out ADAPTERS/controlled/D35_seed42 --base-model "$BASE_MODEL" > logs/train_D35_seed42.log 2>&1 \
  && log "smoke train ok: $(tail -1 logs/train_D35_seed42.log)" || log "smoke train FAILED"
