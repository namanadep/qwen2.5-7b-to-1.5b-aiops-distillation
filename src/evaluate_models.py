"""Evaluate teacher 7B / student 1.5B before / student 1.5B after on frozen holdout."""
import argparse
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import (
    HF_CACHE_DIR,
    TEACHER_MODEL_ID,
    STUDENT_MODEL_ID,
    EVAL_JSONL,
    ADAPTER_DIR,
    EVAL_TEACHER_FILE,
    EVAL_STUDENT_BEFORE_FILE,
    EVAL_STUDENT_AFTER_FILE,
    SYSTEM_PROMPT,
)

os.environ["HF_HOME"] = HF_CACHE_DIR
os.environ["TRANSFORMERS_CACHE"] = HF_CACHE_DIR
os.environ["HF_DATASETS_CACHE"] = HF_CACHE_DIR

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel


def tokenize_words(text):
    return set(re.findall(r"[a-z0-9_\-\.]{3,}", (text or "").lower()))


def score_response(gold, pred):
    gold_words = tokenize_words(gold)
    pred_words = tokenize_words(pred)
    if not gold_words:
        return {"token_recall": 0.0, "token_precision": 0.0, "token_f1": 0.0, "structured_ops_answer": 0}
    overlap = gold_words & pred_words
    recall = len(overlap) / len(gold_words)
    precision = len(overlap) / len(pred_words) if pred_words else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    structured = int(bool(re.search(r"root[_\s-]?cause|remediat|resolution|fix", pred, re.I)))
    return {
        "token_recall": round(recall, 4),
        "token_precision": round(precision, 4),
        "token_f1": round(f1, 4),
        "structured_ops_answer": structured,
    }


def load_eval(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def run_eval(model_id, output_path, adapter=None, label=""):
    print(f"=== Eval: {label or model_id} ===")
    rows = load_eval(EVAL_JSONL)
    print(f"Examples: {len(rows)}")

    tokenizer = AutoTokenizer.from_pretrained(model_id, cache_dir=HF_CACHE_DIR)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    model = AutoModelForCausalLM.from_pretrained(
        model_id,
        torch_dtype=torch.bfloat16,
        device_map="auto",
        cache_dir=HF_CACHE_DIR,
    )
    if adapter:
        if not os.path.exists(os.path.join(adapter, "adapter_config.json")):
            raise FileNotFoundError(adapter)
        print(f"Loading adapter: {adapter}")
        model = PeftModel.from_pretrained(model, adapter)
    model.eval()

    results = []
    f1s, recalls, structured = [], [], []
    t0 = time.time()
    total_new_tokens = 0
    peak_before = torch.cuda.max_memory_allocated(0) if torch.cuda.is_available() else 0
    torch.cuda.reset_peak_memory_stats()

    for i, row in enumerate(rows):
        system = row.get("system") or SYSTEM_PROMPT
        user = row["user"]
        gold = row["assistant"]
        prompt = (
            f"<|im_start|>system\n{system}<|im_end|>\n"
            f"<|im_start|>user\n{user}<|im_end|>\n"
            f"<|im_start|>assistant\n"
        )
        inputs = tokenizer(prompt, return_tensors="pt")
        inputs = {k: v.to(model.device) for k, v in inputs.items()}
        in_len = inputs["input_ids"].shape[1]
        with torch.no_grad():
            out = model.generate(
                **inputs,
                max_new_tokens=256,
                do_sample=False,
                pad_token_id=tokenizer.eos_token_id,
            )
        gen = out[0][in_len:]
        total_new_tokens += int(gen.shape[0])
        pred = tokenizer.decode(gen, skip_special_tokens=True)
        s = score_response(gold, pred)
        f1s.append(s["token_f1"])
        recalls.append(s["token_recall"])
        structured.append(s["structured_ops_answer"])
        results.append(
            {
                "idx": i,
                "id": row.get("id"),
                "source": row.get("source"),
                "user": user[:500],
                "gold": gold[:800],
                "prediction": pred,
                **s,
            }
        )
        if (i + 1) % 10 == 0:
            print(f"  {i+1}/{len(rows)} mean_F1={sum(f1s)/len(f1s):.3f}")

    elapsed = time.time() - t0
    peak_gb = round(torch.cuda.max_memory_allocated(0) / (1024**3), 2)
    summary = {
        "label": label,
        "model_id": model_id,
        "adapter": adapter,
        "num_examples": len(rows),
        "mean_token_f1": round(sum(f1s) / len(f1s), 4) if f1s else 0.0,
        "mean_token_recall": round(sum(recalls) / len(recalls), 4) if recalls else 0.0,
        "structured_ops_rate": round(sum(structured) / len(structured), 4) if structured else 0.0,
        "eval_seconds": round(elapsed, 2),
        "tokens_per_sec": round(total_new_tokens / elapsed, 2) if elapsed else 0.0,
        "peak_vram_gb": peak_gb,
        "results": results,
    }
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(
        f"Saved {output_path} | F1={summary['mean_token_f1']} "
        f"recall={summary['mean_token_recall']} structured={summary['structured_ops_rate']} "
        f"tok/s={summary['tokens_per_sec']} VRAM={peak_gb}GB"
    )
    del model
    torch.cuda.empty_cache()
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--target",
        choices=["teacher", "student_before", "student_after", "all"],
        required=True,
    )
    parser.add_argument("--adapter", type=str, default=None)
    parser.add_argument("--output", type=str, default=None)
    parser.add_argument("--label", type=str, default=None)
    args = parser.parse_args()

    if args.target in ("teacher", "all"):
        run_eval(
            TEACHER_MODEL_ID,
            args.output or EVAL_TEACHER_FILE,
            adapter=args.adapter,
            label=args.label or ("teacher_7b_tuned" if args.adapter else "teacher_7b"),
        )
    if args.target in ("student_before", "all"):
        run_eval(
            STUDENT_MODEL_ID,
            args.output or EVAL_STUDENT_BEFORE_FILE,
            adapter=None,
            label=args.label or "student_1.5b_before",
        )
    if args.target in ("student_after", "all"):
        run_eval(
            STUDENT_MODEL_ID,
            args.output or EVAL_STUDENT_AFTER_FILE,
            adapter=args.adapter or ADAPTER_DIR,
            label=args.label or "student_1.5b_after_distill",
        )


if __name__ == "__main__":
    main()
