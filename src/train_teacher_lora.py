"""Quick LoRA-BF16 SFT of teacher 7B on gold AIOps labels (stronger distill teacher)."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import (
    HF_CACHE_DIR,
    TEACHER_MODEL_ID,
    PROMPTS_JSONL,
    CHECKPOINTS_DIR,
    RESULTS_DIR,
    LEARNING_RATE,
    MAX_SEQ_LENGTH,
    LORA_R,
    LORA_ALPHA,
    LORA_DROPOUT,
    LORA_TARGET_MODULES,
    SYSTEM_PROMPT,
)

os.environ["HF_HOME"] = HF_CACHE_DIR
os.environ["TRANSFORMERS_CACHE"] = HF_CACHE_DIR
os.environ["HF_DATASETS_CACHE"] = HF_CACHE_DIR

import torch
from datasets import load_dataset
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    TrainingArguments,
    Trainer,
    DataCollatorForLanguageModeling,
)
from peft import LoraConfig, get_peft_model

TEACHER_ADAPTER_DIR = os.path.join(CHECKPOINTS_DIR, "lora_bf16_qwen2.5_7b_aiops_teacher_adapter")
TEACHER_TRAIN_JSONL = os.path.join(
    os.path.dirname(PROMPTS_JSONL), "teacher_sft_gold_1k.jsonl"
)
TEACHER_TRAIN_METRICS = os.path.join(RESULTS_DIR, "train_teacher_metrics.json")
TMP_DIR = os.path.join(CHECKPOINTS_DIR, "tmp_teacher_lora")


def build_gold_jsonl(limit=1000):
    rows = []
    with open(PROMPTS_JSONL, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            gold = (r.get("gold_assistant") or "").strip()
            if len(gold) < 40:
                continue
            rows.append(
                {
                    "system": r.get("system") or SYSTEM_PROMPT,
                    "user": r["user"],
                    "assistant": gold,
                }
            )
            if len(rows) >= limit:
                break
    with open(TEACHER_TRAIN_JSONL, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return len(rows)


def main():
    n = build_gold_jsonl(1000)
    print(f"=== Teacher 7B LoRA-BF16 on {n} gold AIOps examples ===")

    model = AutoModelForCausalLM.from_pretrained(
        TEACHER_MODEL_ID,
        torch_dtype=torch.bfloat16,
        device_map="auto",
        cache_dir=HF_CACHE_DIR,
    )
    tokenizer = AutoTokenizer.from_pretrained(TEACHER_MODEL_ID, cache_dir=HF_CACHE_DIR)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    model = get_peft_model(
        model,
        LoraConfig(
            r=LORA_R,
            lora_alpha=LORA_ALPHA,
            lora_dropout=LORA_DROPOUT,
            bias="none",
            task_type="CAUSAL_LM",
            target_modules=LORA_TARGET_MODULES,
        ),
    )
    model.print_trainable_parameters()

    raw = load_dataset("json", data_files=TEACHER_TRAIN_JSONL, split="train")

    def format_and_tokenize(examples):
        texts = []
        for system, user, assistant in zip(
            examples["system"], examples["user"], examples["assistant"]
        ):
            texts.append(
                f"<|im_start|>system\n{system}<|im_end|>\n"
                f"<|im_start|>user\n{user}<|im_end|>\n"
                f"<|im_start|>assistant\n{assistant}<|im_end|>"
            )
        return tokenizer(texts, truncation=True, max_length=MAX_SEQ_LENGTH, padding=False)

    tokenized = raw.map(format_and_tokenize, batched=True, remove_columns=raw.column_names)

    args = TrainingArguments(
        output_dir=TMP_DIR,
        per_device_train_batch_size=2,
        gradient_accumulation_steps=8,
        learning_rate=2e-4,
        num_train_epochs=1,
        bf16=True,
        logging_steps=10,
        save_strategy="no",
        report_to="none",
        warmup_ratio=0.03,
        lr_scheduler_type="cosine",
        remove_unused_columns=False,
    )
    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=tokenized,
        data_collator=DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False),
    )
    t0 = time.time()
    result = trainer.train()
    minutes = (time.time() - t0) / 60.0

    os.makedirs(TEACHER_ADAPTER_DIR, exist_ok=True)
    model.save_pretrained(TEACHER_ADAPTER_DIR)
    tokenizer.save_pretrained(TEACHER_ADAPTER_DIR)

    metrics = {
        "teacher_model": TEACHER_MODEL_ID,
        "num_train_examples": n,
        "train_duration_minutes": round(minutes, 2),
        "train_loss": float(result.training_loss),
        "adapter_dir": TEACHER_ADAPTER_DIR,
        "gpu_0_peak_vram_gb": round(torch.cuda.max_memory_allocated(0) / (1024**3), 2),
    }
    if torch.cuda.device_count() > 1:
        metrics["gpu_1_peak_vram_gb"] = round(
            torch.cuda.max_memory_allocated(1) / (1024**3), 2
        )
    with open(TEACHER_TRAIN_METRICS, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
    print(f"Teacher adapter: {TEACHER_ADAPTER_DIR}")
    print(f"Loss={metrics['train_loss']:.4f} time={minutes:.2f} min")


if __name__ == "__main__":
    main()
