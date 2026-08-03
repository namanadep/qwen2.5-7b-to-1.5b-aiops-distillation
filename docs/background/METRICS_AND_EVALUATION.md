# Metrics and evaluation: what we measure, and what we don't

This page explains the scoring used in **both** PoCs so readers are not left guessing what “F1 0.51” means.

---

## Design goals for the scorer

We needed a metric that:

1. Runs automatically on hundreds of prompts without human raters.  
2. Favors answers that match the **dataset’s gold style** (the thing SFT actually optimizes).  
3. Is identical before and after training so deltas are fair.

We did **not** claim this equals “better on-call engineer in production.” That would need human review, tool-use success rates, or live incident evals.

---

## Exact formula (token F1)

Implemented in `72b_aiops_ft/src/evaluate_aiops.py` and the distill `evaluate_models.py` (same idea):

```text
tokens(text) = set of lowercase matches of regex  [a-z0-9_\-\.]{3,}

precision = |pred ∩ gold| / |pred|
recall    = |pred ∩ gold| / |gold|
F1        = harmonic mean of precision and recall
```

Empty gold → score 0.

### Why word sets (not BLEU / LLM-as-judge)?

- Transparent and auditable in a few lines of Python.  
- Stable across runs (greedy decode).  
- Matches the PoC goal: “does the model produce answers like the AIOps labels?”

### Biases you should know

| Bias | Effect |
|------|--------|
| Short gold labels | Long tutorial answers from base Instruct score **low** even if helpful to a human. Fine-tunes that emit short gold-like stubs score **high**. |
| Synonyms | “restart the pod” vs “recycle the deployment” may underlap. |
| Ordering / prose quality | Ignored; only token presence matters. |
| Hallucinated but overlapping jargon | Can inflate F1 without being correct. |

This is why qualitative side-by-sides matter as much as the table. See the distill 50-prompt document and the 72B example cases.

---

## Decoding protocol (fairness)

Unless noted otherwise:

- `do_sample=false` (greedy)  
- `max_new_tokens=256`  
- Same system prompt: AIOps incident assistant  
- Same holdout JSONL for a given experiment  

Changing temperature or length would change absolute F1; **deltas** between models under the same protocol are what we emphasize.

---

## Holdout sets

| PoC | Holdout file | Size | Used in train? |
|-----|--------------|-----:|----------------|
| 72B QLoRA | `/data/aiops_llm_poc_72b_data/aiops_mix_test_100.jsonl` | 100 | No |
| Distill | `/data/aiops_distill_7b_to_1_5b_data/eval_holdout_50.jsonl` | 50 | No (also not used for teacher generation) |

Distill’s 50 prompts are the **first 50** of the 72B test split (frozen). That lets both PoCs speak about related data without claiming identical sample sizes.

---

## Secondary metrics

| Metric | Meaning |
|--------|---------|
| Mean token recall | How much of the gold vocabulary appears in the prediction |
| Structured ops rate | Regex heuristic for “ops write-up” phrasing |
| Response length | Chars; shows style shift (base Instruct often much longer) |
| tok/s / peak VRAM | Efficiency, not quality |
| Gap closed % (distill) | `(F1_after − F1_before) / (F1_teacher − F1_before)` |

---

## How to read a “big F1 jump”

Example from 72B Case 1 in the before/after report:

- **Before:** long helpful triage essay → low overlap with a **one-line** gold.  
- **After:** short line matching gold → F1 near 1.0.

That is **successful imitation of the label distribution**, not proof that short answers are always better for humans. We document this openly in [LIMITATIONS_AND_HONESTY.md](LIMITATIONS_AND_HONESTY.md).

---

## Re-running eval

```bash
# 72B (4-bit load for memory parity)
cd /home/adminuser/aiops_pocs/72b_aiops_ft
PYTHONPATH=. /data/venv/bin/python src/evaluate_aiops.py --mode post

# Distill student after
cd /home/adminuser/aiops_pocs/QWEN_7B_DISTILLING_1.5B
PYTHONPATH=. /data/venv/bin/python src/evaluate_models.py --target student_after \
  --adapter /data/aiops_distill_7b_to_1_5b_checkpoints/lora_bf16_qwen2.5_1.5b_distill_adapter_v2
```
