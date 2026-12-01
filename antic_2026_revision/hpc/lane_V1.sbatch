#!/usr/bin/env bash
#SBATCH --job-name=antic-laneV1
#SBATCH --partition=gpu-nodes
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=08:00:00
#SBATCH --output=/home/gpuuser12/AGENTRUN_HPC/antic_2026_revision_20261201/logs/%x_%j.out
# Experiment A with the historical V1 adapter: V1_rerun and E4_client_matched (legacy x5, held-out x3).
# Submit only after the historical V1 adapter is in ADAPTERS/V1_historical/.
source "$HOME/AGENTRUN_HPC/antic_2026_revision_20261201/hpc/lane_common.sh"
if [ ! -f ADAPTERS/V1_historical/adapter_model.safetensors ]; then log "no V1 adapter"; exit 1; fi
envdump
log "laneV1 start; V1 sha256=$(sha256sum ADAPTERS/V1_historical/adapter_model.safetensors | cut -c1-16)"
matrix configs/conditions_V1.json 1 experiments/legacy_capture_pass legacy23
matrix configs/conditions_V1.json 5 experiments/legacy_matrix legacy23
log "legacy V1/E4cm x5 done"; backup laneV1
matrix configs/conditions_V1.json 3 experiments/heldout_matrix heldout
log "heldout V1/E4cm x3 done"
"$PY" analysis/repeated_analysis.py experiments/legacy_matrix --out-prefix legacy_matrix > logs/analysis_legacy.txt 2>&1 || true
"$PY" analysis/verify_matching.py experiments/legacy_matrix V1_rerun E4_client_matched > logs/matching_V1_E4cm.txt 2>&1 || true
"$PY" heldout/score_heldout.py experiments/heldout_matrix > logs/analysis_heldout.txt 2>&1 || true
backup laneV1
log "laneV1 end"
