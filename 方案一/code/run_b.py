"""Train one mT5 resampling ablation and score every development question.

Example: python B_题型重采样/run_b.py --mode multi_only
Requires the project's local google/mt5-small checkpoint and m5微调数据.
"""
import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import random
import re
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer, Adafactor

from prepare_ablation import build_epoch

ROOT = Path(__file__).resolve().parent.parent
MODEL = ROOT / "models" / "google-mt5-small"
DATA = ROOT / "m5微调数据"
TYPES = ("single_choice", "multiple_choice", "fill_blank")
ANOMALIES = ("not_attempted", "missing_prediction", "request_failed", "parse_error", "invalid_format")


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def normalize(text):
    return unicodedata.normalize("NFKC", text).strip()


def blank_match(pred, accepted):
    # Strict provisional NFKC + strip only. Teacher's math equivalence rule is pending.
    return normalize(pred) in {normalize(value) for value in accepted}


def char_bleu1(pred, references):
    """Documented exploratory character unigram precision with brevity penalty."""
    actual = list(normalize(pred).replace(" ", ""))
    if not actual:
        return 0.0
    options = [list(normalize(x).replace(" ", "")) for x in references]
    scores = []
    for reference in options:
        overlap = sum((Counter(actual) & Counter(reference)).values())
        precision = overlap / len(actual)
        bp = math.exp(min(0, 1 - len(reference) / len(actual)))
        scores.append(bp * precision)
    return max(scores, default=0.0)


def parse_prediction(text, row):
    decoder = json.JSONDecoder()
    payload = None
    for index, char in enumerate(text):
        if char not in "{[":
            continue
        try:
            candidate, _ = decoder.raw_decode(text, index)
        except ValueError:
            continue
        if isinstance(candidate, dict) and "prediction" in candidate:
            payload = candidate
            break
        if isinstance(candidate, list):
            payload = {"prediction": candidate}
            break
    if payload is None:
        return None, "parse_error"
    if not isinstance(payload, dict) or "prediction" not in payload:
        return None, "invalid_format"
    prediction = payload["prediction"]
    if not isinstance(prediction, list) or not prediction:
        return None, "missing_prediction" if prediction in (None, []) else "invalid_format"
    if any(not isinstance(x, str) or not x.strip() for x in prediction):
        return None, "invalid_format"
    kind = row["question_type"]
    if kind == "fill_blank":
        # Different blank count is a valid but wrong answer per team config.
        return prediction, None
    legal = set(re.findall(r"(?m)^([A-Z])\.\s", row["prompt"]))
    if not legal or any(x not in legal for x in prediction) or len(set(prediction)) != len(prediction):
        return None, "invalid_format"
    if kind == "single_choice" and len(prediction) != 1:
        return None, "invalid_format"
    return prediction, None


def score_one(prediction, reason, key):
    if reason:
        return None, reason, None
    kind = key["question_type"]
    if kind == "single_choice":
        match = prediction == key["canonical_prediction"]
    elif kind == "multiple_choice":
        match = set(prediction) == set(key["canonical_prediction"])
    else:
        accepted = key.get("accepted_per_blank")
        if not accepted:
            accepted = [[x] for x in key["canonical_prediction"]]
        match = all(blank_match(x, choices) for x, choices in zip(prediction, accepted))
        match = match and len(prediction) == len(accepted)
        bleu = sum(char_bleu1(x, choices) for x, choices in zip(prediction, accepted)) / len(accepted)
        return int(match), None if match else "incorrect", bleu
    if match:
        return 1, None, None
    if kind == "multiple_choice":
        expected, actual = set(key["canonical_prediction"]), set(prediction)
        why = "missing_and_extra_options" if expected - actual and actual - expected else (
            "missing_options" if expected - actual else "extra_options")
        return 0, why, None
    return 0, "incorrect", None


def summary_for(records, rows):
    by_type, anomaly = {}, Counter()
    for kind in TYPES:
        segment = [(r, row) for r, row in zip(records, rows) if row["question_type"] == kind]
        attempted = sum(r["loss_reason"] != "not_attempted" for r, _ in segment)
        valid = sum(r["score"] is not None for r, _ in segment)
        correct = sum(r["score"] == 1 for r, _ in segment)
        by_type[kind] = {"expected": len(segment), "attempted": attempted, "valid": valid,
                         "correct": correct, "incorrect": valid - correct,
                         "anomalies": len(segment) - valid,
                         "accuracy": correct / valid if valid else None}
    for r in records:
        if r["loss_reason"] in ANOMALIES:
            anomaly[r["loss_reason"]] += 1
    valid = sum(v["valid"] for v in by_type.values())
    correct = sum(v["correct"] for v in by_type.values())
    scores = [v["accuracy"] for v in by_type.values()]
    bleu_values = [r["fill_bleu1_char"] for r in records if "fill_bleu1_char" in r]
    return {"expected": len(rows), "attempted": sum(v["attempted"] for v in by_type.values()),
            "valid": valid, "correct": correct, "incorrect": valid - correct,
            "anomalies": len(rows) - valid, "coverage": valid / len(rows),
            "anomaly_rate": (len(rows) - valid) / len(rows),
            "accuracy": correct / valid if valid else None,
            "macro_by_type": sum(scores) / 3 if all(x is not None for x in scores) else None,
            "fill_bleu1_char_provisional": sum(bleu_values) / len(bleu_values) if bleu_values else None,
            "by_type": by_type, "anomaly_by_reason": dict(anomaly)}


