# training/lora_pipeline.py
# LoRA/QLoRA fine-tuning pipeline for the Local English AI.
#
# IMPORTANT: Requires GPU inference to be working.
# Will NOT run correctly until RTX 4060 CUDA issue is resolved.
#
# Prerequisites (install when ready):
#   pip install transformers peft trl bitsandbytes accelerate datasets
#
# Usage:
#   python training/lora_pipeline.py --step prepare
#   python training/lora_pipeline.py --step train
#   python training/lora_pipeline.py --step evaluate --adapter training/adapters/lora_v1
#   python training/lora_pipeline.py --step all

import sys, json, logging
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
logger = logging.getLogger(__name__)

LORA_CONFIG = {
    "base_model": "Qwen/Qwen2.5-7B-Instruct",
    "adapter_output_dir": "training/adapters/lora_v1",
    "dataset_path": "training/dataset_chat_latest.jsonl",
    "lora_r": 8,
    "lora_alpha": 16,
    "lora_dropout": 0.05,
    "target_modules": ["q_proj", "v_proj"],
    "max_seq_length": 2048,
    "num_train_epochs": 3,
    "per_device_train_batch_size": 1,
    "gradient_accumulation_steps": 4,
    "learning_rate": 2e-4,
    "warmup_steps": 10,
    "save_steps": 50,
    "logging_steps": 10,
    "load_in_4bit": True,
    "min_quality_score": 0.7,
    "min_examples": 50,
}

EVAL_PROMPTS = [
    {"prompt": "Generate a B1 reading passage about technology in 200 words.",
     "check": lambda r: len(r) > 100 and "technology" in r.lower()},
    {"prompt": "Explain the difference between past simple and present perfect.",
     "check": lambda r: "past" in r.lower() and len(r) > 50},
    {"prompt": "What does 'absorb' mean in context: 'Plants absorb sunlight.'",
     "check": lambda r: len(r) > 20},
]
EVAL_PASS_THRESHOLD = 0.7


def prepare_dataset(min_quality: float = None, approved_only: bool = True):
    from data.database import export_training_jsonl, get_training_stats
    min_q = min_quality or LORA_CONFIG["min_quality_score"]
    stats = get_training_stats()
    approved = stats.get("approved", 0)
    print(f"Training dataset: {stats.get('total',0)} total, {approved} approved")
    if approved < LORA_CONFIG["min_examples"]:
        print(f"WARNING: Only {approved} approved. Need {LORA_CONFIG['min_examples']} minimum.")
        return None
    out = Path("training/dataset_chat_latest.jsonl")
    result = export_training_jsonl(approved_only=approved_only,
                                   fmt="chat", min_quality_score=min_q,
                                   output_path=str(out))
    print(f"Exported {result.get('total',0)} examples to {out}")
    return out


