import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_VOLUME = os.environ.get("AIOPS_DATA_ROOT", "/data")

HF_CACHE_DIR = os.path.join(DATA_VOLUME, "huggingface_cache")
DATA_DIR = os.path.join(DATA_VOLUME, "aiops_distill_7b_to_1_5b_data")
CHECKPOINTS_DIR = os.path.join(DATA_VOLUME, "aiops_distill_7b_to_1_5b_checkpoints")
RESULTS_DIR = os.path.join(BASE_DIR, "results")
DOCS_DIR = os.path.join(BASE_DIR, "docs")

# Reuse frozen AIOps mix from 72B PoC (prompts only; never train on test)
SOURCE_TRAIN_JSONL = os.path.join(DATA_VOLUME, "aiops_llm_poc_72b_data", "aiops_mix_train_5k.jsonl")
SOURCE_TEST_JSONL = os.path.join(DATA_VOLUME, "aiops_llm_poc_72b_data", "aiops_mix_test_100.jsonl")

os.makedirs(HF_CACHE_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(CHECKPOINTS_DIR, exist_ok=True)
os.makedirs(os.path.join(RESULTS_DIR, "metrics"), exist_ok=True)
os.makedirs(os.path.join(RESULTS_DIR, "eval"), exist_ok=True)
os.makedirs(os.path.join(RESULTS_DIR, "logs"), exist_ok=True)
os.makedirs(os.path.join(RESULTS_DIR, "ablations"), exist_ok=True)
os.makedirs(os.path.join(DOCS_DIR, "comparisons"), exist_ok=True)

os.environ["HF_HOME"] = HF_CACHE_DIR
os.environ["TRANSFORMERS_CACHE"] = HF_CACHE_DIR
os.environ["HF_DATASETS_CACHE"] = HF_CACHE_DIR

TEACHER_MODEL_ID = "Qwen/Qwen2.5-7B-Instruct"
STUDENT_MODEL_ID = "Qwen/Qwen2.5-1.5B-Instruct"

SEED = 42
DISTILL_PROMPT_COUNT = 1000
EVAL_COUNT = 50

TEACHER_MAX_NEW_TOKENS = 256
TEACHER_TEMPERATURE = 0.3
TEACHER_DO_SAMPLE = False

LEARNING_RATE = 2e-4
NUM_EPOCHS = 3
PER_DEVICE_TRAIN_BATCH_SIZE = 4
GRADIENT_ACCUMULATION_STEPS = 8  # effective batch = 32
MAX_SEQ_LENGTH = 1024
LORA_R = 16
LORA_ALPHA = 32
LORA_DROPOUT = 0.05
LORA_TARGET_MODULES = [
    "q_proj", "k_proj", "v_proj", "o_proj",
    "gate_proj", "up_proj", "down_proj",
]

PROMPTS_JSONL = os.path.join(DATA_DIR, "distill_prompts_1k.jsonl")
TEACHER_GEN_JSONL = os.path.join(DATA_DIR, "teacher_generations.jsonl")
DISTILL_TRAIN_JSONL = os.path.join(DATA_DIR, "distill_train.jsonl")
EVAL_JSONL = os.path.join(DATA_DIR, "eval_holdout_50.jsonl")
MANIFEST_FILE = os.path.join(DATA_DIR, "distill_manifest.json")

ADAPTER_DIR = os.path.join(CHECKPOINTS_DIR, "lora_bf16_qwen2.5_1.5b_distill_adapter")
TMP_TRAIN_DIR = os.path.join(CHECKPOINTS_DIR, "tmp_student_lora")

EVAL_TEACHER_FILE = os.path.join(RESULTS_DIR, "eval", "eval_teacher_7b_tuned.json")
EVAL_STUDENT_BEFORE_FILE = os.path.join(RESULTS_DIR, "eval", "eval_student_1.5b_before.json")
EVAL_STUDENT_AFTER_FILE = os.path.join(RESULTS_DIR, "eval", "eval_student_1.5b_after.json")
SIZE_SPEED_FILE = os.path.join(RESULTS_DIR, "metrics", "size_speed_metrics.json")
TRAIN_METRICS_FILE = os.path.join(RESULTS_DIR, "metrics", "train_student_metrics.json")
COMPARISON_REPORT = os.path.join(DOCS_DIR, "archive", "distillation_comprehensive_report.md")
LOGS_DIR = os.path.join(RESULTS_DIR, "logs")

SYSTEM_PROMPT = (
    "You are an AIOps incident assistant. Given operational symptoms, alerts, "
    "logs, or questions, identify root causes and provide concrete remediation steps."
)
