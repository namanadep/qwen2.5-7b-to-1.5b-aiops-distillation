# AIOps Distillation: Full Process and 50-Prompt Comparative Study

Generated 2026-08-01.

Shared concepts referenced below: [START_HERE.md](START_HERE.md), [background/GLOSSARY.md](background/GLOSSARY.md), [background/METRICS_AND_EVALUATION.md](background/METRICS_AND_EVALUATION.md), [background/DATASET.md](background/DATASET.md), [background/LIMITATIONS_AND_HONESTY.md](background/LIMITATIONS_AND_HONESTY.md)

**Side-by-side answers for every holdout prompt:** [TEACHER_VS_STUDENT_50_PROMPTS.md](../results/eval/TEACHER_STUDENT_PRE_POST_COMPARISON.md)

---

## 0. Plain-English summary (read this first)

### What problem are we solving?

A strong AIOps assistant that runs on a **7B** model still costs more memory and money than a **1.5B** model. Distillation asks: *can the small model learn to answer more like the strong one?*

### What did we do?

1. Take public AIOps prompts (same family as the 72B PoC).  
2. Fine-tune a **7B teacher** on gold AIOps answers (so the teacher is actually good at this domain).  
3. Ask that teacher to write answers for ~500 prompts.  
4. Train a **1.5B student** to imitate those answers (LoRA).  
5. Score **before / teacher / after** on the **same 50 held-out** prompts.

### What happened?

| Stage | Mean token F1 (50 holdout) |
|-------|---------------------------:|
| Student 1.5B before any distill | 0.126 |
| After distill from **untuned** 7B (v1 ablation) | ~0.127 (almost no change) |
| AIOps-tuned 7B teacher | 0.448 |
| After distill from **tuned** teacher (v2, final) | **0.343** |

A weak teacher produces a weak distillation. A strong teacher lets the student close about 67% of the gap toward it, while staying about 5x smaller in parameters.

### What this is *not*

Not logit/KL distillation, not a claim that 1.5B replaces 7B in production, not a claim that F1 equals human preference. Details in [background/LIMITATIONS_AND_HONESTY.md](background/LIMITATIONS_AND_HONESTY.md).

---

## 1. Purpose

This document describes the **end-to-end distillation PoC** that transferred AIOps behavior from a larger **teacher** model into a smaller **student** model, then compares them on the **same 50 frozen holdout prompts**.

**Claim evaluated:** A ~1.5B student can absorb a meaningful fraction of a ~7.6B AIOps-tuned teacher’s quality while remaining much smaller.

## 2. Models under test

| Role | Model | Notes |
|------|--------|-------|
| Teacher (final) | `Qwen/Qwen2.5-7B-Instruct` + AIOps LoRA | Adapter: `/data/aiops_distill_7b_to_1_5b_checkpoints/lora_bf16_qwen2.5_7b_aiops_teacher_adapter` |
| Student before | `Qwen/Qwen2.5-1.5B-Instruct` | Untuned Instruct baseline |
| Student after (v2) | `Qwen/Qwen2.5-1.5B-Instruct` + distill LoRA | Adapter: `/data/aiops_distill_7b_to_1_5b_checkpoints/lora_bf16_qwen2.5_1.5b_distill_adapter_v2` |
| Teacher base (ablation) | `Qwen/Qwen2.5-7B-Instruct` | No AIOps FT |
| Student after (v1 ablation) | same 1.5B + v1 adapter | Distilled from **base** teacher |

## 3. Hardware & software

| Item | Value |
|------|-------|
| GPUs | 2× NVIDIA H200 NVL (~141 GB each) |
| Framework | PyTorch + Hugging Face Transformers + PEFT |
| Venv | `/data/venv` |
| HF cache | `/data/huggingface_cache` |
| Project data | `/data/aiops_distill_7b_to_1_5b_*` |
| Home docs/scripts | `/home/adminuser/aiops_pocs/QWEN_7B_DISTILLING_1.5B/` |

## 4. Method overview (offline response distillation)

```
AIOps train prompts (sample)
        │
        ▼
Optional: LoRA-tune teacher 7B on gold AIOps labels  ← makes a strong teacher
        │
        ▼
Teacher generates answers for ~500 prompts (greedy, max 256 new tokens)
        │
        ▼
Filter short/empty → distill_train JSONL (~499 rows)
        │
        ▼
Student 1.5B LoRA-BF16 SFT on teacher answers (3 epochs)
        │
        ▼
Eval before / teacher / after on frozen 50 holdout prompts
```

