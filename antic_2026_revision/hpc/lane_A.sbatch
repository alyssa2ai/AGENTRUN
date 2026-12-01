#!/usr/bin/env bash
#SBATCH --job-name=antic-laneA
#SBATCH --partition=gpu-nodes
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=14:00:00
#SBATCH --output=/home/gpuuser12/AGENTRUN_HPC/antic_2026_revision_20261201/logs/%x_%j.out
# Lane A (Experiments B, C, E): legacy-23 Base_rerun / V2_rerun (capture pass + 5 runs),
# held-out (capture pass + 3 runs); then V1_rerun / E4_client_matched if the historical V1
# adapter has been placed in ADAPTERS/V1_historical. Resumable: valid runs are skipped.
source "$HOME/AGENTRUN_HPC/antic_2026_revision_20261201/hpc/lane_common.sh"
envdump
log "laneA start job=$SLURM_JOB_ID"
matrix configs/conditions_noV1.json 1 experiments/legacy_capture_pass legacy23
log "legacy capture pass done"; backup laneA
matrix configs/conditions_noV1.json 5 experiments/legacy_matrix legacy23
log "legacy Base/V2 x5 done"; backup laneA
"$PY" analysis/repeated_analysis.py experiments/legacy_matrix --out-prefix legacy_matrix > logs/analysis_legacy.txt 2>&1 || true
matrix configs/conditions_noV1.json 1 experiments/heldout_capture_pass heldout
log "heldout capture pass done"
matrix configs/conditions_noV1.json 3 experiments/heldout_matrix heldout
log "heldout Base/V2 x3 done"; backup laneA
"$PY" heldout/score_heldout.py experiments/heldout_matrix > logs/analysis_heldout.txt 2>&1 || true
if [ -f ADAPTERS/V1_historical/adapter_model.safetensors ]; then
  log "V1 adapter present: sha256=$(sha256sum ADAPTERS/V1_historical/adapter_model.safetensors | cut -c1-16)"
  matrix configs/conditions_V1.json 1 experiments/legacy_capture_pass legacy23
  matrix configs/conditions_V1.json 5 experiments/legacy_matrix legacy23
  log "legacy V1/E4cm x5 done"; backup laneA
  matrix configs/conditions_V1.json 3 experiments/heldout_matrix heldout
  log "heldout V1/E4cm x3 done"
  "$PY" analysis/repeated_analysis.py experiments/legacy_matrix --out-prefix legacy_matrix > logs/analysis_legacy.txt 2>&1 || true
  "$PY" analysis/verify_matching.py experiments/legacy_matrix V1_rerun E4_client_matched > logs/matching_V1_E4cm.txt 2>&1 || true
  "$PY" heldout/score_heldout.py experiments/heldout_matrix > logs/analysis_heldout.txt 2>&1 || true
else
  log "V1 adapter absent: V1_rerun and E4_client_matched NOT run (upload adapter, then sbatch hpc/lane_V1.sbatch)"
fi
backup laneA
log "laneA end"
