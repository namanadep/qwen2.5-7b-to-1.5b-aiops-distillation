# AIOps Knowledge Distillation: Qwen2.5-7B Teacher to Qwen2.5-1.5B Student

Trains a 1.5B model to imitate a fine-tuned 7B model on AIOps incident-response tasks (root-cause analysis, remediation steps, tool recommendations), then measures how much of the 7B model's quality survives the compression.

Adapter weights: [namanadep/qwen2.5-7b-to-1.5b-aiops-distillation](https://huggingface.co/namanadep/qwen2.5-7b-to-1.5b-aiops-distillation) on Hugging Face.

## Result

| Stage | Mean token F1 (50-prompt holdout) |
|---|---|
| Student (1.5B), before any distillation | 0.126 |
| Student distilled from an **untuned** 7B teacher | 0.127 (no real change) |
| Teacher (7B), after AIOps fine-tuning | 0.448 |
| Student distilled from the **tuned** 7B teacher | **0.343** |

Distilling from an untuned teacher barely moved the student. Distilling from a domain-tuned teacher closed 67.3% of the gap between the untuned student (0.126) and the tuned teacher (0.448), while the student stayed under 5x smaller in parameters (7.616B vs 1.544B) and its adapter added about 81 MB on top of the base weights.

On the 50 holdout prompts, the distilled student improved over its own baseline on 35 (70%), and matched or beat the teacher outright on 18 (36%). Full per-prompt breakdown: [`results/eval/TEACHER_STUDENT_PRE_POST_COMPARISON.md`](results/eval/TEACHER_STUDENT_PRE_POST_COMPARISON.md).

Two numbers work against the student rather than for it: eval-time inference speed dropped from 48.4 tok/s (baseline) to 16.47 tok/s (distilled), because the distilled model now writes longer, more structured answers instead of short generic ones. Read [`docs/background/LIMITATIONS_AND_HONESTY.md`](docs/background/LIMITATIONS_AND_HONESTY.md) before citing any number here; it lists what this project does and does not claim.

## Method

Offline response distillation, not logit-level KL distillation:

1. Fine-tune the 7B teacher on 994 gold AIOps examples (LoRA, BF16).
2. Have the tuned teacher generate answers for ~500 prompts (greedy decoding, 256 max new tokens).
3. Train the 1.5B student by supervised fine-tuning on those teacher-generated answers (LoRA, BF16, 3 epochs, 499 rows after filtering).
4. Evaluate teacher, student-before, and student-after on the same frozen 50-prompt holdout, never seen during teacher generation or student training.

Full write-up with hyperparameters and the ablation that motivated fine-tuning the teacher first: [`docs/DISTILLATION_FULL_PROCESS_AND_COMPARISON.md`](docs/DISTILLATION_FULL_PROCESS_AND_COMPARISON.md).

## Metric

Mean token F1 against a gold reference answer: lowercase, keep tokens matching `[a-z0-9_\-\.]{3,}`, then compute set-overlap precision/recall/F1. It rewards matching the dataset's answer style (including cases where the gold answer is a short tool-call stub), not factual correctness or human preference. Details: [`docs/background/METRICS_AND_EVALUATION.md`](docs/background/METRICS_AND_EVALUATION.md).

## Dataset

A ~5,100-example mix of public AIOps and incident-response datasets (`camel-ai/aiops`, `cdreetz/on-call-agent-grpo-dataset`, MCP-1st-Birthday `smoltrace-*`, `kshitijthakkar/loggenix-stage4-sft-dataset`, and others), assembled for a separate 72B fine-tuning project and reused here as a prompt source. This project draws 1,000 prompts from the 5,000-row train split for teacher generation, and uses the first 50 of the 100-row test split as a frozen holdout. Composition and known data-quality issues (short gold labels, some off-topic rows from the broader SFT dumps): [`docs/background/DATASET.md`](docs/background/DATASET.md).

## Hardware

2x NVIDIA H200 NVL (~141 GB each). Teacher fine-tuning: 994 examples, 2.05 min, training loss 1.330. Student fine-tuning (v2): 499 examples, 3 epochs, 1.37 min, training loss 1.181, peak VRAM 14.18 GB (GPU 0) / 10.91 GB (GPU 1).

## Repository layout

```
docs/
├── START_HERE.md                                reading order
├── DISTILLATION_FULL_PROCESS_AND_COMPARISON.md   full method, hyperparameters, ablation, scoreboard
├── MODEL_CARD_TEACHER.md                         teacher adapter card
├── MODEL_CARD_STUDENT.md                         student adapter card
├── comparisons/                                  pointer to the full 50-prompt comparison
└── background/
    ├── GLOSSARY.md                    LoRA, distillation, ablation, token F1, defined plainly
    ├── DATASET.md                     source composition and known issues
    ├── METRICS_AND_EVALUATION.md      exact scoring formula and its biases
    ├── SCRIPTS.md                     what each script does, in run order
    └── LIMITATIONS_AND_HONESTY.md     claims made, claims not made, threats to validity
src/
├── config.py                       paths and hyperparameters
├── prepare_data.py                 samples distill prompts, freezes the 50-prompt holdout
├── train_teacher_lora.py           fine-tunes the 7B teacher on gold AIOps answers
├── generate_teacher_data.py        teacher writes answers for the distill training set
├── train_student_lora.py           fine-tunes the 1.5B student on teacher answers
├── evaluate_models.py              runs the holdout eval for teacher or student
├── measure_size.py                 parameter count, disk size, adapter size
├── compare_distill_report.py       builds the before/after markdown report from eval JSON
├── build_comprehensive_distill_docs.py   rebuilds the full process doc and 50-prompt comparison
├── inference_example.py            load base model + adapter, generate one response
├── upload_to_hf.py                 push adapters to Hugging Face
└── run_strengthen_v2.sh            canonical run: tune teacher -> generate -> train student -> evaluate
data/
├── eval_holdout_50.jsonl           the frozen holdout, never used in training
└── distill_manifest.json           run metadata (prompt counts, seeds, generation settings)
results/
├── eval/            teacher and student eval JSON, plus the full 50-prompt comparison doc
├── ablations/       v1 evals (distillation from the untuned teacher)
├── metrics/         model size and training metrics JSON
└── logs/            training and generation logs
```

## Reproducing

```bash
export AIOPS_DATA_ROOT=/data   # or any writable path
pip install -r requirements.txt

python src/prepare_data.py
python src/train_teacher_lora.py
python src/generate_teacher_data.py
python src/train_student_lora.py
python src/evaluate_models.py --target teacher --adapter <teacher adapter path>
python src/evaluate_models.py --target student_before
python src/evaluate_models.py --target student_after --adapter <student adapter path>
python src/compare_distill_report.py
```

`src/run_strengthen_v2.sh` runs the canonical teacher-tune -> generate -> student-train -> evaluate sequence in one script. Command-by-command reference: [`docs/background/SCRIPTS.md`](docs/background/SCRIPTS.md).

## License

Apache 2.0 for the code and documentation in this repository. The base Qwen2.5 models and the upstream datasets keep their own licenses; see [`LICENSE`](LICENSE).
