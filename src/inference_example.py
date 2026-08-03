#!/usr/bin/env python3
"""Load 1.5B student (or 7B teacher) adapter from this distill PoC and generate once."""
from __future__ import annotations

import argparse
import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

CHOICES = {
    "student": {
        "base": "Qwen/Qwen2.5-1.5B-Instruct",
        "adapter": "/data/aiops_distill_7b_to_1_5b_checkpoints/lora_bf16_qwen2.5_1.5b_distill_adapter_v2",
    },
    "teacher": {
        "base": "Qwen/Qwen2.5-7B-Instruct",
        "adapter": "/data/aiops_distill_7b_to_1_5b_checkpoints/lora_bf16_qwen2.5_7b_aiops_teacher_adapter",
    },
}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--which", choices=sorted(CHOICES), default="student")
    p.add_argument("--prompt", required=True)
    p.add_argument("--max-new-tokens", type=int, default=256)
    args = p.parse_args()
    cfg = CHOICES[args.which]
    tok = AutoTokenizer.from_pretrained(cfg["base"], trust_remote_code=True)
    model = AutoModelForCausalLM.from_pretrained(
        cfg["base"], torch_dtype=torch.bfloat16, device_map="auto", trust_remote_code=True
    )
    model = PeftModel.from_pretrained(model, cfg["adapter"])
    messages = [
        {"role": "system", "content": "You are an AIOps incident assistant."},
        {"role": "user", "content": args.prompt},
    ]
    text = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tok(text, return_tensors="pt").to(model.device)
    out = model.generate(**inputs, max_new_tokens=args.max_new_tokens, do_sample=False)
    print(tok.decode(out[0][inputs["input_ids"].shape[-1] :], skip_special_tokens=True))


if __name__ == "__main__":
    main()
