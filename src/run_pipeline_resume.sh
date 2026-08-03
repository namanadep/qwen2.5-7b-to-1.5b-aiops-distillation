#!/usr/bin/env bash
# Resume distillation after baselines: faster teacher gen → train → eval after → report
set -euo pipefail
export PYTHONUNBUFFERED=1
export HF_HOME=/data/huggingface_cache
export TRANSFORMERS_CACHE=/data/huggingface_cache
export HF_DATASETS_CACHE=/data/huggingface_cache
export CUDA_VISIBLE_DEVICES="${CUDA_VISIBLE_DEVICES:-0}"

ROOT=/data/aiops_distill_7b_to_1_5b
PY=/data/venv/bin/python
LOG=/data/aiops_distill_7b_to_1_5b_results/pipeline.log
cd "$ROOT"
export PYTHONPATH="$ROOT"

{
  echo "===== RESUME $(date -Is) CUDA_VISIBLE_DEVICES=$CUDA_VISIBLE_DEVICES ====="
  echo "--- generate_teacher_data (resume, limit=500, greedy 256tok) ---"
  $PY -u src/generate_teacher_data.py --resume --limit 500
  echo "--- train_student_lora ---"
  $PY -u src/train_student_lora.py
  echo "--- eval student_after ---"
  $PY -u src/evaluate_models.py --target student_after
  echo "--- measure_size ---"
  $PY -u src/measure_size.py
  echo "--- compare report ---"
  $PY -u src/compare_distill_report.py
  echo "===== DONE $(date -Is) ====="
  echo "Report: /data/aiops_distill_7b_to_1_5b_results/distillation_comprehensive_report.md"
} 2>&1 | tee -a "$LOG"
