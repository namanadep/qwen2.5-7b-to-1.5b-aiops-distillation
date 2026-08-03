"""Build comprehensive distillation before/after report."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import (
    EVAL_TEACHER_FILE,
    EVAL_STUDENT_BEFORE_FILE,
    EVAL_STUDENT_AFTER_FILE,
    SIZE_SPEED_FILE,
    TRAIN_METRICS_FILE,
    MANIFEST_FILE,
    COMPARISON_REPORT,
)


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def delta(a, b):
    return round(b - a, 4)


def main():
    teacher = load(EVAL_TEACHER_FILE)
    before = load(EVAL_STUDENT_BEFORE_FILE)
    after = load(EVAL_STUDENT_AFTER_FILE)
    size = load(SIZE_SPEED_FILE) if os.path.exists(SIZE_SPEED_FILE) else {}
    train = load(TRAIN_METRICS_FILE) if os.path.exists(TRAIN_METRICS_FILE) else {}
    manifest = load(MANIFEST_FILE) if os.path.exists(MANIFEST_FILE) else {}

    t = size.get("teacher", {})
    s = size.get("student", {})
    gen = manifest.get("teacher_generation", {})

    lines = []
    lines.append("# AIOps Distillation Report: Qwen2.5-7B → Qwen2.5-1.5B\n")
    lines.append("## Executive summary\n")
    lines.append(
        f"We distilled AIOps behavior from **{teacher.get('model_id')}** (teacher) into "
        f"**{before.get('model_id')}** (student) via offline response distillation "
        f"(teacher answers → student LoRA-BF16 SFT)."
    )
    lines.append("")
    lines.append(
        f"- Student **before** mean token F1: **{before['mean_token_f1']}**"
    )
    lines.append(
        f"- Student **after** mean token F1: **{after['mean_token_f1']}** "
        f"(Δ {delta(before['mean_token_f1'], after['mean_token_f1']):+})"
    )
    lines.append(
        f"- Teacher (7B) mean token F1: **{teacher['mean_token_f1']}** "
        f"(reference upper bound on this holdout)"
    )
    if t and s:
        lines.append(
            f"- Size: teacher **{t.get('params_b')}B** params / **{t.get('disk_cache_gb')} GB** disk vs "
            f"student **{s.get('params_b')}B** / **{s.get('disk_cache_gb')} GB** "
            f"(~{size.get('compression', {}).get('param_ratio_teacher_over_student')}× fewer params) "
            f"+ adapter **{s.get('adapter_mb')} MB**"
        )
    lines.append("")

    lines.append("## Setup\n")
    lines.append("| Item | Value |")
    lines.append("|---|---|")
    lines.append(f"| Teacher | `{teacher.get('model_id')}` |")
    lines.append(f"| Student | `{before.get('model_id')}` |")
    lines.append("| Method | Offline response distillation → LoRA-BF16 SFT |")
    lines.append(f"| Distill prompts | {gen.get('kept_after_filter', manifest.get('distill_prompt_count'))} |")
    lines.append(f"| Eval holdout | {before.get('num_examples')} (frozen AIOps mix, never in train) |")
    if train:
        lines.append(f"| Student train time | {train.get('train_duration_minutes')} min |")
        lines.append(f"| Student train loss | {train.get('train_loss')} |")
        lines.append(f"| LoRA r/alpha | {train.get('lora_r')} / {train.get('lora_alpha')} |")
    if gen:
        lines.append(f"| Teacher gen time | {round(gen.get('seconds', 0)/60, 1)} min |")
        lines.append(f"| Teacher gen dropped (short) | {gen.get('dropped_short')} |")
    lines.append("")

    lines.append("## Model size & efficiency\n")
    lines.append("| Model | Params | Disk (cache) | Peak VRAM (eval) | tok/s (eval) |")
    lines.append("|---|---:|---:|---:|---:|")
    lines.append(
        f"| Teacher 7B | {t.get('params_b', '—')}B | {t.get('disk_cache_gb', '—')} GB | "
        f"{teacher.get('peak_vram_gb', '—')} GB | {teacher.get('tokens_per_sec', '—')} |"
    )
    lines.append(
        f"| Student 1.5B before | {s.get('params_b', '—')}B | {s.get('disk_cache_gb', '—')} GB | "
        f"{before.get('peak_vram_gb', '—')} GB | {before.get('tokens_per_sec', '—')} |"
    )
    lines.append(
        f"| Student 1.5B distilled | {s.get('params_b', '—')}B + {s.get('adapter_mb', '—')} MB adapter | "
        f"{s.get('disk_cache_gb', '—')} GB + adapter | "
        f"{after.get('peak_vram_gb', '—')} GB | {after.get('tokens_per_sec', '—')} |"
    )
    lines.append("")

    lines.append("## AIOps quality scorecard (same 50 holdout prompts)\n")
    lines.append("| Metric | Teacher 7B | Student before | Student after | Δ (after−before) | Gap to teacher (after) |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for key, label in [
        ("mean_token_f1", "Mean token F1 vs gold"),
        ("mean_token_recall", "Mean token recall"),
        ("structured_ops_rate", "Structured ops answer rate"),
    ]:
        lines.append(
            f"| {label} | {teacher[key]} | {before[key]} | {after[key]} | "
            f"{delta(before[key], after[key]):+} | {delta(teacher[key], after[key]):+} |"
        )
    lines.append("")

    # Gap closed
    f1_gap_before = teacher["mean_token_f1"] - before["mean_token_f1"]
    f1_gap_after = teacher["mean_token_f1"] - after["mean_token_f1"]
    closed = f1_gap_before - f1_gap_after
    lines.append("### Gap analysis\n")
    lines.append(
        f"- F1 gap teacher−student before: **{round(f1_gap_before, 4)}**"
    )
    lines.append(
        f"- F1 gap teacher−student after: **{round(f1_gap_after, 4)}**"
    )
    lines.append(
        f"- Gap closed by distillation: **{round(closed, 4)}** "
        f"({round(100 * closed / f1_gap_before, 1)}% of gap)" if f1_gap_before else "- Gap closed: n/a"
    )
    lines.append("")

    lines.append("## Interpretation\n")
    d_f1 = delta(before["mean_token_f1"], after["mean_token_f1"])
    if d_f1 >= 0.03:
        lines.append(
            f"Distillation **improved** the 1.5B student on AIOps token F1 by **{d_f1:+}**, "
            "moving it toward the 7B teacher while remaining ~5× smaller."
        )
    elif d_f1 > 0:
        lines.append(
            f"Distillation yielded a **modest** F1 lift (**{d_f1:+}**). "
            "Qualitative showcase cases below may still show clearer style/structure gains."
        )
    else:
        lines.append(
            f"Aggregate F1 did not rise (Δ **{d_f1:+}**). Check showcase cases and structured-ops rate; "
            "consider more teacher data or 2 epochs in a follow-up."
        )
    lines.append("")
    lines.append(
        f"Relative to the **7B teacher**, the distilled 1.5B remains lighter "
        f"(~{size.get('compression', {}).get('param_ratio_teacher_over_student', '5')}× fewer params) "
        f"and faster at inference (teacher {teacher.get('tokens_per_sec')} tok/s vs "
        f"distilled {after.get('tokens_per_sec')} tok/s on this setup)."
    )
    lines.append("")

    lines.append("## Showcase cases (largest F1 lifts after distillation)\n")
    before_map = {r["idx"]: r for r in before["results"]}
    teacher_map = {r["idx"]: r for r in teacher["results"]}
    ranked = []
    for r in after["results"]:
        b = before_map.get(r["idx"])
        if not b:
            continue
        ranked.append((r["token_f1"] - b["token_f1"], b, r, teacher_map.get(r["idx"])))
    ranked.sort(reverse=True, key=lambda x: x[0])

    for rank, (d, b, a, trow) in enumerate(ranked[:3], 1):
        lines.append(f"### Case {rank} (student F1 Δ {d:+.3f})\n")
        lines.append(f"**Source:** `{a.get('source')}`\n")
        lines.append(f"**User:**\n\n```\n{b['user'][:700]}\n```\n")
        lines.append(
            f"**Student before** (F1 {b['token_f1']}):\n\n```\n{b['prediction'][:800]}\n```\n"
        )
        lines.append(
            f"**Student after** (F1 {a['token_f1']}):\n\n```\n{a['prediction'][:800]}\n```\n"
        )
        if trow:
            lines.append(
                f"**Teacher 7B** (F1 {trow['token_f1']}):\n\n```\n{trow['prediction'][:800]}\n```\n"
            )

    lines.append("## Artifacts\n")
    lines.append("| Artifact | Path |")
    lines.append("|---|---|")
    lines.append(f"| Distill train JSONL | `{manifest.get('teacher_generation', {}).get('distill_train_jsonl', '')}` |")
    lines.append(f"| Student adapter | `{train.get('adapter_dir', '')}` |")
    lines.append(f"| Eval teacher | `{EVAL_TEACHER_FILE}` |")
    lines.append(f"| Eval student before | `{EVAL_STUDENT_BEFORE_FILE}` |")
    lines.append(f"| Eval student after | `{EVAL_STUDENT_AFTER_FILE}` |")
    lines.append(f"| Size metrics | `{SIZE_SPEED_FILE}` |")
    lines.append("")
    lines.append("---\n")
    lines.append("*Generated by `src/compare_distill_report.py`.*\n")

    os.makedirs(os.path.dirname(COMPARISON_REPORT), exist_ok=True)
    with open(COMPARISON_REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"Wrote {COMPARISON_REPORT}")


if __name__ == "__main__":
    main()
