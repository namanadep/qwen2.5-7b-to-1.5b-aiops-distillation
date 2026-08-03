"""Record parameter counts and on-disk sizes for teacher vs student (no full GPU load)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import (
    HF_CACHE_DIR,
    TEACHER_MODEL_ID,
    STUDENT_MODEL_ID,
    ADAPTER_DIR,
    SIZE_SPEED_FILE,
)

os.environ["HF_HOME"] = HF_CACHE_DIR

from transformers import AutoConfig


def dir_size_bytes(path):
    total = 0
    if not os.path.exists(path):
        return 0
    for root, _, files in os.walk(path):
        for name in files:
            fp = os.path.join(root, name)
            try:
                total += os.path.getsize(fp)
            except OSError:
                pass
    return total


def hf_snapshot_dir(model_id):
    safe = "models--" + model_id.replace("/", "--")
    base = os.path.join(HF_CACHE_DIR, safe)
    snaps = os.path.join(base, "snapshots")
    if not os.path.isdir(snaps):
        return base if os.path.isdir(base) else None
    # pick first snapshot
    kids = [os.path.join(snaps, d) for d in os.listdir(snaps)]
    kids = [k for k in kids if os.path.isdir(k)]
    return kids[0] if kids else base


def count_params_from_index(model_id):
    """Sum parameter counts from safetensors index if present; else None."""
    snap = hf_snapshot_dir(model_id)
    if not snap:
        return None
    index_path = os.path.join(snap, "model.safetensors.index.json")
    if not os.path.exists(index_path):
        # single-file models
        single = os.path.join(snap, "model.safetensors")
        if os.path.exists(single):
            try:
                from safetensors import safe_open
                n = 0
                with safe_open(single, framework="pt") as f:
                    for key in f.keys():
                        n += int(torch_numel(f.get_slice(key).get_shape()))
                return n
            except Exception:
                return None
        return None
    with open(index_path, encoding="utf-8") as f:
        idx = json.load(f)
    # metadata may include total_size (bytes); params need tensor shapes — use weight_map + open
    try:
        from safetensors import safe_open
    except ImportError:
        return None
    weight_map = idx.get("weight_map", {})
    files = sorted(set(weight_map.values()))
    seen = set()
    n = 0
    for shard in files:
        path = os.path.join(snap, shard)
        with safe_open(path, framework="pt") as f:
            for key in f.keys():
                if key in seen:
                    continue
                seen.add(key)
                shape = f.get_slice(key).get_shape()
                n += torch_numel(shape)
    return n


def torch_numel(shape):
    n = 1
    for d in shape:
        n *= int(d)
    return n


# Fallback official-ish sizes if index parse fails
FALLBACK_PARAMS = {
    "Qwen/Qwen2.5-7B-Instruct": 7_615_616_000,
    "Qwen/Qwen2.5-1.5B-Instruct": 1_543_714_304,
}


def main():
    print("=== Size metrics ===")
    out = {"teacher": {}, "student": {}, "compression": {}}
    for role, mid in [("teacher", TEACHER_MODEL_ID), ("student", STUDENT_MODEL_ID)]:
        cfg = AutoConfig.from_pretrained(mid, cache_dir=HF_CACHE_DIR)
        n = count_params_from_index(mid)
        if n is None:
            n = FALLBACK_PARAMS.get(mid)
        snap = hf_snapshot_dir(mid)
        disk = dir_size_bytes(snap) if snap else 0
        rec = {
            "model_id": mid,
            "params": n,
            "params_b": round(n / 1e9, 3) if n else None,
            "disk_cache_bytes": disk,
            "disk_cache_gb": round(disk / (1024**3), 2),
            "hidden_size": getattr(cfg, "hidden_size", None),
            "num_layers": getattr(cfg, "num_hidden_layers", None),
            "snapshot_dir": snap,
        }
        if role == "student":
            adapter_bytes = dir_size_bytes(ADAPTER_DIR)
            rec["adapter_dir"] = ADAPTER_DIR
            rec["adapter_bytes"] = adapter_bytes
            rec["adapter_mb"] = round(adapter_bytes / (1024**2), 1)
        out[role] = rec
        print(f"{role}: {rec['params_b']}B params, {rec['disk_cache_gb']} GB disk")

    tp = out["teacher"].get("params") or 0
    sp = out["student"].get("params") or 1
    out["compression"] = {
        "param_ratio_teacher_over_student": round(tp / sp, 2) if sp else None
    }
    with open(SIZE_SPEED_FILE, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"Saved {SIZE_SPEED_FILE}")


if __name__ == "__main__":
    main()
