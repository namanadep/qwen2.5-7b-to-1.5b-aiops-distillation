#!/usr/bin/env bash
# Strengthen distillation: AIOps-tune 7B teacher → regenerate → re-distill 1.5B → report
set -euo pipefail
export PYTHONUNBUFFERED=1
export HF_HOME=/data/huggingface_cache
export TRANSFORMERS_CACHE=/data/huggingface_cache
export HF_DATASETS_CACHE=/data/huggingface_cache
# Both GPUs free after 72B eval
export CUDA_VISIBLE_DEVICES="${CUDA_VISIBLE_DEVICES:-0,1}"

ROOT=/data/aiops_distill_7b_to_1_5b
DATA=/data/aiops_distill_7b_to_1_5b_data
CKPT=/data/aiops_distill_7b_to_1_5b_checkpoints
RES=/data/aiops_distill_7b_to_1_5b_results
PY=/data/venv/bin/python
LOG=$RES/pipeline_v2.log
TEACHER_ADAPTER=$CKPT/lora_bf16_qwen2.5_7b_aiops_teacher_adapter
STUDENT_ADAPTER=$CKPT/lora_bf16_qwen2.5_1.5b_distill_adapter_v2
cd "$ROOT"
export PYTHONPATH="$ROOT"

# Preserve v1 artifacts
cp -n $RES/eval_teacher_7b.json $RES/eval_teacher_7b_base_v1.json 2>/dev/null || true
cp -n $RES/eval_student_1.5b_after.json $RES/eval_student_1.5b_after_v1.json 2>/dev/null || true
cp -n $RES/distillation_comprehensive_report.md $RES/distillation_report_v1_base_teacher.md 2>/dev/null || true

{
  echo "===== V2 START $(date -Is) ====="
  echo "--- train_teacher_lora ---"
  $PY -u src/train_teacher_lora.py

  echo "--- eval tuned teacher ---"
  $PY -u src/evaluate_models.py --target teacher \
    --adapter "$TEACHER_ADAPTER" \
    --output "$RES/eval_teacher_7b_tuned.json" \
    --label teacher_7b_aiops_tuned

  echo "--- generate teacher data (tuned, fresh 500) ---"
  $PY -u src/generate_teacher_data.py --limit 500 \
    --adapter "$TEACHER_ADAPTER" \
    --out "$DATA/teacher_generations_v2.jsonl" \
    --train-out "$DATA/distill_train_v2.jsonl"

  echo "--- train student on v2 distill corpus ---"
  $PY -u src/train_student_lora.py \
    --train-jsonl "$DATA/distill_train_v2.jsonl" \
    --adapter-dir "$STUDENT_ADAPTER" \
    --metrics-file "$RES/train_student_metrics_v2.json" \
    --tmp-dir "$CKPT/tmp_student_lora_v2" \
    --epochs 3

  echo "--- eval student after v2 ---"
  $PY -u src/evaluate_models.py --target student_after \
    --adapter "$STUDENT_ADAPTER" \
    --output "$RES/eval_student_1.5b_after.json" \
    --label student_1.5b_after_distill_v2

  echo "--- measure size ---"
  $PY -u src/measure_size.py

  echo "--- compare report (uses latest after + teacher tuned if present) ---"
  # Point compare at tuned teacher for the main scorecard
  cp "$RES/eval_teacher_7b_tuned.json" "$RES/eval_teacher_7b.json"
  $PY -u src/compare_distill_report.py

  # Append v1 vs v2 note
  $PY -u - <<'PY'
from pathlib import Path
import json
res = Path("/data/aiops_distill_7b_to_1_5b_results")
report = res / "distillation_comprehensive_report.md"
v1 = json.loads((res / "eval_student_1.5b_after_v1.json").read_text())
v2 = json.loads((res / "eval_student_1.5b_after.json").read_text())
tb = json.loads((res / "eval_teacher_7b_base_v1.json").read_text())
tt = json.loads((res / "eval_teacher_7b_tuned.json").read_text())
before = json.loads((res / "eval_student_1.5b_before.json").read_text())
extra = f"""

## Appendix: v1 (base teacher) vs v2 (AIOps-tuned teacher)

| Model | Mean token F1 | Recall | Structured rate |
|---|---:|---:|---:|
| Student 1.5B before | {before['mean_token_f1']} | {before['mean_token_recall']} | {before['structured_ops_rate']} |
| Teacher 7B base (v1) | {tb['mean_token_f1']} | {tb['mean_token_recall']} | {tb['structured_ops_rate']} |
| Student after distill v1 (base teacher) | {v1['mean_token_f1']} | {v1['mean_token_recall']} | {v1['structured_ops_rate']} |
| Teacher 7B AIOps-tuned (v2) | {tt['mean_token_f1']} | {tt['mean_token_recall']} | {tt['structured_ops_rate']} |
| Student after distill v2 (tuned teacher) | {v2['mean_token_f1']} | {v2['mean_token_recall']} | {v2['structured_ops_rate']} |

v1 used an untuned 7B teacher (weak AIOps signal). v2 first LoRA-tunes the 7B teacher on gold AIOps answers, then distills those teacher outputs into 1.5B.
"""
report.write_text(report.read_text(encoding="utf-8") + extra, encoding="utf-8")
print("Appended v1 vs v2 appendix")
PY

  echo "===== V2 DONE $(date -Is) ====="
  echo "Report: $RES/distillation_comprehensive_report.md"
} 2>&1 | tee "$LOG"
