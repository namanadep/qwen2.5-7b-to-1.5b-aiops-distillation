"""Sample 1k distill prompts + 50 frozen eval holdout from the AIOps mix."""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import (
    SOURCE_TRAIN_JSONL,
    SOURCE_TEST_JSONL,
    PROMPTS_JSONL,
    EVAL_JSONL,
    MANIFEST_FILE,
    DISTILL_PROMPT_COUNT,
    EVAL_COUNT,
    SEED,
    TEACHER_MODEL_ID,
    STUDENT_MODEL_ID,
    SYSTEM_PROMPT,
)


def load_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            rows.append(json.loads(line))
    return rows


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main():
    if not os.path.exists(SOURCE_TRAIN_JSONL):
        raise FileNotFoundError(SOURCE_TRAIN_JSONL)
    if not os.path.exists(SOURCE_TEST_JSONL):
        raise FileNotFoundError(SOURCE_TEST_JSONL)

    train = load_jsonl(SOURCE_TRAIN_JSONL)
    test = load_jsonl(SOURCE_TEST_JSONL)

    rng = random.Random(SEED)
    idxs = list(range(len(train)))
    rng.shuffle(idxs)
    chosen = idxs[:DISTILL_PROMPT_COUNT]

    prompts = []
    for i, src_idx in enumerate(chosen):
        row = train[src_idx]
        prompts.append(
            {
                "id": f"distill_{i:04d}",
                "source_idx": src_idx,
                "source": row.get("source"),
                "system": row.get("system") or SYSTEM_PROMPT,
                "user": row["user"],
                # gold kept for analysis only; student trains on teacher output
                "gold_assistant": row.get("assistant", ""),
            }
        )

    eval_rows = test[:EVAL_COUNT]
    # Normalize eval schema
    eval_out = []
    for i, row in enumerate(eval_rows):
        eval_out.append(
            {
                "id": f"eval_{i:04d}",
                "source": row.get("source"),
                "system": row.get("system") or SYSTEM_PROMPT,
                "user": row["user"],
                "assistant": row["assistant"],
            }
        )

    write_jsonl(PROMPTS_JSONL, prompts)
    write_jsonl(EVAL_JSONL, eval_out)

    manifest = {
        "teacher_model": TEACHER_MODEL_ID,
        "student_model": STUDENT_MODEL_ID,
        "seed": SEED,
        "distill_prompt_count": len(prompts),
        "eval_count": len(eval_out),
        "source_train": SOURCE_TRAIN_JSONL,
        "source_test": SOURCE_TEST_JSONL,
        "prompts_jsonl": PROMPTS_JSONL,
        "eval_jsonl": EVAL_JSONL,
        "note": "Eval IDs never used for teacher generation or student training.",
    }
    with open(MANIFEST_FILE, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"Wrote {len(prompts)} prompts -> {PROMPTS_JSONL}")
    print(f"Wrote {len(eval_out)} eval -> {EVAL_JSONL}")
    print(f"Manifest -> {MANIFEST_FILE}")


if __name__ == "__main__":
    main()