def evaluate(model, tokenizer, rows, keys, args, run_id, epoch, output):
    model.eval()
    records = []
    start = time.monotonic()
    with torch.inference_mode():
        for i, row in enumerate(rows):
            try:
                encoded = tokenizer(row["prompt"], truncation=True,
                                    max_length=args.max_input_tokens, return_tensors="pt")
                encoded = {key: value.to(args.device) for key, value in encoded.items()}
                output_ids = model.generate(**encoded, max_new_tokens=args.max_new_tokens,
                                            num_beams=1, do_sample=False)
                text = tokenizer.decode(output_ids[0], skip_special_tokens=True)
                prediction, reason = parse_prediction(text, row)
            except Exception as exc:
                text = ""
                prediction, reason = None, "request_failed"
                print("PREDICTION_ERROR", row["id"], repr(exc), flush=True)
            score, loss_reason, bleu = score_one(prediction, reason, keys[row["id"]])
            record = {"id": row["id"], "prediction": prediction, "score": score,
                      "loss_reason": loss_reason, "raw_output": text}
            if bleu is not None:
                record["fill_bleu1_char"] = bleu
            records.append(record)
            if (i + 1) % 100 == 0:
                print("DEV_PROGRESS", run_id, epoch, i + 1, len(rows), flush=True)
    result = {"model_id": "google/mt5-small", "model_version": args.model_revision,
              "run_id": run_id, "split": "dev", "epoch": epoch,
              "config": {"mode": args.mode, "factor": args.factor, "seed": args.seed,
                         "max_input_tokens": args.max_input_tokens, "max_new_tokens": args.max_new_tokens,
                         "scoring": "provisional NFKC+strip EM; character BLEU-1 exploratory"},
              "summary": summary_for(records, rows), "prediction_seconds": round(time.monotonic() - start, 2),
              "predictions": records}
    dump(output, result)
    print("DEV_RESULT", json.dumps({"path": str(output), "summary": result["summary"]}, ensure_ascii=False), flush=True)
    model.train()
    return result["summary"]