We did **not** use logit KL distillation (would require teacher+student jointly). Response distillation matches our existing SFT tooling and is easy to demo.

## 5. Steps executed (chronological)

### Phase A: scaffold and data prep

1. Created project under `/data/aiops_distill_7b_to_1_5b/` with configs and scripts.

2. Reused frozen AIOps mix from the 72B PoC:

   - Train pool: `/data/aiops_llm_poc_72b_data/aiops_mix_train_5k.jsonl`

   - Test pool: `/data/aiops_llm_poc_72b_data/aiops_mix_test_100.jsonl`

3. Ran `prepare_data.py`:

   - Sampled **1000** distill prompts (seed 42).

   - Froze **50** eval prompts (`eval_holdout_50.jsonl`), **never** used for teacher generation or student training.

4. Downloaded/cached `Qwen/Qwen2.5-1.5B-Instruct`.

### Phase B: baselines (v1 path)

5. Measured model size (params + disk).

6. Evaluated **student 1.5B before** on 50 holdout prompts.

7. Evaluated **base teacher 7B** (no AIOps FT) on the same 50.

   - Result: student before F1 **0.1263**, base teacher F1 **0.1431** (weak teacher signal for distillation).

8. Generated teacher answers with **base** 7B; trained student 1 epoch → **v1**.

   - Result: student after v1 F1 **0.127** (≈ no lift vs before).

### Phase C: strengthen teacher and re-distill (v2, final)

9. LoRA-BF16 fine-tuned the **7B teacher** on gold AIOps answers from the distill prompt pool (**994** examples, **2.05** min, loss **1.3302**).

10. Evaluated AIOps-tuned teacher on the same 50 holdout prompts.

    - Result: teacher F1 **0.4479** (vs base teacher **0.1431**).

11. Regenerated **500** teacher answers with the tuned teacher (resume after interrupt; kept **499** after filter; gen wall time ~**41.0** min for last stretch).

12. Trained student 1.5B LoRA-BF16 on teacher outputs: **499** rows, **3** epochs, **1.37** min, loss **1.1813**, peak VRAM GPU0 **14.18** GB / GPU1 **10.91** GB.

13. Evaluated distilled student (v2) on the same 50 prompts.

14. Wrote comparison report and synced docs to home (`aiops_pocs`).

### Hyperparameters (student v2)

| Hyperparameter | Value |
|----------------|-------|
| LoRA r / alpha | 16 / 32 |
| Learning rate | 0.0002 |
| Epochs | 3 |
| Max sequence length | 1024 |
| Precision | BF16 LoRA (unquantized base) |
| Teacher decode | greedy (`do_sample=false`), `max_new_tokens=256` |
| Eval decode | greedy, `max_new_tokens=256` |

## 6. Size & efficiency comparison

| Model | Params | Disk (HF cache) | Peak VRAM (eval) | tok/s (eval) |
|-------|-------:|----------------:|-----------------:|-------------:|
| Teacher 7B (tuned) | 7.616B | 14.2 GB | 9.64 GB | 18.47 |
| Student 1.5B before | 1.544B | 2.89 GB | 3.98 GB | 48.4 |
| Student 1.5B distilled v2 | 1.544B + adapter | 2.89 GB + ~81.4 MB | 3.0 GB | 16.47 |

**Compression:** teacher has ~**4.93×** more parameters than the student.

## 7. Aggregate quality on 50 holdout prompts

All models answered the **identical** 50 prompts from `eval_holdout_50.jsonl` (first 50 of the AIOps mix test split). Scores are token-overlap F1 / recall vs gold assistant text (same scorer as the 72B AIOps PoC).

| Metric | Teacher 7B tuned | Student before | Student after v2 | Δ after−before | Gap after→teacher |
|--------|----------------:|---------------:|-----------------:|---------------:|------------------:|
| Mean token F1 | 0.4479 | 0.1263 | 0.3427 | +0.2164 | -0.1052 |
| Mean token recall | 0.4193 | 0.2201 | 0.3375 | +0.1174 | -0.0818 |
| Structured ops rate | 0.26 | 0.28 | 0.24 | -0.0400 | -0.0200 |

### Ablation: why v2 mattered

| Variant | Mean F1 |
|---------|--------:|
| Student before | 0.1263 |
| After distill from **base** teacher (v1) | 0.127 |
| Base teacher alone | 0.1431 |
| AIOps-tuned teacher alone | 0.4479 |
| After distill from **tuned** teacher (v2) | 0.3427 |

