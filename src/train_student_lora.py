"""LoRA-BF16 SFT of student 1.5B on teacher-generated distill corpus."""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import (
    HF_CACHE_DIR,
    STUDENT_MODEL_ID,
    DISTILL_TRAIN_JSONL,
    ADAPTER_DIR,
    TMP_TRAIN_DIR,
    TRAIN_METRICS_FILE,
    LEARNING_RATE,
    NUM_EPOCHS,
    PER_DEVICE_TRAIN_BATCH_SIZE,
    GRADIENT_ACCUMULATION_STEPS,
    MAX_SEQ_LENGTH,
    LORA_R,
    LORA_ALPHA,
    LORA_DROPOUT,
    LORA_TARGET_MODULES,
    CHECKPOINTS_DIR,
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-jsonl", type=str, default=DISTILL_TRAIN_JSONL)
    parser.add_argument("--adapter-dir", type=str, default=ADAPTER_DIR)
    parser.add_argument("--metrics-file", type=str, default=TRAIN_METRICS_FILE)
    parser.add_argument("--epochs", type=int, default=NUM_EPOCHS)
    parser.add_argument(
        "--tmp-dir",
        type=str,
        default=None,
    )
    cli = parser.parse_args()

    train_jsonl = cli.train_jsonl
    adapter_dir = cli.adapter_dir
    metrics_file = cli.metrics_file
    epochs = cli.epochs
    tmp_dir = cli.tmp_dir or os.path.join(CHECKPOINTS_DIR, "tmp_student_lora")

    if not os.path.exists(train_jsonl):
        raise FileNotFoundError(train_jsonl)

    print("=== Student LoRA-BF16 distillation SFT ===")
    print(f"Student: {STUDENT_MODEL_ID}")
    print(f"Train: {train_jsonl}")
    print(f"Epochs: {epochs}")

    num_gpus = torch.cuda.device_count()
    for i in range(num_gpus):
        props = torch.cuda.get_device_properties(i)
        print(f"  GPU {i}: {props.name} ({props.total_memory / (1024**3):.1f} GB)")

    model = AutoModelForCausalLM.from_pretrained(
        STUDENT_MODEL_ID,
        torch_dtype=torch.bfloat16,
        device_map="auto",
        cache_dir=HF_CACHE_DIR,
    )
    tokenizer = AutoTokenizer.from_pretrained(STUDENT_MODEL_ID, cache_dir=HF_CACHE_DIR)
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

    raw = load_dataset("json", data_files=train_jsonl, split="train")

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
        output_dir=tmp_dir,
        per_device_train_batch_size=PER_DEVICE_TRAIN_BATCH_SIZE,
        gradient_accumulation_steps=GRADIENT_ACCUMULATION_STEPS,
        learning_rate=LEARNING_RATE,
        num_train_epochs=epochs,
        bf16=True,
        logging_steps=10,
        save_strategy="no",
        report_to="none",
        warmup_ratio=0.03,
        lr_scheduler_type="cosine",
        remove_unused_columns=False,
    )
    collator = DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False)
    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=tokenized,
        data_collator=collator,
    )

    t0 = time.time()
    result = trainer.train()
    minutes = (time.time() - t0) / 60.0

    os.makedirs(adapter_dir, exist_ok=True)
    model.save_pretrained(adapter_dir)
    tokenizer.save_pretrained(adapter_dir)

    metrics = {
        "student_model": STUDENT_MODEL_ID,
        "num_train_examples": len(raw),
        "train_duration_minutes": round(minutes, 2),
        "train_loss": float(result.training_loss),
        "learning_rate": LEARNING_RATE,
        "num_epochs": epochs,
        "lora_r": LORA_R,
        "lora_alpha": LORA_ALPHA,
        "max_seq_length": MAX_SEQ_LENGTH,
        "adapter_dir": adapter_dir,
        "train_jsonl": train_jsonl,
        "gpu_0_peak_vram_gb": round(torch.cuda.max_memory_allocated(0) / (1024**3), 2),
    }
    if num_gpus > 1:
        metrics["gpu_1_peak_vram_gb"] = round(
            torch.cuda.max_memory_allocated(1) / (1024**3), 2
        )

    with open(metrics_file, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    print(f"Adapter saved: {adapter_dir}")
    print(f"Metrics: {metrics_file}")
    print(f"Loss={metrics['train_loss']:.4f} time={minutes:.2f} min")


if __name__ == "__main__":
    main()
