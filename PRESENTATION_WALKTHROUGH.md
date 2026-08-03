# PowerPoint Presentation Walkthrough & Recruiter Talking Points

**Presentation File:** [`AIOps_Qwen_7B_to_1.5B_Distillation_Proof_of_Work.pptx`](AIOps_Qwen_7B_to_1.5B_Distillation_Proof_of_Work.pptx)  
**Project Folder:** `QWEN_7B_DISTILLING_1.5B`  
**Target Audience:** Machine Learning Engineers, AI Recruiters, Engineering Managers  

---

## Executive Summary of the Presentation

This 12-slide PowerPoint presentation is structured as a **Proof-of-Work (PoW)** portfolio deck showcasing your end-to-end knowledge distillation project: transferring domain-specific AIOps capabilities from a fine-tuned **Qwen2.5-7B-Instruct** teacher model into a lightweight **Qwen2.5-1.5B-Instruct** student model.

---

## Slide-by-Slide Breakdown & Talking Points

### Slide 1: Title Slide & Project Overview
- **Visual Style:** Deep Navy Dark Mode (#0B0F19) with vibrant indigo/cyan accents.
- **Title:** Knowledge Distillation of Qwen2.5 (7B Teacher → 1.5B Student) for AIOps.
- **Key Talking Point:** *"I designed and executed an end-to-end model distillation pipeline on dual NVIDIA H200 GPUs to prove that a 1.5B student model can absorb domain-specific incident response behaviors from a 7B teacher model."*

### Slide 2: Executive Summary & Headline Proof of Work Results
- **Key Metrics Highlighted:**
  - **0.3427 Token F1:** Distilled student F1 score (up from 0.1263 baseline, a +171% relative jump).
  - **67.3% Gap Closed:** Closed two-thirds of the quality gap between untuned student and tuned teacher.
  - **4.93× Compression:** Reduced parameter footprint from 7.62B to 1.54B.
  - **3.0 GB VRAM Peak:** 3.2× reduction in memory requirement during inference.
- **Key Talking Point:** *"The core outcome of this project is that we achieved 76.5% of the 7B teacher's performance with a 1.5B student model while reducing storage and VRAM footprint by nearly 80%."*

### Slide 3: Problem Statement & Engineering Motivation
- **The Challenge:** 7B+ LLMs deliver high domain accuracy for incident root-cause analysis (RCA), but deploying them across edge pods or developer instances requires 14GB+ disk storage and 10GB+ VRAM per instance.
- **The Solution:** Response distillation transfers specialized reasoning into an 81.4 MB LoRA adapter over a 1.5B base model.
- **Key Talking Point:** *"In production AIOps, edge latency and hosting costs are major constraints. Baseline 1.5B models give long-winded, generic chat tutorials. Distillation allows us to retain concise, high-accuracy tool calling and RCA summaries at a fraction of the cost."*

### Slide 4: End-to-End Distillation Pipeline Architecture
- **4-Stage Workflow:**
  1. **Teacher Specialization:** Fine-tune Qwen2.5-7B on gold AIOps labels (994 prompts, 2.05 min).
  2. **Response Generation:** Teacher generates synthetic reasoning outputs on 500 prompts.
  3. **Student Distillation:** Train Qwen2.5-1.5B via LoRA-BF16 on teacher outputs (3 epochs, 1.37 min).
  4. **Frozen Evaluation:** Evaluate Before, Teacher, and After models on 50 frozen holdout prompts.
- **Key Talking Point:** *"I designed an offline response distillation pipeline. This decoupled architecture meant we could iterate on the student model in under 1.5 minutes per training run."*

### Slide 5: Ablation study, why teacher domain tuning is essential
- **Crucial Finding (V1 vs V2):**
  - **V1 (Untuned Teacher):** Distilling from an untuned base 7B teacher failed (Student F1: 0.1263 → 0.1270).
  - **V2 (Tuned Teacher):** Domain-tuning the teacher first (Teacher F1: 0.4479) unlocked student learning (Student F1: 0.3427).
- **Key Talking Point:** *"A critical insight from my ablation experiments was that weak teachers produce weak students. Fine-tuning the 7B teacher on gold domain data first was the essential prerequisite for successful knowledge transfer."*

### Slide 6: Quantitative Performance Scorecard
- **Full Comparative Metrics Table:** Parameter size, disk footprint, Token F1, Token Recall, Peak VRAM, and Inference Speed.
- **Key Talking Point:** *"Here is the complete quantitative scorecard comparing all three models on identical benchmark conditions. Notice how the distilled student achieves an F1 of 0.3427 while requiring only 3.0 GB of VRAM."*

### Slide 7: Deep-Dive Evaluation & Prompt-Level Win/Loss Analysis
- **Stat Highlights:**
  - **35 / 50 Prompts (70%):** Distilled student improved over baseline.
  - **32 / 50 Prompts (64%):** Student moved significantly closer to Teacher.
  - **18 / 50 Prompts (36%):** Student matched or exceeded Teacher F1.
- **Key Talking Point:** *"On 70% of the held-out prompts, the distilled student beat the baseline student. Furthermore, the distribution shifted away from low-overlap responses toward concise, structured incident outputs."*

### Slides 8 & 9: Qualitative Proof of Work (Case Studies 1 & 2)
- **Case Study 1 (DevOps Task):** Demonstrates how baseline student outputs an unprompted generic tutorial, whereas distilled student matches the Teacher's concise tool recommendation format (`deploy` tool invocation).
- **Case Study 2 (AWS Incident Alert):** Highlights a dramatic **F1 jump from 0.0417 to 1.0000** on AWS S3 incident triage, where distilled student matches the Teacher's exact RCA summary style.
- **Key Talking Point:** *"These side-by-side examples clearly illustrate the qualitative transformation. Distillation completely removed verbose hallucinations and trained the model to output precise, actionable incident responses."*

### Slide 10: Training Infrastructure & Hyperparameter Setup
- **Compute Setup:** 2× NVIDIA H200 NVL GPUs (~141 GB VRAM per GPU).
- **LoRA Config:** r=16, alpha=32, BF16 precision, LR=2e-4, 3 epochs, max_seq_length=1024.
- **Key Talking Point:** *"The training infrastructure utilized 2x H200 GPUs with LoRA rank 16 in BF16 precision, keeping training memory under 15 GB VRAM and training time under 2 minutes."*

### Slide 11: Production Deployment Strategy & Operational Tradeoffs
- **When to Deploy Distilled 1.5B:** Edge pods, high-concurrency microservices, real-time alert routing (~79.7% infrastructure cost savings).
- **When to Retain 7B Teacher:** Centralized fallback clusters, complex multi-hop troubleshooting where +0.10 F1 margin is critical.
- **Key Talking Point:** *"For production engineering, this offers a flexible deployment matrix: run the distilled 1.5B model at the edge for 80% of routine incidents, and route complex edge cases to the 7B teacher endpoint."*

### Slide 12: Engineering Rigor, Reproducibility & Deliverables
- **Deliverables:** Modular codebase (`src/`), reproducible shell runners (`run_strengthen_v2.sh`), 100% frozen holdout integrity, and Hugging Face upload readiness (`upload_to_hf.py`).
- **Key Talking Point:** *"The entire project is structured for 100% auditability and reproducibility, with clean script separation and automated evaluation suites."*

---

## File Location
The `.pptx` presentation is saved at:
`/home/adminuser/aiops_pocs/QWEN_7B_DISTILLING_1.5B/AIOps_Qwen_7B_to_1.5B_Distillation_Proof_of_Work.pptx`
