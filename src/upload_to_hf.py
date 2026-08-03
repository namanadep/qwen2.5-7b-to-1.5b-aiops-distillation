#!/usr/bin/env python3
"""Upload distill teacher + student adapters to Hugging Face (this PoC only)."""
from __future__ import annotations

import argparse
import os
import shutil
import tempfile
from pathlib import Path

POC_ROOT = Path(__file__).resolve().parents[1]
ADAPTERS = [
    (
        Path("/data/aiops_distill_7b_to_1_5b_checkpoints/lora_bf16_qwen2.5_7b_aiops_teacher_adapter"),
        "namanadep/qwen2.5-7b-instruct-aiops-teacher-lora",
        POC_ROOT / "docs" / "MODEL_CARD_TEACHER.md",
    ),
    (
        Path("/data/aiops_distill_7b_to_1_5b_checkpoints/lora_bf16_qwen2.5_1.5b_distill_adapter_v2"),
        "namanadep/qwen2.5-1.5b-instruct-aiops-distill-lora",
        POC_ROOT / "docs" / "MODEL_CARD_STUDENT.md",
    ),
]


def token() -> str:
    for k in ("HUGGING_FACE_HUB_TOKEN", "HF_TOKEN", "HF_TOKEN"):
        v = os.environ.get(k, "").strip()
        if v:
            return v
    raise SystemExit("Set HF_TOKEN or HF_TOKEN in the environment.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", choices=["teacher", "student", ""], default="")
    args = ap.parse_args()
    selected = ADAPTERS
    if args.only == "teacher":
        selected = [ADAPTERS[0]]
    elif args.only == "student":
        selected = [ADAPTERS[1]]

    if args.dry_run:
        for local, repo, card in selected:
            print(f"repo={repo}\nsource={local}\ncard={card}\n")
        return

    from huggingface_hub import HfApi, create_repo

    t = token()
    api = HfApi(token=t)
    for local, repo, card in selected:
        create_repo(repo, token=t, repo_type="model", exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            staging = Path(tmp) / "up"
            shutil.copytree(local, staging)
            shutil.copy2(card, staging / "README.md")
            p = staging / "README.peft_auto.md"
            if p.exists():
                p.unlink()
            api.upload_folder(folder_path=str(staging), repo_id=repo, repo_type="model",
                              commit_message="Upload AIOps distill PEFT adapter")
        print(f"https://huggingface.co/{repo}")


if __name__ == "__main__":
    main()
