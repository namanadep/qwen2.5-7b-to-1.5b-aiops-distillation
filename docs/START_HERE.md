# Start here

This project reuses the same public AIOps prompt mix as a separate 72B fine-tuning project, but the training, teacher, student, and results here are self-contained to this repository.

## 10 minutes

1. [DISTILLATION_FULL_PROCESS_AND_COMPARISON.md](DISTILLATION_FULL_PROCESS_AND_COMPARISON.md), section 0
2. [background/LIMITATIONS_AND_HONESTY.md](background/LIMITATIONS_AND_HONESTY.md)

## 45 minutes

1. [background/GLOSSARY.md](background/GLOSSARY.md)
2. [background/DATASET.md](background/DATASET.md)
3. [background/METRICS_AND_EVALUATION.md](background/METRICS_AND_EVALUATION.md)
4. The full guide, plus the [50-prompt comparison](../results/eval/TEACHER_STUDENT_PRE_POST_COMPARISON.md)

## Reproduce or upload

- Script-by-script reference: [background/SCRIPTS.md](background/SCRIPTS.md), `../src/`
- Paths: [../PATHS.md](../PATHS.md)
- Upload adapters to Hugging Face: `python src/upload_to_hf.py --dry-run`