Distilling from an untuned 7B teacher barely moved the student. First specializing the teacher on AIOps gold, **then** distilling, produced the large student lift.

### Gap closed toward teacher

- F1 gap teacher − student **before**: **0.3216**

- F1 gap teacher − student **after**: **0.1052**

- Gap closed: **0.2164** (**67.3%** of the original gap)

- Student still trails teacher by **0.1052** F1 (expected: ~5× fewer parameters).

### Per-prompt win / loss vs baseline student

| Outcome (F1 after vs before) | Count / 50 |
|------------------------------|----------:|
| Student improved | 35 |
| Tie | 1 |
| Student worse | 14 |
| Closer to teacher than before was | 32 |
| Student F1 ≥ teacher F1 on prompt | 18 |

### Response length (chars)

| Model | Median | Mean |
|-------|-------:|-----:|
| Student before | 1140 | 984 |
| Teacher | 459 | 599 |
| Student after | 495 | 638 |

### F1 distribution (student after vs teacher)

| Bucket | Student after | Teacher |
|--------|-------------:|--------:|
| 0.0–0.2 | 20 | 15 |
| 0.2–0.4 | 16 | 16 |
| 0.4–0.6 | 3 | 2 |
| 0.6–0.8 | 2 | 1 |
| 0.8–1.0 | 9 | 16 |

## 8. Interpretation

1. **Student works after distillation:** mean F1 rose from **0.1263** to **0.3427** (+0.2164).

2. **Not equal to teacher:** still **0.1052** F1 behind the 7B AIOps-tuned teacher, but **~67% of the teacher−student gap** was closed.

3. **Style note:** both teacher and distilled student learn the short, tool-call, RCA-label style present in parts of the AIOps mix (for example, smoltrace). That can look less detailed than a vanilla Instruct chat reply even when overlap with gold is higher, the same pattern observed on the 72B AIOps fine-tune.

4. **Deploy tradeoff:** ~4.9× fewer parameters and lower VRAM than the teacher, with most of the teacher’s holdout F1 retained relative to the untuned 1.5B.

5. **Why the ablation matters for honesty:** if we had only reported v2, a reader might think “any 7B→1.5B distill works.” v1 shows the opposite: **domain-specializing the teacher was the unlock.** We keep both numbers on purpose.

6. **Where the student still loses:** look at the scoreboard rows with large positive `Gap (teach−stud)` (e.g. some kubernetes prompts). Those are good qualitative reading in [TEACHER_VS_STUDENT_50_PROMPTS.md](../results/eval/TEACHER_STUDENT_PRE_POST_COMPARISON.md).

## 9. Artifacts & how to reproduce eval

| Artifact | Path |
|----------|------|
| Eval holdout (50) | `/data/aiops_distill_7b_to_1_5b_data/eval_holdout_50.jsonl` |
| Teacher generations | `/data/aiops_distill_7b_to_1_5b_data/teacher_generations_v2.jsonl` |
| Distill train | `/data/aiops_distill_7b_to_1_5b_data/distill_train_v2.jsonl` |
| Teacher adapter | `/data/aiops_distill_7b_to_1_5b_checkpoints/lora_bf16_qwen2.5_7b_aiops_teacher_adapter` |
| Student adapter v2 | `/data/aiops_distill_7b_to_1_5b_checkpoints/lora_bf16_qwen2.5_1.5b_distill_adapter_v2` |
| Eval JSON (before) | `/data/aiops_distill_7b_to_1_5b_results/eval_student_1.5b_before.json` |
| Eval JSON (teacher) | `/data/aiops_distill_7b_to_1_5b_results/eval_teacher_7b_tuned.json` |
| Eval JSON (student after) | `/data/aiops_distill_7b_to_1_5b_results/eval_student_1.5b_after.json` |
| 50-prompt export | `/data/aiops_distill_7b_to_1_5b_results/teacher_vs_student_50_comparison.json` |
| This doc (home) | `/home/adminuser/aiops_pocs/QWEN_7B_DISTILLING_1.5B/docs/DISTILLATION_FULL_PROCESS_AND_COMPARISON.md` |
| Side-by-side 50 (home) | `/home/adminuser/aiops_pocs/QWEN_7B_DISTILLING_1.5B/docs/../results/eval/TEACHER_STUDENT_PRE_POST_COMPARISON.md` |

