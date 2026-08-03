"""Generate teacher (7B) answers for distillation corpus."""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import (
    HF_CACHE_DIR,
    TEACHER_MODEL_ID,
    PROMPTS_JSONL,
    TEACHER_GEN_JSONL,
    DISTILL_TRAIN_JSONL,
    MANIFEST_FILE,
    TEACHER_MAX_NEW_TOKENS,
    TEACHER_TEMPERATURE,
    TEACHER_DO_SAMPLE,
    SEED,
    SYSTEM_PROMPT,
)

os.environ["HF_HOME"] = HF_CACHE_DIR
os.environ["TRANSFORMERS_CACHE"] = HF_CACHE_DIR
os.environ["HF_DATASETS_CACHE"] = HF_CACHE_DIR

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--resume", action="store_true", help="Skip already-generated ids")
    parser.add_argument("--adapter", type=str, default=None, help="Optional PEFT adapter for teacher")
    parser.add_argument("--out", type=str, default=None, help="Override teacher gen JSONL path")
    parser.add_argument("--train-out", type=str, default=None, help="Override distill train JSONL path")
    args = parser.parse_args()

    gen_path = args.out or TEACHER_GEN_JSONL
    train_path = args.train_out or DISTILL_TRAIN_JSONL

    prompts = load_jsonl(PROMPTS_JSONL)
    if args.limit:
        prompts = prompts[: args.limit]

    done = {}
    if args.resume and os.path.exists(gen_path):
        for row in load_jsonl(gen_path):
            done[row["id"]] = row
        print(f"Resuming with {len(done)} existing generations")

    print(f"=== Teacher generation: {TEACHER_MODEL_ID} ===")
    if args.adapter:
        print(f"Adapter: {args.adapter}")
    print(f"Prompts: {len(prompts)} | already done: {len(done)}")

    tokenizer = AutoTokenizer.from_pretrained(TEACHER_MODEL_ID, cache_dir=HF_CACHE_DIR)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    model = AutoModelForCausalLM.from_pretrained(
        TEACHER_MODEL_ID,
        torch_dtype=torch.bfloat16,
        device_map="auto",
        cache_dir=HF_CACHE_DIR,
    )
    if args.adapter:
        model = PeftModel.from_pretrained(model, args.adapter)
    model.eval()

    # Append mode if resume
    mode = "a" if args.resume and os.path.exists(gen_path) else "w"
    if mode == "w":
        open(gen_path, "w").close()

    t0 = time.time()
    generated = 0
    skipped = 0
    with open(gen_path, mode, encoding="utf-8") as out_f:
        for i, row in enumerate(prompts):
            if row["id"] in done:
                skipped += 1
                continue
            system = row.get("system") or SYSTEM_PROMPT
            user = row["user"]
            prompt = (
                f"<|im_start|>system\n{system}<|im_end|>\n"
                f"<|im_start|>user\n{user}<|im_end|>\n"
                f"<|im_start|>assistant\n"
            )
            inputs = tokenizer(prompt, return_tensors="pt")
            inputs = {k: v.to(model.device) for k, v in inputs.items()}
            in_len = inputs["input_ids"].shape[1]
            gen_kwargs = dict(
                max_new_tokens=TEACHER_MAX_NEW_TOKENS,
                pad_token_id=tokenizer.eos_token_id,
            )
            if TEACHER_DO_SAMPLE:
                gen_kwargs.update(
                    do_sample=True,
                    temperature=TEACHER_TEMPERATURE,
                )
            else:
                gen_kwargs["do_sample"] = False

            with torch.no_grad():
                out = model.generate(**inputs, **gen_kwargs)
            text = tokenizer.decode(out[0][in_len:], skip_special_tokens=True).strip()
            rec = {
                "id": row["id"],
                "source": row.get("source"),
                "source_idx": row.get("source_idx"),
                "system": system,
                "user": user,
                "assistant": text,
                "teacher_model": TEACHER_MODEL_ID,
                "teacher_adapter": args.adapter,
                "gold_assistant": row.get("gold_assistant", ""),
            }
            out_f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out_f.flush()
            generated += 1
            if generated % 25 == 0:
                elapsed = time.time() - t0
                rate = generated / elapsed if elapsed else 0
                print(
                    f"  generated {generated} (+{skipped} skipped) | "
                    f"{rate:.2f} ex/s | last_len={len(text)}"
                )

    # Filter into distill train
    all_rows = load_jsonl(gen_path)
    # Prefer latest per id
    by_id = {}
    for r in all_rows:
        by_id[r["id"]] = r
    filtered = []
    dropped = 0
    for r in by_id.values():
        ans = (r.get("assistant") or "").strip()
        if len(ans) < 40:
            dropped += 1
            continue
        filtered.append(
            {
                "id": r["id"],
                "source": r.get("source"),
                "system": r["system"],
                "user": r["user"],
                "assistant": ans,
                "teacher_model": r.get("teacher_model"),
            }
        )

    with open(train_path, "w", encoding="utf-8") as f:
        for r in filtered:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    elapsed = time.time() - t0
    meta = {
        "teacher_model": TEACHER_MODEL_ID,
        "teacher_adapter": args.adapter,
        "prompts_requested": len(prompts),
        "newly_generated": generated,
        "skipped_existing": skipped,
        "kept_after_filter": len(filtered),
        "dropped_short": dropped,
        "seconds": round(elapsed, 2),
        "seed": SEED,
        "max_new_tokens": TEACHER_MAX_NEW_TOKENS,
        "temperature": TEACHER_TEMPERATURE,
        "do_sample": TEACHER_DO_SAMPLE,
        "teacher_gen_jsonl": gen_path,
        "distill_train_jsonl": train_path,
    }
    # merge into manifest
    manifest = {}
    if os.path.exists(MANIFEST_FILE):
        with open(MANIFEST_FILE, encoding="utf-8") as f:
            manifest = json.load(f)
    manifest["teacher_generation"] = meta
    with open(MANIFEST_FILE, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"Saved generations: {gen_path}")
    print(f"Distill train: {train_path} ({len(filtered)} rows, dropped {dropped})")
    print(f"Teacher gen time: {elapsed/60:.1f} min")


if __name__ == "__main__":
    main()
