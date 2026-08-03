# Glossary (plain language)

Terms used throughout this portfolio. Skim once; come back when a report feels opaque.

---

## Models & training methods

### Base model / Instruct model
A pretrained language model already tuned to follow chat instructions (here: **Qwen2.5-*-Instruct**). We do **not** train from scratch; we specialize an existing chat model.

### Fine-tuning (SFT)
**Supervised fine-tuning:** show many `(prompt → desired answer)` pairs and update (or partially update) the model so it produces similar answers.

### LoRA (Low-Rank Adaptation)
Instead of updating all billions of weights, attach small trainable **adapter** matrices. After training you keep a small adapter file and still need the original base model to run inference.

**Why we use it:** cheap to train and to publish (adapter ≪ full model).

### QLoRA
LoRA on top of a **4-bit quantized** base model. Lets a 72B model be fine-tuned with far less GPU memory than full BF16 training.

### Adapter / PEFT checkpoint
The small files (`adapter_model.safetensors` + config) produced by LoRA/QLoRA. This is what we upload to Hugging Face, not the full 72B weights.

### Teacher / student (distillation)
- **Teacher:** larger (or stronger) model that produces training targets.  
- **Student:** smaller model trained to imitate those targets.  

In this PoC the teacher is a **7B AIOps-tuned** model; the student is **1.5B**.

### Offline response distillation
Teacher writes full answer text for each prompt; student does ordinary SFT on those texts.  
We did **not** use logit-level KL distillation (which needs teacher and student loaded together and matching tokenizers carefully). Response distillation was chosen for simplicity and demo clarity.

### Ablation
A controlled experiment that removes one design choice to see if it mattered.  
Here: distilling from an **untuned** 7B teacher (v1) vs an **AIOps-tuned** teacher (v2). v1 barely helped; v2 helped a lot.

---

## Data & evaluation

### Holdout / test set
Examples **never** used for training (or for teacher generation in the distill PoC). Used only to measure generalization.

### Gold / reference answer
The `assistant` field in the dataset: the "desired" answer we compare against. Quality varies by upstream dataset (some are short tool stubs; some are longer RCA write-ups).

### Token F1 (our primary metric)
A simple **word-overlap** score between model output and gold:

1. Lowercase text; keep tokens matching `[a-z0-9_\-\.]{3,}` (length ≥ 3).  
2. Compute precision / recall / F1 over those token **sets**.  

It rewards answers that use similar keywords to the gold. It does **not** measure factual correctness, safety, or human preference directly. See [METRICS_AND_EVALUATION.md](METRICS_AND_EVALUATION.md).

### Structured ops rate
Heuristic: fraction of answers that mention words like `root cause`, `remediation`, `resolution`, or `fix`. Useful as a rough style signal; easy to game; secondary to F1 here.

### Seed
Random seed (`42`) for sampling and shuffles so dataset construction is reproducible.

---

## Hardware & packaging

### H200 / VRAM
GPU memory. QLoRA on 72B peaked around 20-32 GB per GPU in our run, feasible because of the 4-bit base plus LoRA.

### GGUF / Ollama
Quantized formats for local chat serving. Optional deployment path for the 72B merge; **not** required to understand the training results.

### Model card
The README on a Hugging Face model repo: intended use, training data, metrics, limitations.