```bash
cd /data/aiops_distill_7b_to_1_5b
PYTHONPATH=. /data/venv/bin/python -u src/evaluate_models.py --target teacher \
  --adapter /data/aiops_distill_7b_to_1_5b_checkpoints/lora_bf16_qwen2.5_7b_aiops_teacher_adapter \
  --output /data/aiops_distill_7b_to_1_5b_results/eval_teacher_7b_tuned.json
PYTHONPATH=. /data/venv/bin/python -u src/evaluate_models.py --target student_after \
  --adapter /data/aiops_distill_7b_to_1_5b_checkpoints/lora_bf16_qwen2.5_1.5b_distill_adapter_v2 \
  --output /data/aiops_distill_7b_to_1_5b_results/eval_student_1.5b_after.json
```

## 10. Scoreboard for all 50 prompts

| # | Source | F1 before | F1 teacher | F1 student | Δ (stud−before) | Gap (teach−stud) |
|--:|--------|----------:|-----------:|-----------:|----------------:|-----------------:|
| 1 | `MCP-1st-Birthday/smoltrace-devops-tasks` | 0.1319 | 0.9048 | 0.9500 | +0.8181 | -0.0452 |
| 2 | `kshitijthakkar/loggenix-stage4-sft-datas` | 0.1684 | 0.2296 | 0.2059 | +0.0375 | +0.0237 |
| 3 | `camel-ai/aiops` | 0.2727 | 0.6364 | 0.2162 | -0.0565 | +0.4202 |
| 4 | `MCP-1st-Birthday/smoltrace-devops-tasks` | 0.1414 | 0.8889 | 0.8400 | +0.6986 | +0.0489 |
| 5 | `MCP-1st-Birthday/smoltrace-kubernetes-ta` | 0.1053 | 0.9268 | 0.2558 | +0.1505 | +0.6710 |
| 6 | `cdreetz/on-call-agent-grpo-dataset` | 0.0531 | 0.8000 | 0.8000 | +0.7469 | +0.0000 |
| 7 | `kshitijthakkar/loggenix-stage4-sft-datas` | 0.0952 | 0.1000 | 0.0706 | -0.0246 | +0.0294 |
| 8 | `kshitijthakkar/loggenix-stage4-sft-datas` | 0.1818 | 0.2083 | 0.2222 | +0.0404 | -0.0139 |
| 9 | `kshitijthakkar/loggenix-stage4-sft-datas` | 0.1222 | 0.1211 | 0.1000 | -0.0222 | +0.0211 |
| 10 | `kshitijthakkar/loggenix-stage4-sft-datas` | 0.1956 | 0.1901 | 0.1621 | -0.0335 | +0.0280 |
| 11 | `cdreetz/on-call-agent-grpo-dataset` | 0.0661 | 1.0000 | 0.2857 | +0.2196 | +0.7143 |
| 12 | `cdreetz/on-call-agent-grpo-dataset` | 0.0784 | 0.8000 | 0.8000 | +0.7216 | +0.0000 |
| 13 | `camel-ai/aiops` | 0.0000 | 0.4000 | 0.4000 | +0.4000 | +0.0000 |
| 14 | `kshitijthakkar/loggenix-stage4-sft-datas` | 0.2180 | 0.2412 | 0.2458 | +0.0278 | -0.0046 |
| 15 | `camel-ai/aiops` | 0.0000 | 0.1667 | 0.2069 | +0.2069 | -0.0402 |
| 16 | `MCP-1st-Birthday/smoltrace-kubernetes-ta` | 0.1304 | 0.8500 | 0.6667 | +0.5363 | +0.1833 |
| 17 | `MCP-1st-Birthday/smoltrace-kubernetes-ta` | 0.1573 | 0.9333 | 0.4314 | +0.2741 | +0.5019 |
| 18 | `kshitijthakkar/loggenix-stage4-sft-datas` | 0.3258 | 0.3582 | 0.3084 | -0.0174 | +0.0498 |
| 19 | `MCP-1st-Birthday/smoltrace-incident-mana` | 0.0769 | 0.8372 | 0.7442 | +0.6673 | +0.0930 |
| 20 | `cdreetz/on-call-agent-grpo-dataset` | 0.0727 | 1.0000 | 0.4286 | +0.3559 | +0.5714 |
| 21 | `camel-ai/aiops` | 0.1053 | 0.1558 | 0.1951 | +0.0898 | -0.0393 |
| 22 | `kshitijthakkar/loggenix-stage4-sft-datas` | 0.1290 | 0.1871 | 0.0694 | -0.0596 | +0.1177 |
| 23 | `kshitijthakkar/loggenix-stage4-sft-datas` | 0.1703 | 0.1450 | 0.1479 | -0.0224 | -0.0029 |
| 24 | `camel-ai/aiops` | 0.0000 | 0.1818 | 0.1481 | +0.1481 | +0.0337 |
| 25 | `kshitijthakkar/loggenix-stage4-sft-datas` | 0.1891 | 0.2357 | 0.1848 | -0.0043 | +0.0509 |
| 26 | `kshitijthakkar/loggenix-stage4-sft-datas` | 0.1351 | 0.2452 | 0.2368 | +0.1017 | +0.0084 |
| 27 | `MCP-1st-Birthday/smoltrace-incident-mana` | 0.1356 | 0.9333 | 0.9048 | +0.7692 | +0.0285 |
| 28 | `MCP-1st-Birthday/smoltrace-incident-mana` | 0.0719 | 0.8444 | 0.8636 | +0.7917 | -0.0192 |
| 29 | `DKCode9/aiops_finetuning_qaset` | 0.1549 | 0.0870 | 0.1566 | +0.0017 | -0.0696 |
| 30 | `camel-ai/aiops` | 0.1905 | 0.4000 | 0.1905 | +0.0000 | +0.2095 |
| 31 | `MCP-1st-Birthday/smoltrace-log-managemen` | 0.1373 | 0.8636 | 0.8182 | +0.6809 | +0.0454 |
| 32 | `MCP-1st-Birthday/smoltrace-kubernetes-ta` | 0.1778 | 0.9500 | 0.1296 | -0.0482 | +0.8204 |
| 33 | `camel-ai/aiops` | 0.1176 | 0.3810 | 0.0952 | -0.0224 | +0.2858 |
| 34 | `cdreetz/on-call-agent-grpo-dataset` | 0.0417 | 1.0000 | 1.0000 | +0.9583 | +0.0000 |
| 35 | `cdreetz/on-call-agent-grpo-dataset` | 0.0388 | 0.3077 | 0.3333 | +0.2945 | -0.0256 |
| 36 | `camel-ai/aiops` | 0.0000 | 0.3000 | 0.2308 | +0.2308 | +0.0692 |
| 37 | `kshitijthakkar/loggenix-stage4-sft-datas` | 0.0875 | 0.1107 | 0.1240 | +0.0365 | -0.0133 |
| 38 | `kshitijthakkar/loggenix-stage4-sft-datas` | 0.2629 | 0.2398 | 0.2851 | +0.0222 | -0.0453 |
| 39 | `DKCode9/aiops_finetuning_qaset` | 0.1325 | 0.1589 | 0.1463 | +0.0138 | +0.0126 |
| 40 | `kshitijthakkar/loggenix-stage4-sft-datas` | 0.2550 | 0.2098 | 0.1156 | -0.1394 | +0.0942 |
| 41 | `camel-ai/aiops` | 0.0000 | 0.0526 | 0.0889 | +0.0889 | -0.0363 |
| 42 | `cdreetz/on-call-agent-grpo-dataset` | 0.0721 | 1.0000 | 0.8000 | +0.7279 | +0.2000 |
| 43 | `camel-ai/aiops` | 0.0000 | 0.2857 | 0.2500 | +0.2500 | +0.0357 |
| 44 | `kshitijthakkar/loggenix-stage4-sft-datas` | 0.1300 | 0.1606 | 0.1041 | -0.0259 | +0.0565 |
| 45 | `kshitijthakkar/loggenix-stage4-sft-datas` | 0.0186 | 0.0892 | 0.0659 | +0.0473 | +0.0233 |
| 46 | `kshitijthakkar/loggenix-stage4-sft-datas` | 0.2230 | 0.2386 | 0.1479 | -0.0751 | +0.0907 |
| 47 | `camel-ai/aiops` | 0.0727 | 0.3514 | 0.1127 | +0.0400 | +0.2387 |
| 48 | `camel-ai/aiops` | 0.0000 | 0.0625 | 0.2778 | +0.2778 | -0.2153 |
| 49 | `camel-ai/aiops` | 0.3000 | 0.2703 | 0.3030 | +0.0030 | -0.0327 |
| 50 | `camel-ai/aiops` | 0.3721 | 0.3556 | 0.2703 | -0.1018 | +0.0853 |

