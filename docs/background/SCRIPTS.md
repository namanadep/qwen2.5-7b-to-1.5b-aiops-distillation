# Scripts and reproduction guide

What each script does, in order. Paths assume this machine’s layout (`AIOPS_DATA_ROOT=/data`).

---

## Shared environment

```bash
source /data/venv/bin/activate   # or call /data/venv/bin/python directly
export HF_HOME=/data/huggingface_cache
export AIOPS_DATA_ROOT=/data
```

Install Python deps from the repo root: `pip install -r requirements.txt` (already present in `/data/venv` for the original runs).

---

## PoC A: 72B AIOps QLoRA

Working directory: `72b_aiops_ft/`

| Script | What it does |
|--------|----------------|
| `build_dataset.py` | Downloads/loads public HF datasets, cleans rows, writes 5k train + 100 test JSONL + manifest |
| `evaluate_aiops.py` | Runs holdout generation + token F1 (`--mode pre` or `post`) |
| `train_qlora_72b.py` | QLoRA training loop; writes adapter under `/data/.../checkpoints` |
| `compare_results.py` | Builds the before/after markdown scorecard from eval JSON |
| `build_before_after_100_docs.py` | Regenerates 100-prompt side-by-side markdown + JSON |
| `deploy_ollama_72b.py` | Merge adapter, export GGUF, register Ollama tags (optional, heavy) |
| `src/config.py` | Paths and hyperparameters (`AIOPS_DATA_ROOT` overridable) |

Typical order: build → pre-eval → train → post-eval → compare → (optional) deploy.

Smoke inference without Ollama:

```bash
/data/venv/bin/python scripts/inference_example.py --which 72b --prompt "..."
```

(from repo root `aiops_pocs/`)

---

## PoC B: distill 7B to 1.5B

Working directory: `QWEN_7B_DISTILLING_1.5B/`

| Script / shell | What it does |
|----------------|----------------|
| `src/prepare_data.py` | Sample distill prompts + freeze 50 eval holdout from the 72B mix |
| `src/measure_size.py` | Parameter / disk / rough speed snapshot |
| `src/evaluate_models.py` | Eval teacher or student (`--target …`, `--adapter …`) |
| `src/train_teacher_lora.py` | LoRA-tune 7B on gold AIOps (v2 teacher) |
| `src/generate_teacher_data.py` | Teacher writes answers → distill train JSONL |
| `src/train_student_lora.py` | Student LoRA on teacher answers |
| `src/compare_distill_report.py` | Aggregate markdown from eval JSON |
| `src/build_comprehensive_distill_docs.py` | Rebuild full process doc + 50-prompt side-by-sides |
| `src/run_pipeline.sh` | Early end-to-end (includes v1-style path) |
| `src/run_strengthen_v2.sh` | Canonical v2: tune teacher → gen → train student → eval |
| `src/run_strengthen_v2_resume.sh` | Resume v2 after interrupt |

Canonical adapters after a successful v2 run:

- Teacher: `.../lora_bf16_qwen2.5_7b_aiops_teacher_adapter`  
- Student: `.../lora_bf16_qwen2.5_1.5b_distill_adapter_v2`

---

## Portfolio scripts (`scripts/`)

| Script | Purpose |
|--------|---------|
| `upload_release_to_hf.py` | Upload adapters (+ optional code) to Hugging Face; token from env only |
| `inference_example.py` | Load base + local adapter and generate once |

---

## Expected wall time (order of magnitude, 2× H200)

| Step | Rough time |
|------|------------|
| 72B QLoRA 1 epoch on 5k | ~2–2.5 hours |
| 7B teacher LoRA | minutes |
| Teacher generation ~500 prompts | tens of minutes |
| 1.5B student LoRA 3 epochs on ~500 rows | minutes |
| Holdout evals | minutes each |

Disk: HF cache for 72B is large; adapters are hundreds of MB; merged BF16 / GGUF are optional and huge.
