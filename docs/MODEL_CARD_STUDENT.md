---
license: apache-2.0
base_model: Qwen/Qwen2.5-1.5B-Instruct
tags:
  - peft
  - lora
  - qwen2.5
  - aiops
  - distillation
library_name: peft
pipeline_tag: text-generation
---

# Qwen2.5-1.5B-Instruct: AIOps distill LoRA (v2)

Student LoRA from **offline response distillation**: AIOps-tuned **7B teacher** → generate answers → train **1.5B** student (v2). Prefer this over the v1 ablation (base teacher without domain FT).

## Results (50-prompt holdout)

| Model | Mean token F1 |
|-------|--------------:|
| 1.5B before | 0.126 |
| **1.5B + this adapter (v2)** | **0.343** |
| 7B teacher (tuned) | 0.448 |

Approx. **67%** of the teacher–student gap closed. Improved on **35/50** prompts vs before.

## Usage

```python
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel
import torch

base_id = "Qwen/Qwen2.5-1.5B-Instruct"
adapter_id = "namanadep/qwen2.5-1.5b-instruct-aiops-distill-lora"

tok = AutoTokenizer.from_pretrained(base_id, trust_remote_code=True)
model = AutoModelForCausalLM.from_pretrained(
    base_id, torch_dtype=torch.bfloat16, device_map="auto", trust_remote_code=True
)
model = PeftModel.from_pretrained(model, adapter_id)
```

## Training summary

- Method: LoRA (bf16), ~3 epochs on teacher-generated responses
- Teacher: `namanadep/qwen2.5-7b-instruct-aiops-teacher-lora`
- Process write-up: see the companion code repo docs (`DISTILLATION_FULL_PROCESS_AND_COMPARISON.md`)

## Limitations

- Distilled style follows teacher/gold stubs (often concise tool/RCA answers).
- Not a drop-in replacement for the 7B teacher on hardest incidents.
- Dataset mix may include non-AIOps noise upstream; use cleaned showcase prompts for demos.

Qualitative evidence: `results/eval/TEACHER_STUDENT_PRE_POST_COMPARISON.md`.
