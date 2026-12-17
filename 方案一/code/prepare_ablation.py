"""Prepare expanded epochs matching the team's fivefold minority-type sampling."""
import argparse
import hashlib
import json
import random
from pathlib import Path

TYPES = ("single_choice", "multiple_choice", "fill_blank")
MODES = {"baseline": (), "multi_only": ("multiple_choice",),
         "fill_only": ("fill_blank",), "both": ("multiple_choice", "fill_blank")}


def allocate(counts, mode, factor):
    """Repeat each selected minority example exactly five times including the original."""
    if factor != 5:
        raise ValueError("Team configuration requires exactly five copies per selected question")
    return {k: counts[k] * (5 if k in MODES[mode] else 1) for k in TYPES}


def build_epoch(rows, mode, factor, seed):
    rng = random.Random(seed)
    groups = {k: [r for r in rows if r["question_type"] == k] for k in TYPES}
    counts = {k: len(groups[k]) for k in TYPES}
    if any(not n for n in counts.values()):
        raise ValueError("Training data must contain all three types")
    quotas = allocate(counts, mode, factor)
    epoch, unique = [], {}
    for k in TYPES:
        group, quota = groups[k], quotas[k]
        selected = group * (5 if k in MODES[mode] else 1)
        epoch.extend(selected)
        unique[k] = len({r["id"] for r in selected})
    rng.shuffle(epoch)
    return epoch, counts, quotas, unique


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--train", type=Path, default=Path(__file__).resolve().parent.parent / "m5微调数据" / "train.json")
    p.add_argument("--mode", choices=MODES, required=True)
    p.add_argument("--factor", type=float, default=5, help="Team-configured five copies per selected minority example")
    p.add_argument("--seed", type=int, default=66)
    p.add_argument("--epoch", type=int, default=1)
    p.add_argument("--output", type=Path, help="Optional JSON output; omitted means dry run")
    args = p.parse_args()
    if args.factor != 5:
        p.error("Team configuration requires --factor 5")
    if args.epoch < 1:
        p.error("--epoch must be positive")
    raw = args.train.read_bytes()
    rows = json.loads(raw)
    if not isinstance(rows, list) or any(not isinstance(r, dict) or
        not all(k in r for k in ("id", "question_type", "prompt", "target")) or
        r["question_type"] not in TYPES for r in rows):
        p.error("Invalid train schema or question type")
    if len({r["id"] for r in rows}) != len(rows):
        p.error("Duplicate train IDs")
    effective_seed = args.seed + args.epoch - 1
    epoch, counts, quotas, unique = build_epoch(rows, args.mode, args.factor, effective_seed)
    result = {"mode": args.mode, "factor": args.factor, "seed": args.seed,
              "epoch": args.epoch, "effective_seed": effective_seed,
              "source": str(args.train.resolve()), "source_sha256": hashlib.sha256(raw).hexdigest(),
              "total": len(epoch), "original_by_type": counts, "epoch_by_type": quotas,
              "unique_ids_by_type": unique, "repeat_count": len(epoch) - sum(unique.values())}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(epoch, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        result["output"] = str(args.output.resolve())
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
