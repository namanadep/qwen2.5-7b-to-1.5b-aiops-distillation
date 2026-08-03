# Paths

## In this repository

```text
README.md · PATHS.md · LICENSE · requirements.txt
docs/       guides, model cards, background
src/        training, evaluation, and reporting scripts
data/       frozen holdout + run manifest
results/    metrics, eval JSON, ablations, logs
```

## Not in this repository

Adapter weights are published separately on Hugging Face: [namanadep/qwen2.5-7b-to-1.5b-aiops-distillation](https://huggingface.co/namanadep/qwen2.5-7b-to-1.5b-aiops-distillation). Everything below was generated on the training machine under a data root set by `AIOPS_DATA_ROOT` (default `/data` in the scripts, overridable via environment variable):

| Path | Contents |
|---|---|
| `$AIOPS_DATA_ROOT/aiops_distill_7b_to_1_5b_checkpoints/` | Teacher and student LoRA adapters |
| `$AIOPS_DATA_ROOT/aiops_distill_7b_to_1_5b_data/` | Teacher-generated answers, distill training JSONL |
| `$AIOPS_DATA_ROOT/aiops_llm_poc_72b_data/` | Upstream AIOps prompt mix, shared with a separate 72B fine-tuning project |
| `$AIOPS_DATA_ROOT/huggingface_cache/` | Cached base model weights (`Qwen2.5-7B-Instruct`, `Qwen2.5-1.5B-Instruct`) |
