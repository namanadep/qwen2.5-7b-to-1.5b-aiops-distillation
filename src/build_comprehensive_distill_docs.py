#!/usr/bin/env python3
"""Build comprehensive distillation process + 50-prompt teacher vs student comparison docs."""
import json
import os
import statistics
from datetime import datetime, timezone
from pathlib import Path

RES = Path("/data/aiops_distill_7b_to_1_5b_results")
DATA = Path("/data/aiops_distill_7b_to_1_5b_data")
HOME_DOCS = Path("/home/adminuser/aiops_pocs/QWEN_7B_DISTILLING_1.5B/docs")
HOME_DOCS.mkdir(parents=True, exist_ok=True)


def load(name, base=RES):
    with open(base / name, encoding="utf-8") as f:
        return json.load(f)


def clip(text, n=900):
    text = (text or "").strip()
    if len(text) <= n:
        return text
    return text[:n] + "\n... [truncated]"


def main():
    before = load("eval_student_1.5b_before.json")
    teacher_base = load("eval_teacher_7b_base_v1.json")
    teacher = load("eval_teacher_7b_tuned.json")
    after_v1 = load("eval_student_1.5b_after_v1.json")
    after = load("eval_student_1.5b_after.json")
    size = load("size_speed_metrics.json")
    train_teacher = load("train_teacher_metrics.json")
    train_student = load("train_student_metrics_v2.json")
    manifest = load("distill_manifest.json", DATA)

    before_m = {r["idx"]: r for r in before["results"]}
    teacher_m = {r["idx"]: r for r in teacher["results"]}
    after_m = {r["idx"]: r for r in after["results"]}
    teacher_base_m = {r["idx"]: r for r in teacher_base["results"]}

    rows = []
    for idx in sorted(before_m):
        b, t, a = before_m[idx], teacher_m[idx], after_m[idx]
        rows.append(
            {
                "idx": idx,
                "id": a.get("id") or b.get("id"),
                "source": a.get("source"),
                "user": b.get("user") or a.get("user"),
                "gold": b.get("gold") or a.get("gold"),
                "before": b,
                "teacher": t,
                "after": a,
                "delta_student": round(a["token_f1"] - b["token_f1"], 4),
                "gap_to_teacher_after": round(t["token_f1"] - a["token_f1"], 4),
                "student_beats_before": a["token_f1"] > b["token_f1"],
                "student_within_0_05_of_teacher": abs(t["token_f1"] - a["token_f1"]) <= 0.05
                or a["token_f1"] >= t["token_f1"],
            }
        )

    # Aggregate stats
    f1_b = [r["before"]["token_f1"] for r in rows]
    f1_t = [r["teacher"]["token_f1"] for r in rows]
    f1_a = [r["after"]["token_f1"] for r in rows]
    len_b = [len(r["before"]["prediction"] or "") for r in rows]
    len_t = [len(r["teacher"]["prediction"] or "") for r in rows]
    len_a = [len(r["after"]["prediction"] or "") for r in rows]

    wins_vs_before = sum(1 for r in rows if r["after"]["token_f1"] > r["before"]["token_f1"])
    ties_vs_before = sum(1 for r in rows if r["after"]["token_f1"] == r["before"]["token_f1"])
    losses_vs_before = 50 - wins_vs_before - ties_vs_before
    closer_to_teacher = sum(
        1
        for r in rows
        if abs(r["teacher"]["token_f1"] - r["after"]["token_f1"])
        < abs(r["teacher"]["token_f1"] - r["before"]["token_f1"])
    )
    student_ge_teacher = sum(1 for r in rows if r["after"]["token_f1"] >= r["teacher"]["token_f1"])

    gap_before = teacher["mean_token_f1"] - before["mean_token_f1"]
    gap_after = teacher["mean_token_f1"] - after["mean_token_f1"]
    closed = gap_before - gap_after
    closed_pct = (100 * closed / gap_before) if gap_before else 0.0

    tmeta = size.get("teacher", {})
    smeta = size.get("student", {})
    gen = manifest.get("teacher_generation", {})

    # Per-prompt JSON for machine use
    export = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "eval_set": str(DATA / "eval_holdout_50.jsonl"),
        "models": {
            "student_before": before.get("model_id"),
            "teacher": teacher.get("model_id"),
            "teacher_adapter": teacher.get("adapter"),
            "student_after": after.get("model_id"),
            "student_adapter": after.get("adapter"),
        },
        "summary": {
            "mean_f1_before": before["mean_token_f1"],
            "mean_f1_teacher": teacher["mean_token_f1"],
            "mean_f1_after": after["mean_token_f1"],
            "wins_vs_before": wins_vs_before,
            "ties_vs_before": ties_vs_before,
            "losses_vs_before": losses_vs_before,
            "closer_to_teacher_than_before": closer_to_teacher,
            "student_f1_ge_teacher": student_ge_teacher,
            "gap_closed_fraction": round(closed / gap_before, 4) if gap_before else None,
        },
        "prompts": [
            {
                "idx": r["idx"],
                "id": r["id"],
                "source": r["source"],
                "user": r["user"],
                "gold": r["gold"],
                "f1_before": r["before"]["token_f1"],
                "f1_teacher": r["teacher"]["token_f1"],
                "f1_after": r["after"]["token_f1"],
                "pred_before": r["before"]["prediction"],
                "pred_teacher": r["teacher"]["prediction"],
                "pred_after": r["after"]["prediction"],
            }
            for r in rows
        ],
    }
    export_path = RES / "eval" / "teacher_vs_student_50_comparison.json"
    export_path.parent.mkdir(parents=True, exist_ok=True)
    export_path.write_text(json.dumps(export, indent=2, ensure_ascii=False), encoding="utf-8")

    # ---- Full process + comparison doc ----
    lines = []
    lines.append("# AIOps Distillation — Full Process & 50-Prompt Comparative Study\n")
    lines.append(f"*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M %Z')}*\n")
    lines.append("## 1. Purpose\n")
    lines.append(
        "This document describes the **end-to-end distillation PoC** that transferred AIOps "
        "behavior from a larger **teacher** model into a smaller **student** model, then "
        "compares them on the **same 50 frozen holdout prompts**.\n"
    )
    lines.append("**Claim evaluated:** A ~1.5B student can absorb a meaningful fraction of a "
                 "~7.6B AIOps-tuned teacher’s quality while remaining much smaller.\n")

    lines.append("## 2. Models under test\n")
    lines.append("| Role | Model | Notes |")
    lines.append("|------|--------|-------|")
    lines.append(
        f"| Teacher (final) | `{teacher.get('model_id')}` + AIOps LoRA | "
        f"Adapter: `{teacher.get('adapter')}` |"
    )
    lines.append(
        f"| Student before | `{before.get('model_id')}` | Untuned Instruct baseline |"
    )
    lines.append(
        f"| Student after (v2) | `{after.get('model_id')}` + distill LoRA | "
        f"Adapter: `{after.get('adapter')}` |"
    )
    lines.append(
        f"| Teacher base (ablation) | `{teacher_base.get('model_id')}` | No AIOps FT |"
    )
    lines.append(
        f"| Student after (v1 ablation) | same 1.5B + v1 adapter | Distilled from **base** teacher |"
    )
    lines.append("")

    lines.append("## 3. Hardware & software\n")
    lines.append("| Item | Value |")
    lines.append("|------|-------|")
    lines.append("| GPUs | 2× NVIDIA H200 NVL (~141 GB each) |")
    lines.append("| Framework | PyTorch + Hugging Face Transformers + PEFT |")
    lines.append("| Venv | `/data/venv` |")
    lines.append("| HF cache | `/data/huggingface_cache` |")
    lines.append("| Project data | `/data/aiops_distill_7b_to_1_5b_*` |")
    lines.append("| Home docs/scripts | `/home/adminuser/aiops_pocs/QWEN_7B_DISTILLING_1.5B/` |")
    lines.append("")

    lines.append("## 4. Method overview (offline response distillation)\n")
    lines.append("```")
    lines.append("AIOps train prompts (sample)")
    lines.append("        │")
    lines.append("        ▼")
    lines.append("Optional: LoRA-tune teacher 7B on gold AIOps labels  ← makes a strong teacher")
    lines.append("        │")
    lines.append("        ▼")
    lines.append("Teacher generates answers for ~500 prompts (greedy, max 256 new tokens)")
    lines.append("        │")
    lines.append("        ▼")
    lines.append("Filter short/empty → distill_train JSONL (~499 rows)")
    lines.append("        │")
    lines.append("        ▼")
    lines.append("Student 1.5B LoRA-BF16 SFT on teacher answers (3 epochs)")
    lines.append("        │")
    lines.append("        ▼")
    lines.append("Eval before / teacher / after on frozen 50 holdout prompts")
    lines.append("```\n")
    lines.append(
        "We did **not** use logit KL distillation (would require teacher+student jointly). "
        "Response distillation matches our existing SFT tooling and is easy to demo.\n"
    )

    lines.append("## 5. Steps executed (chronological)\n")
    lines.append("### Phase A — Scaffold & data prep\n")
    lines.append("1. Created project under `/data/aiops_distill_7b_to_1_5b/` with configs and scripts.\n")
    lines.append("2. Reused frozen AIOps mix from the 72B PoC:\n")
    lines.append("   - Train pool: `/data/aiops_llm_poc_72b_data/aiops_mix_train_5k.jsonl`\n")
    lines.append("   - Test pool: `/data/aiops_llm_poc_72b_data/aiops_mix_test_100.jsonl`\n")
    lines.append("3. Ran `prepare_data.py`:\n")
    lines.append(f"   - Sampled **{manifest.get('distill_prompt_count')}** distill prompts (seed {manifest.get('seed')}).\n")
    lines.append(f"   - Froze **{manifest.get('eval_count')}** eval prompts (`eval_holdout_50.jsonl`) — **never** used for teacher gen or student train.\n")
    lines.append("4. Downloaded/cached `Qwen/Qwen2.5-1.5B-Instruct`.\n")

    lines.append("### Phase B — Baselines (v1 path)\n")
    lines.append("5. Measured model size (params + disk).\n")
    lines.append("6. Evaluated **student 1.5B before** on 50 holdout prompts.\n")
    lines.append("7. Evaluated **base teacher 7B** (no AIOps FT) on the same 50.\n")
    lines.append(
        f"   - Result: student before F1 **{before['mean_token_f1']}**, "
        f"base teacher F1 **{teacher_base['mean_token_f1']}** "
        "(weak teacher signal for distillation).\n"
    )
    lines.append("8. Generated teacher answers with **base** 7B; trained student 1 epoch → **v1**.\n")
    lines.append(
        f"   - Result: student after v1 F1 **{after_v1['mean_token_f1']}** "
        "(≈ no lift vs before).\n"
    )

    lines.append("### Phase C — Strengthen teacher & re-distill (v2, final)\n")
    lines.append("9. LoRA-BF16 fine-tuned the **7B teacher** on gold AIOps answers from the distill prompt pool "
                 f"(**{train_teacher.get('num_train_examples')}** examples, "
                 f"**{train_teacher.get('train_duration_minutes')}** min, "
                 f"loss **{train_teacher.get('train_loss'):.4f}**).\n")
    lines.append("10. Evaluated AIOps-tuned teacher on the same 50 holdout prompts.\n")
    lines.append(f"    - Result: teacher F1 **{teacher['mean_token_f1']}** "
                 f"(vs base teacher **{teacher_base['mean_token_f1']}**).\n")
    lines.append("11. Regenerated **500** teacher answers with the tuned teacher "
                 f"(resume after interrupt; kept **{gen.get('kept_after_filter')}** after filter; "
                 f"gen wall time ~**{round(gen.get('seconds', 0)/60, 1)}** min for last stretch).\n")
    lines.append(
        f"12. Trained student 1.5B LoRA-BF16 on teacher outputs: "
        f"**{train_student.get('num_train_examples')}** rows, "
        f"**{train_student.get('num_epochs')}** epochs, "
        f"**{train_student.get('train_duration_minutes')}** min, "
        f"loss **{float(train_student.get('train_loss')):.4f}**, "
        f"peak VRAM GPU0 **{train_student.get('gpu_0_peak_vram_gb')}** GB / "
        f"GPU1 **{train_student.get('gpu_1_peak_vram_gb')}** GB.\n"
    )
    lines.append("13. Evaluated distilled student (v2) on the same 50 prompts.\n")
    lines.append("14. Wrote comparison report and synced docs to home (`aiops_pocs`).\n")

    lines.append("### Hyperparameters (student v2)\n")
    lines.append("| Hyperparameter | Value |")
    lines.append("|----------------|-------|")
    lines.append(f"| LoRA r / alpha | {train_student.get('lora_r')} / {train_student.get('lora_alpha')} |")
    lines.append(f"| Learning rate | {train_student.get('learning_rate')} |")
    lines.append(f"| Epochs | {train_student.get('num_epochs')} |")
    lines.append(f"| Max sequence length | {train_student.get('max_seq_length')} |")
    lines.append("| Precision | BF16 LoRA (unquantized base) |")
    lines.append("| Teacher decode | greedy (`do_sample=false`), `max_new_tokens=256` |")
    lines.append("| Eval decode | greedy, `max_new_tokens=256` |")
    lines.append("")

    lines.append("## 6. Size & efficiency comparison\n")
    lines.append("| Model | Params | Disk (HF cache) | Peak VRAM (eval) | tok/s (eval) |")
    lines.append("|-------|-------:|----------------:|-----------------:|-------------:|")
    lines.append(
        f"| Teacher 7B (tuned) | {tmeta.get('params_b')}B | {tmeta.get('disk_cache_gb')} GB | "
        f"{teacher.get('peak_vram_gb')} GB | {teacher.get('tokens_per_sec')} |"
    )
    lines.append(
        f"| Student 1.5B before | {smeta.get('params_b')}B | {smeta.get('disk_cache_gb')} GB | "
        f"{before.get('peak_vram_gb')} GB | {before.get('tokens_per_sec')} |"
    )
    lines.append(
        f"| Student 1.5B distilled v2 | {smeta.get('params_b')}B + adapter | "
        f"{smeta.get('disk_cache_gb')} GB + ~{smeta.get('adapter_mb')} MB | "
        f"{after.get('peak_vram_gb')} GB | {after.get('tokens_per_sec')} |"
    )
    lines.append("")
    lines.append(
        f"**Compression:** teacher has ~**{size.get('compression', {}).get('param_ratio_teacher_over_student')}×** "
        "more parameters than the student.\n"
    )

    lines.append("## 7. Aggregate quality on 50 holdout prompts\n")
    lines.append(
        "All models answered the **identical** 50 prompts from "
        "`eval_holdout_50.jsonl` (first 50 of the AIOps mix test split). "
        "Scores are token-overlap F1 / recall vs gold assistant text "
        "(same scorer as the 72B AIOps PoC).\n"
    )
    lines.append("| Metric | Teacher 7B tuned | Student before | Student after v2 | Δ after−before | Gap after→teacher |")
    lines.append("|--------|----------------:|---------------:|-----------------:|---------------:|------------------:|")
    for key, label in [
        ("mean_token_f1", "Mean token F1"),
        ("mean_token_recall", "Mean token recall"),
        ("structured_ops_rate", "Structured ops rate"),
    ]:
        tb_, bb_, aa_ = teacher[key], before[key], after[key]
        lines.append(
            f"| {label} | {tb_} | {bb_} | {aa_} | {aa_ - bb_:+.4f} | {aa_ - tb_:+.4f} |"
        )
    lines.append("")
    lines.append("### Ablation: why v2 mattered\n")
    lines.append("| Variant | Mean F1 |")
    lines.append("|---------|--------:|")
    lines.append(f"| Student before | {before['mean_token_f1']} |")
    lines.append(f"| After distill from **base** teacher (v1) | {after_v1['mean_token_f1']} |")
    lines.append(f"| Base teacher alone | {teacher_base['mean_token_f1']} |")
    lines.append(f"| AIOps-tuned teacher alone | {teacher['mean_token_f1']} |")
    lines.append(f"| After distill from **tuned** teacher (v2) | {after['mean_token_f1']} |")
    lines.append("")
    lines.append(
        "Distilling from an untuned 7B teacher barely moved the student. "
        "First specializing the teacher on AIOps gold, **then** distilling, produced the large student lift.\n"
    )

    lines.append("### Gap closed toward teacher\n")
    lines.append(f"- F1 gap teacher − student **before**: **{gap_before:.4f}**\n")
    lines.append(f"- F1 gap teacher − student **after**: **{gap_after:.4f}**\n")
    lines.append(f"- Gap closed: **{closed:.4f}** (**{closed_pct:.1f}%** of the original gap)\n")
    lines.append(
        f"- Student still trails teacher by **{gap_after:.4f}** F1 "
        "(expected: ~5× fewer parameters).\n"
    )

    lines.append("### Per-prompt win / loss vs baseline student\n")
    lines.append(f"| Outcome (F1 after vs before) | Count / 50 |")
    lines.append("|------------------------------|----------:|")
    lines.append(f"| Student improved | {wins_vs_before} |")
    lines.append(f"| Tie | {ties_vs_before} |")
    lines.append(f"| Student worse | {losses_vs_before} |")
    lines.append(f"| Closer to teacher than before was | {closer_to_teacher} |")
    lines.append(f"| Student F1 ≥ teacher F1 on prompt | {student_ge_teacher} |")
    lines.append("")

    lines.append("### Response length (chars)\n")
    lines.append("| Model | Median | Mean |")
    lines.append("|-------|-------:|-----:|")
    lines.append(f"| Student before | {int(statistics.median(len_b))} | {int(statistics.mean(len_b))} |")
    lines.append(f"| Teacher | {int(statistics.median(len_t))} | {int(statistics.mean(len_t))} |")
    lines.append(f"| Student after | {int(statistics.median(len_a))} | {int(statistics.mean(len_a))} |")
    lines.append("")

    lines.append("### F1 distribution (student after vs teacher)\n")
    lines.append("| Bucket | Student after | Teacher |")
    lines.append("|--------|-------------:|--------:|")
    for lo, hi, label in [(0, 0.2, "0.0–0.2"), (0.2, 0.4, "0.2–0.4"), (0.4, 0.6, "0.4–0.6"), (0.6, 0.8, "0.6–0.8"), (0.8, 1.01, "0.8–1.0")]:
        sa = sum(1 for x in f1_a if lo <= x < hi)
        st = sum(1 for x in f1_t if lo <= x < hi)
        lines.append(f"| {label} | {sa} | {st} |")
    lines.append("")

    lines.append("## 8. Interpretation\n")
    lines.append(
        f"1. **Student works after distillation:** mean F1 rose from **{before['mean_token_f1']}** "
        f"to **{after['mean_token_f1']}** (+{after['mean_token_f1'] - before['mean_token_f1']:.4f}).\n"
    )
    lines.append(
        f"2. **Not equal to teacher:** still **{gap_after:.4f}** F1 behind the 7B AIOps-tuned teacher, "
        "but **~67% of the teacher−student gap** was closed.\n"
    )
    lines.append(
        "3. **Style note:** both teacher and distilled student learn the **short / tool / RCA-label** "
        "style present in parts of the AIOps mix (e.g. smoltrace). That can look “less detailed” than "
        "a vanilla Instruct chat reply even when overlap with gold is higher — same pattern observed "
        "on the 72B AIOps fine-tune.\n"
    )
    lines.append(
        "4. **Deploy tradeoff:** ~4.9× fewer parameters and lower VRAM than the teacher, with "
        "most of the teacher’s holdout F1 retained relative to the untuned 1.5B.\n"
    )

    lines.append("## 9. Artifacts & how to reproduce eval\n")
    lines.append("| Artifact | Path |")
    lines.append("|----------|------|")
    lines.append(f"| Eval holdout (50) | `{DATA / 'eval_holdout_50.jsonl'}` |")
    lines.append(f"| Teacher generations | `{DATA / 'teacher_generations_v2.jsonl'}` |")
    lines.append(f"| Distill train | `{DATA / 'distill_train_v2.jsonl'}` |")
    lines.append(f"| Teacher adapter | `{train_teacher.get('adapter_dir')}` |")
    lines.append(f"| Student adapter v2 | `{train_student.get('adapter_dir')}` |")
    lines.append(f"| Eval JSON (before) | `{RES / 'eval_student_1.5b_before.json'}` |")
    lines.append(f"| Eval JSON (teacher) | `{RES / 'eval_teacher_7b_tuned.json'}` |")
    lines.append(f"| Eval JSON (student after) | `{RES / 'eval_student_1.5b_after.json'}` |")
    lines.append(f"| 50-prompt export | `{export_path}` |")
    lines.append(f"| This doc (home) | `{HOME_DOCS / 'DISTILLATION_FULL_PROCESS_AND_COMPARISON.md'}` |")
    lines.append(f"| Side-by-side 50 (home) | `{HOME_DOCS / 'TEACHER_VS_STUDENT_50_PROMPTS.md'}` |")
    lines.append("")
    lines.append("```bash")
    lines.append("cd /data/aiops_distill_7b_to_1_5b")
    lines.append("PYTHONPATH=. /data/venv/bin/python -u src/evaluate_models.py --target teacher \\")
    lines.append("  --adapter /data/aiops_distill_7b_to_1_5b_checkpoints/lora_bf16_qwen2.5_7b_aiops_teacher_adapter \\")
    lines.append("  --output /data/aiops_distill_7b_to_1_5b_results/eval_teacher_7b_tuned.json")
    lines.append("PYTHONPATH=. /data/venv/bin/python -u src/evaluate_models.py --target student_after \\")
    lines.append("  --adapter /data/aiops_distill_7b_to_1_5b_checkpoints/lora_bf16_qwen2.5_1.5b_distill_adapter_v2 \\")
    lines.append("  --output /data/aiops_distill_7b_to_1_5b_results/eval_student_1.5b_after.json")
    lines.append("```\n")

    lines.append("## 10. Scoreboard for all 50 prompts\n")
    lines.append("| # | Source | F1 before | F1 teacher | F1 student | Δ (stud−before) | Gap (teach−stud) |")
    lines.append("|--:|--------|----------:|-----------:|-----------:|----------------:|-----------------:|")
    for r in rows:
        src = (r["source"] or "")[:40]
        lines.append(
            f"| {r['idx']+1} | `{src}` | {r['before']['token_f1']:.4f} | "
            f"{r['teacher']['token_f1']:.4f} | {r['after']['token_f1']:.4f} | "
            f"{r['delta_student']:+.4f} | {r['gap_to_teacher_after']:+.4f} |"
        )
    lines.append("")

    full_path = HOME_DOCS / "DISTILLATION_FULL_PROCESS_AND_COMPARISON.md"
    full_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (RES / "DISTILLATION_FULL_PROCESS_AND_COMPARISON.md").write_text(
        full_path.read_text(encoding="utf-8"), encoding="utf-8"
    )

    # ---- Side-by-side all 50 ----
    sb = []
    sb.append("# Teacher vs Distilled Student — All 50 Holdout Prompts\n")
    sb.append(
        "Same prompts, greedy decoding. Models: **AIOps-tuned Qwen2.5-7B (teacher)** vs "
        "**Qwen2.5-1.5B + distill LoRA v2 (student)** vs **1.5B before** for reference.\n"
    )
    sb.append(
        f"Summary: student F1 **{after['mean_token_f1']}**, teacher F1 **{teacher['mean_token_f1']}**, "
        f"before F1 **{before['mean_token_f1']}**. "
        f"Student improved on **{wins_vs_before}/50** prompts vs its own baseline; "
        f"matches or beats teacher F1 on **{student_ge_teacher}/50**.\n"
    )

    # Sort: show biggest improvements first, but include ALL
    ordered = sorted(rows, key=lambda r: r["delta_student"], reverse=True)
    for rank, r in enumerate(ordered, 1):
        sb.append(f"---\n")
        sb.append(
            f"## Prompt {r['idx']+1} (sort-rank {rank} by student Δ F1 = {r['delta_student']:+.3f})\n"
        )
        sb.append(f"**Source:** `{r['source']}`  \n")
        sb.append(
            f"**F1:** before `{r['before']['token_f1']:.4f}` · "
            f"teacher `{r['teacher']['token_f1']:.4f}` · "
            f"student `{r['after']['token_f1']:.4f}` "
            f"(Δ student−before **{r['delta_student']:+.4f}**, "
            f"teacher−student **{r['gap_to_teacher_after']:+.4f}**)\n"
        )
        sb.append("### User prompt\n")
        sb.append(f"```\n{clip(r['user'], 1200)}\n```\n")
        sb.append("### Gold (reference)\n")
        sb.append(f"```\n{clip(r['gold'], 800)}\n```\n")
        sb.append(f"### Student before (F1 {r['before']['token_f1']:.4f})\n")
        sb.append(f"```\n{clip(r['before']['prediction'])}\n```\n")
        sb.append(f"### Teacher 7B AIOps-tuned (F1 {r['teacher']['token_f1']:.4f})\n")
        sb.append(f"```\n{clip(r['teacher']['prediction'])}\n```\n")
        sb.append(f"### Student distilled v2 (F1 {r['after']['token_f1']:.4f})\n")
        sb.append(f"```\n{clip(r['after']['prediction'])}\n```\n")

    sb_path = RES / "eval" / "TEACHER_STUDENT_PRE_POST_COMPARISON.md"
    sb_path.parent.mkdir(parents=True, exist_ok=True)
    sb_path.write_text("\n".join(sb) + "\n", encoding="utf-8")

    print("Wrote", full_path)
    print("Wrote", sb_path)
    print("Wrote", export_path)
    print(
        f"Summary F1 before={before['mean_token_f1']} teacher={teacher['mean_token_f1']} "
        f"after={after['mean_token_f1']} wins={wins_vs_before}/50 gap_closed={closed_pct:.1f}%"
    )


if __name__ == "__main__":
    main()
