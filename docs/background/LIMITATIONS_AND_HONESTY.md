# Limitations and honesty

Proof-of-work only works if reviewers can see the edges. This page lists what we **claim**, what we **do not claim**, and what we would improve next.

---

## Claims we stand behind

1. **72B QLoRA specialization works on this mix.** On the frozen 100-example holdout, mean token F1 vs gold rose from **~0.14 → ~0.51** under identical greedy decoding.  
2. **Teacher quality gates distillation.** Distilling from an untuned 7B teacher barely moved the 1.5B student (v1). Distilling from an AIOps-tuned 7B teacher raised student F1 from **~0.13 to ~0.34** and closed **~67%** of the teacher-student gap (v2).  
3. **Adapters are small and portable.** Published artifacts are PEFT adapters; base Qwen weights stay upstream.  
4. **Holdouts were frozen** and not used for the corresponding training (and distill holdout was not used for teacher generation).

---

## Claims we do **not** make

| Non-claim | Why |
|-----------|-----|
| “Better for every human user” | Primary metric is gold-overlap F1, not preference or incident success rate. |
| “Production-ready on-call agent” | No tool-calling eval, no multi-turn runbooks, no live paging integration. |
| “Clean AIOps-only data” | Mix includes noisy upstream fill; see [DATASET.md](DATASET.md). |
| “Student equals teacher” | 1.5B still trails tuned 7B by ~0.11 F1 on average. |
| “QLoRA beats full FT” | We did not run a full-parameter 72B fine-tune (cost). |
| “GGUF quality == BF16 adapter quality” | Quantized Ollama serving can differ; training metrics use HF eval. |

---

## Important qualitative observation

After fine-tuning / distillation, answers often become **shorter** and closer to gold stubs. Base Instruct answers often look like tutorials.

If you paste the same incident into chat:

- **Base** may feel more helpful / detailed.  
- **Fine-tuned** may score higher on our F1 and match the label style.

Both are true. We show side-by-sides so you can judge which behavior you want.

---

## Threats to validity

1. **Label style dominates the metric.** Short gold answers mean short model outputs win on F1.  
2. **Single seed, single split.** No multi-fold confidence intervals.  
3. **`max_new_tokens=256`.** Truncates long answers; hurts verbose base models somewhat.  
4. **Partial interrupt and resume on distill teacher generation.** The final v2 run used the regenerated tuned-teacher file (`teacher_generations_v2.jsonl`); documented in the distill process doc.  
5. **Hardware.** Results measured on 2x H200; smaller GPUs need more offload or quantization.

---

## What we would do in a v2 research pass

1. Re-filter training data to AIOps-only allowlists; drop off-topic loggenix rows.  
2. Add a **human preference** or rubric score on 50–100 incidents.  
3. Add tool-use / runbook following evals (if the product is an agent).  
4. Try longer teacher generations and larger distill corpora.  
5. Report bootstrap confidence intervals on F1.

---

## How this affects Hugging Face presentation

Model cards and the root README already surface limitations. Do **not** remove this page when packaging the repo: transparency is part of the deliverable.