def run_lora_training(dataset_path=None):
    """QLoRA training. Requires CUDA + transformers peft trl bitsandbytes accelerate datasets"""
    try:
        import torch
        from transformers import (AutoModelForCausalLM, AutoTokenizer,
                                   TrainingArguments, BitsAndBytesConfig)
        from peft import LoraConfig, get_peft_model, TaskType
        from trl import SFTTrainer
        from datasets import load_dataset
    except ImportError as e:
        print(f"Missing: {e}\npip install transformers peft trl bitsandbytes accelerate datasets")
        return None
    if not torch.cuda.is_available():
        print("ERROR: CUDA not available. Resolve RTX 4060 CUDA issue first.")
        return None
    ds_path = dataset_path or Path(LORA_CONFIG["dataset_path"])
    if not ds_path.exists():
        print(f"Dataset not found: {ds_path}. Run --step prepare first.")
        return None
    dataset = load_dataset("json", data_files=str(ds_path), split="train")
    print(f"Loaded {len(dataset)} examples")
    tokenizer = AutoTokenizer.from_pretrained(
        LORA_CONFIG["base_model"], trust_remote_code=True)
    tokenizer.pad_token = tokenizer.eos_token
    bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                              bnb_4bit_compute_dtype=torch.float16,
                              bnb_4bit_use_double_quant=True)
    model = AutoModelForCausalLM.from_pretrained(
        LORA_CONFIG["base_model"], quantization_config=bnb,
        device_map="auto", trust_remote_code=True)
    lora_cfg = LoraConfig(r=LORA_CONFIG["lora_r"], lora_alpha=LORA_CONFIG["lora_alpha"],
                          lora_dropout=LORA_CONFIG["lora_dropout"],
                          target_modules=LORA_CONFIG["target_modules"],
                          task_type=TaskType.CAUSAL_LM, bias="none")
    model = get_peft_model(model, lora_cfg)
    model.print_trainable_parameters()
    adapter_dir = Path(LORA_CONFIG["adapter_output_dir"])
    adapter_dir.mkdir(parents=True, exist_ok=True)
    args = TrainingArguments(
        output_dir=str(adapter_dir),
        num_train_epochs=LORA_CONFIG["num_train_epochs"],
        per_device_train_batch_size=LORA_CONFIG["per_device_train_batch_size"],
        gradient_accumulation_steps=LORA_CONFIG["gradient_accumulation_steps"],
        learning_rate=LORA_CONFIG["learning_rate"],
        warmup_steps=LORA_CONFIG["warmup_steps"],
        save_steps=LORA_CONFIG["save_steps"],
        logging_steps=LORA_CONFIG["logging_steps"],
        fp16=True, report_to="none", dataloader_num_workers=0)
    SFTTrainer(model=model, args=args, train_dataset=dataset,
               tokenizer=tokenizer,
               max_seq_length=LORA_CONFIG["max_seq_length"]).train()
    model.save_pretrained(str(adapter_dir))
    tokenizer.save_pretrained(str(adapter_dir))
    print(f"Adapter saved: {adapter_dir}")
    return adapter_dir


def evaluate_adapter(adapter_path=None):
    """Compare adapter vs base on eval prompts."""
    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline
        from peft import PeftModel
    except ImportError as e:
        return {"error": str(e), "passed": False}
    ap = Path(adapter_path) if adapter_path else Path(LORA_CONFIG["adapter_output_dir"])
    if not ap.exists():
        return {"error": f"Adapter not found: {ap}", "passed": False}
    tokenizer = AutoTokenizer.from_pretrained(
        LORA_CONFIG["base_model"], trust_remote_code=True)
    base = AutoModelForCausalLM.from_pretrained(
        LORA_CONFIG["base_model"], device_map="auto", trust_remote_code=True)
    adapted = PeftModel.from_pretrained(base, str(ap))
    adapted.eval()
    pipe = pipeline("text-generation", model=adapted, tokenizer=tokenizer,
                    max_new_tokens=300, temperature=0.3)
    results, passed = [], 0
    for ep in EVAL_PROMPTS:
        try:
            out = pipe(ep["prompt"])[0]["generated_text"]
            ok = ep["check"](out)
            results.append({"prompt": ep["prompt"][:60], "passed": ok, "output": out[:200]})
            if ok:
                passed += 1
        except Exception as ex:
            results.append({"prompt": ep["prompt"][:60], "passed": False, "error": str(ex)})
    rate = passed / len(EVAL_PROMPTS)
    overall = rate >= EVAL_PASS_THRESHOLD
    print(f"Eval: {passed}/{len(results)} ({rate:.0%}) — {'PASS' if overall else 'FAIL'}")
    return {"pass_rate": rate, "passed": overall, "results": results, "adapter": str(ap)}


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="LoRA/QLoRA fine-tuning pipeline")
    p.add_argument("--step", choices=["prepare", "train", "evaluate", "all"],
                   default="prepare")
    p.add_argument("--adapter", default=None)
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO)
    ds = None
    if args.step in ("prepare", "all"):
        ds = prepare_dataset()
        if ds is None:
            sys.exit(1)
    adapter = None
    if args.step in ("train", "all"):
        adapter = run_lora_training(ds)
        if adapter is None:
            sys.exit(1)
    if args.step == "evaluate":
        print(json.dumps(evaluate_adapter(args.adapter), indent=2, default=str))
    if args.step == "all" and adapter:
        r = evaluate_adapter(adapter)
        if not r.get("passed"):
            print("Adapter failed evaluation. Do not deploy.")
            sys.exit(1)
        print(f"Adapter passed. Deploy from: {adapter}")