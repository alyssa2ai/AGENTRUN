#!/usr/bin/env bash
#SBATCH --job-name=antic-smokeE
#SBATCH --partition=gpu-nodes
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=01:00:00
#SBATCH --output=/home/gpuuser12/AGENTRUN_HPC/antic_2026_revision_20261201/logs/%x_%j.out
source "$HOME/AGENTRUN_HPC/antic_2026_revision_20261201/hpc/lane_common.sh"
envdump
log "smoke eval start"
matrix configs/conditions_smoke.json 1 experiments/legacy_capture_pass legacy23
log "smoke eval end"
