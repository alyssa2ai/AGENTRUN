#!/usr/bin/env bash
#SBATCH --job-name=antic-train
#SBATCH --partition=gpu-nodes
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=03:00:00
#SBATCH --output=%x_%j.out
# ANTIC 2026 revision, Experiment D: matched-recipe training, D35 and D46, seeds in $SEEDS, sequential on ONE GPU.
# Required env: REV PY BASE_MODEL OUTROOT [SEEDS]
set -euo pipefail
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONHASHSEED=0 TOKENIZERS_PARALLELISM=false
cd "$REV"
mkdir -p "$OUTROOT"
"$PY" -m pip freeze > "$OUTROOT/env_job_${SLURM_JOB_ID}.txt" 2>&1 || true
for seed in ${SEEDS:-42 1 2}; do
  for arm in D35 D46; do
    out="$OUTROOT/${arm}_seed${seed}"
    if [ -f "$out/train_manifest.json" ]; then echo "skip $out"; continue; fi
    if [ "$arm" = D35 ]; then data=inputs/training_data.jsonl; n=35; else data=inputs/training_data_augmented.jsonl; n=46; fi
    echo "== $arm seed=$seed start $(date -u +%FT%TZ)"
    "$PY" hpc/train_controlled.py --data "$data" --arm "$arm" --seed "$seed" --expect-n "$n" \
        --out "$out" --base-model "$BASE_MODEL" > "$OUTROOT/${arm}_seed${seed}.log" 2>&1 \
      || echo "FAILED $arm seed=$seed (see log)"
    tail -1 "$OUTROOT/${arm}_seed${seed}.log"
  done
done
