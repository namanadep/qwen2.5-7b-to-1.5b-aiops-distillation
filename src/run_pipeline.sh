#!/usr/bin/env bash
# Full 7B→1.5B distillation pipeline. Prefer a single GPU so 72B post-eval can share the box.
set -euo pipefail
export PYTHONUNBUFFERED=1
export HF_HOME=/data/huggingface_cache
export TRANSFORMERS_CACHE=/data/huggingface_cache
export HF_DATASETS_CACHE=/data/huggingface_cache
# Use GPU 0 only — leaves headroom on GPU1 for concurrent 72B eval
export CUDA_VISIBLE_DEVICES="${CUDA_VISIBLE_DEVICES:-0}"

ROOT=/data/aiops_distill_7b_to_1_5b
PY=/data/venv/bin/python
LOG=/data/aiops_distill_7b_to_1_5b_results/pipeline.log
cd "$ROOT"
export PYTHONPATH="$ROOT"

mkdir -p /data/aiops_distill_7b_to_1_5b_results

{
  echo "===== START $(date -Is) CUDA_VISIBLE_DEVICES=$CUDA_VISIBLE_DEVICES ====="
  echo "--- prepare_data ---"
  $PY -u src/prepare_data.py
  echo "--- measure_size ---"
  $PY -u src/measure_size.py
  echo "--- eval student_before ---"
  $PY -u src/evaluate_models.py --target student_before
  echo "--- eval teacher ---"
  $PY -u src/evaluate_models.py --target teacher
  echo "--- generate_teacher_data ---"
  $PY -u src/generate_teacher_data.py
  echo "--- train_student_lora ---"
  $PY -u src/train_student_lora.py
  echo "--- eval student_after ---"
  $PY -u src/evaluate_models.py --target student_after
  echo "--- remasure size (adapter) ---"
  $PY -u src/measure_size.py
  echo "--- compare report ---"
  $PY -u src/compare_distill_report.py
  echo "===== DONE $(date -Is) ====="
  echo "Report: /data/aiops_distill_7b_to_1_5b_results/distillation_comprehensive_report.md"
} 2>&1 | tee -a "$LOG"
