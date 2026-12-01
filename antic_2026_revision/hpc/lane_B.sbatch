#!/usr/bin/env bash
#SBATCH --job-name=antic-laneB
#SBATCH --partition=gpu-nodes
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=16:00:00
#SBATCH --output=/home/gpuuser12/AGENTRUN_HPC/antic_2026_revision_20261201/logs/%x_%j.out
# Lane B (Experiment D): train D35 / D46 x seeds 42, 1, 2 under one recipe, then evaluate every
# adapter on legacy-23 (capture pass + 3 runs, two-pass server parser), plus a parser-isolation
# pair on D35_seed42 (single-pass vs two-pass, same client). Resumable.
source "$HOME/AGENTRUN_HPC/antic_2026_revision_20261201/hpc/lane_common.sh"
envdump
log "laneB start job=$SLURM_JOB_ID"
OUT=$REV/ADAPTERS/controlled
mkdir -p "$OUT"
for seed in 42 1 2; do
  for arm in D35 D46; do
    d="$OUT/${arm}_seed${seed}"
    if [ -f "$d/train_manifest.json" ]; then log "skip train $arm seed=$seed"; continue; fi
    if [ "$arm" = D35 ]; then data=inputs/training_data.jsonl; n=35; else data=inputs/training_data_augmented.jsonl; n=46; fi
    log "train $arm seed=$seed"
    if "$PY" hpc/train_controlled.py --data "$data" --arm "$arm" --seed "$seed" --expect-n "$n" \
         --out "$d" --base-model "$BASE_MODEL" > "logs/train_${arm}_seed${seed}.log" 2>&1; then
      log "trained $arm seed=$seed: $(tail -1 logs/train_${arm}_seed${seed}.log)"
    else
      log "TRAIN FAILED $arm seed=$seed (see logs/train_${arm}_seed${seed}.log)"
    fi
  done
done
backup laneB
"$PY" hpc/make_controlled_configs.py "$OUT"
matrix configs/conditions_controlled.json 1 experiments/controlled_capture_pass legacy23
log "controlled capture pass done"
matrix configs/conditions_controlled.json 3 experiments/controlled_matrix legacy23
log "controlled x3 done"; backup laneB
"$PY" analysis/repeated_analysis.py experiments/controlled_matrix --out-prefix controlled_matrix \
  --pairs D35_seed42:D46_seed42,D35_seed1:D46_seed1,D35_seed2:D46_seed2 > logs/analysis_controlled.txt 2>&1 || true
matrix configs/conditions_parser_isolation.json 3 experiments/parser_isolation legacy23
log "parser isolation x3 done"
"$PY" analysis/repeated_analysis.py experiments/parser_isolation --out-prefix parser_isolation > logs/analysis_parser_isolation.txt 2>&1 || true
backup laneB
log "laneB end"
