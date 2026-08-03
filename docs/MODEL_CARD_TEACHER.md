---
license: apache-2.0
base_model: Qwen/Qwen2.5-7B-Instruct
tags:
  - peft
  - lora
  - qwen2.5
  - aiops
  - teacher
library_name: peft
pipeline_tag: text-generation
---

# Qwen2.5-7B-Instruct: AIOps teacher LoRA

LoRA adapter used as the **teacher** in the 7B → 1.5B AIOps distillation PoC. The 7B was first supervised-fine-tuned on gold AIOps labels, then used to generate soft targets for the student.

## Results (50-prompt holdout)

| Role | Mean token F1 |
|------|--------------:|
| This teacher (tuned 7B) | **0.448** |
| Student 1.5B after distill (v2) | 0.343 |
| Student 1.5B before | 0.126 |

## Usage

```python
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel
import torch

base_id = "Qwen/Qwen2.5-7B-Instruct"
adapter_id = "namanadep/qwen2.5-7b-instruct-aiops-teacher-lora"

tok = AutoTokenizer.from_pretrained(base_id, trust_remote_code=True)
model = AutoModelForCausalLM.from_pretrained(
    base_id, torch_dtype=torch.bfloat16, device_map="auto", trust_remote_code=True
)
model = PeftModel.from_pretrained(model, adapter_id)
```

## Training summary

- Method: LoRA (bf16)
- Role: domain teacher for offline response distillation
- Related student: `namanadep/qwen2.5-1.5b-instruct-aiops-distill-lora`

## Limitations

Same dataset-mix caveats as the 72B PoC; prefer cleaned AIOps showcase prompts for demos.

Full process (including the v1 ablation that showed untuned teachers fail): companion docs `DISTILLATION_FULL_PROCESS_AND_COMPARISON.md`.