def lengths_report(tokenizer, rows, args, directory):
    over_input, over_target = [], []
    for index, row in enumerate(rows, 1):
        input_length = len(tokenizer(row["prompt"], add_special_tokens=True)["input_ids"])
        target_length = len(tokenizer(row["target"], add_special_tokens=True)["input_ids"])
        if input_length > args.max_input_tokens:
            over_input.append({"id": row["id"], "tokens": input_length})
        if target_length > args.max_target_tokens:
            over_target.append({"id": row["id"], "tokens": target_length})
        if index % 2500 == 0:
            print("LENGTH_PROGRESS", index, len(rows), flush=True)
    report = {"max_input_tokens": args.max_input_tokens, "max_target_tokens": args.max_target_tokens,
              "input_truncated": over_input, "target_truncated": over_target,
              "total_checked": len(rows)}
    dump(directory / "train_length_report.json", report)
    print("LENGTH_REPORT", len(over_input), len(over_target), flush=True)
    if over_target:
        raise ValueError("Target truncation detected; adjust agreed target length before training")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", required=True, choices=("multi_only", "fill_only"))
    parser.add_argument("--factor", type=float, default=5.0)
    parser.add_argument("--seed", type=int, default=66)
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--max-input-tokens", type=int, default=1024)
    parser.add_argument("--max-target-tokens", type=int, default=128)
    parser.add_argument("--max-new-tokens", type=int, default=128)
    parser.add_argument("--gradient-accumulation", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=0.001)
    parser.add_argument("--train-limit", type=int, default=0, help="Explicit pilot only; 0 means full 9,999 items")
    parser.add_argument("--dev-limit", type=int, default=0, help="Explicit pilot only; 0 means full dev")
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "B_题型重采样" / "runs")
    parser.add_argument("--data-dir", type=Path, default=DATA)
    parser.add_argument("--model-dir", type=Path, default=MODEL)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    parser.add_argument("--model-revision", default="73fb5dbe4756edadc8fbe8c769b0a109493acf7a")
    args = parser.parse_args()
    if args.factor != 5 or args.epochs < 1 or args.gradient_accumulation < 1:
        parser.error("Invalid factor/epochs/gradient-accumulation")
    if args.device == "auto":
        args.device = "cuda" if torch.cuda.is_available() else "cpu"
    if args.device == "cuda" and not torch.cuda.is_available():
        parser.error("CUDA requested but no compatible GPU is available")
    torch.set_num_threads(args.threads)
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    random.seed(args.seed)
    rows = json.loads((args.data_dir / "train.json").read_text(encoding="utf-8"))
    dev = json.loads((args.data_dir / "dev.json").read_text(encoding="utf-8"))
    keys = {r["id"]: r for r in json.loads((args.data_dir / "评分键" / "dev.json").read_text(encoding="utf-8"))}
    if set(keys) != {r["id"] for r in dev}:
        raise ValueError("Development answer key IDs do not match dev IDs")
    if args.dev_limit:
        # Even pilot dev must include all three question types, in original order.
        selected = {r["id"] for r in dev[:args.dev_limit]}
        for kind in TYPES:
            selected.add(next(r["id"] for r in dev if r["question_type"] == kind))
        dev = [r for r in dev if r["id"] in selected]
    run_id = f"B_{args.mode}_seed{args.seed}_x{args.factor:g}_train{args.train_limit or len(rows)}_dev{len(dev)}_input{args.max_input_tokens}"
    directory = args.output_dir / run_id
    if directory.exists():
        raise FileExistsError(f"Run already exists: {directory}; use a new output directory to preserve results")
    directory.mkdir(parents=True)
    dump(directory / "config.json", {**{key: str(value) if isinstance(value, Path) else value
                                      for key, value in vars(args).items()},
        "train_sha256": hashlib.sha256((args.data_dir / "train.json").read_bytes()).hexdigest(),
        "dev_ids": len(dev), "device": args.device, "run_id": run_id,
        "python": sys.version, "torch": torch.__version__,
        "transformers": importlib.metadata.version("transformers"),
        "tokenizers": importlib.metadata.version("tokenizers")})
    print("START", run_id, "device=" + args.device, flush=True)
    tokenizer = AutoTokenizer.from_pretrained(str(args.model_dir), use_fast=False, local_files_only=True)
    lengths_report(tokenizer, rows, args, directory)
    model = AutoModelForSeq2SeqLM.from_pretrained(str(args.model_dir), local_files_only=True)
    model.to(args.device)
    model.train()
    optimizer = Adafactor(model.parameters(), lr=args.learning_rate, scale_parameter=False,
                         relative_step=False, warmup_init=False)
    epoch_results = []
    for epoch_num in range(1, args.epochs + 1):
        epoch, counts, quotas, unique = build_epoch(rows, args.mode, args.factor,
                                                    args.seed + epoch_num - 1)
        if args.train_limit:
            # Preserve minority examples in pilot even when the full shuffle begins with single choice.
            required = [next(r for r in epoch if r["question_type"] == k) for k in TYPES]
            epoch = required + [r for r in epoch if r["id"] not in {x["id"] for x in required}][:max(0, args.train_limit - 3)]
        dump(directory / f"epoch{epoch_num}_sampling.json", {
            "source_by_type": counts, "full_epoch_by_type": quotas,
            "full_epoch_unique": unique, "used_by_type": dict(Counter(x["question_type"] for x in epoch)),
            "used": len(epoch), "seed": args.seed + epoch_num - 1})
        start = time.monotonic()
        optimizer.zero_grad(set_to_none=True)
        for step, row in enumerate(epoch, 1):
            x = tokenizer(row["prompt"], truncation=True,
                          max_length=args.max_input_tokens, return_tensors="pt")
            y = tokenizer(row["target"], truncation=True,
                          max_length=args.max_target_tokens, return_tensors="pt").input_ids
            x = {key: value.to(args.device) for key, value in x.items()}
            y = y.to(args.device)
            # Properly normalize the last incomplete accumulation group.
            group_size = min(args.gradient_accumulation,
                             len(epoch) - ((step - 1) // args.gradient_accumulation) * args.gradient_accumulation)
            loss = model(**x, labels=y).loss
            (loss / group_size).backward()
            if step % args.gradient_accumulation == 0 or step == len(epoch):
                optimizer.step()
                optimizer.zero_grad(set_to_none=True)
            if step % 100 == 0 or step == len(epoch):
                print("TRAIN_PROGRESS", run_id, epoch_num, step, len(epoch),
                      "loss", round(loss.item(), 4), "seconds", round(time.monotonic() - start, 1), flush=True)
        checkpoint = directory / f"epoch{epoch_num}_model"
        model.save_pretrained(checkpoint, safe_serialization=True)
        tokenizer.save_pretrained(checkpoint)
        print("SAVED", str(checkpoint), flush=True)
        summary = evaluate(model, tokenizer, dev, keys, args, run_id, epoch_num,
                           directory / f"epoch{epoch_num}_dev_predictions.json")
        epoch_results.append({"epoch": epoch_num, "summary": summary})
        ranked = [r for r in epoch_results if r["summary"]["macro_by_type"] is not None]
        best = max(ranked, key=lambda r: r["summary"]["macro_by_type"])["epoch"] if ranked else None
        dump(directory / "result.json", {"run_id": run_id, "mode": args.mode,
             "completed_epochs": len(epoch_results), "planned_epochs": args.epochs,
             "best_epoch": best, "epochs": epoch_results,
             "note": "Development scores: strict provisional fill EM; exploratory character BLEU-1. Test not evaluated."})
    print("DONE", run_id, flush=True)


if __name__ == "__main__":
    main()
