# -*- coding: utf-8 -*-
"""
从评测 JSONL 日志汇总指标，不重跑模型。
输出 summary.json 并在屏幕打印总体 / 分科 / 分题型结果，附人工复核清单。

用法：
  py -3.12 summarize.py --jsonl "results/run_smoke_xxx.jsonl"
  不传 --jsonl 时，自动取 results 目录下最新的一份 run_*.jsonl。
"""
import argparse
import json
import os
import glob
import statistics
import datetime

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库"
RESULTS_DIR = os.path.join(BASE, "评测", "results")


def load_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def metrics(rows):
    """算一组题的指标。"""
    planned = len(rows)
    failed = [r for r in rows if r["score_status"] == "failed"]
    returned = [r for r in rows if r["score_status"] != "failed"]
    correct = [r for r in rows if r["score_status"] == "correct"]
    wrong = [r for r in rows if r["score_status"] == "wrong"]
    invalid = [r for r in rows if r["score_status"] == "format_invalid"]
    lat = [r["latency_sec"] for r in rows if isinstance(r.get("latency_sec"), (int, float))]
    return {
        "planned": planned,
        "returned": len(returned),
        "failed": len(failed),
        "correct": len(correct),
        "wrong": len(wrong),
        "format_invalid": len(invalid),
        "acc_completed": round(len(correct) / len(returned), 4) if returned else None,
        "acc_end_to_end": round(len(correct) / planned, 4) if planned else None,
        "latency_mean": round(statistics.mean(lat), 3) if lat else None,
        "latency_median": round(statistics.median(lat), 3) if lat else None,
        "latency_max": round(max(lat), 3) if lat else None,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jsonl", default="")
    args = ap.parse_args()

    if args.jsonl:
        path = args.jsonl
    else:
        files = sorted(glob.glob(os.path.join(RESULTS_DIR, "run_*.jsonl")))
        if not files:
            print("results 目录下还没有日志文件。")
            return
        path = files[-1]

    rows = load_jsonl(path)
    overall = metrics(rows)
    by_subject = {
        "chemistry": metrics([r for r in rows if r["subject"] == "chemistry"]),
        "physics": metrics([r for r in rows if r["subject"] == "physics"]),
    }
    by_type = {
        "single_choice": metrics([r for r in rows if r["question_type"] == "single_choice"]),
        "multiple_choice": metrics([r for r in rows if r["question_type"] == "multiple_choice"]),
    }

    # 人工复核清单：错题、格式无效、失败题
    review = []
    for r in rows:
        if r["score_status"] != "correct":
            review.append({
                "id": r["id"],
                "subject": r["subject"],
                "question_type": r["question_type"],
                "score_status": r["score_status"],
                "gold_answer": r["gold_answer"],
                "model_answer": r["model_answer"],
                "stem": r["stem"],
                "raw_output": r["raw_output"],
                "error": r.get("error"),
            })

    summary = {
        "source_jsonl": os.path.basename(path),
        "run_id": rows[0]["run_id"] if rows else None,
        "model": rows[0]["model"] if rows else None,
        "prompt_version": rows[0]["prompt_version"] if rows else None,
        "temperature": rows[0]["temperature"] if rows else None,
        "generated_at": datetime.datetime.now().isoformat(),
        "overall": overall,
        "by_subject": by_subject,
        "by_type": by_type,
        "review_count": len(review),
        "review_list": review,
    }

    out_path = path.replace(".jsonl", ".summary.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    def show(title, m):
        if m["planned"] == 0:
            print(f"{title}: 无题")
            return
        print(f"{title}: 计划 {m['planned']} | 完成 {m['returned']} | 失败 {m['failed']} | "
              f"答对 {m['correct']} | 错 {m['wrong']} | 格式无效 {m['format_invalid']}")
        print(f"  已完成准确率 {m['acc_completed']} | 端到端正确率 {m['acc_end_to_end']} | "
              f"中位耗时 {m['latency_median']}s")

    print("===== 总体 =====")
    show("总体", overall)
    print("\n===== 分科 =====")
    show("化学", by_subject["chemistry"])
    show("物理", by_subject["physics"])
    print("\n===== 分题型 =====")
    show("单选", by_type["single_choice"])
    show("多选", by_type["multiple_choice"])
    print(f"\n需人工复核: {len(review)} 道")
    print(f"汇总已保存: {out_path}")


if __name__ == "__main__":
    main()
