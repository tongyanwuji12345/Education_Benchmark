# -*- coding: utf-8 -*-
import json, glob, os
d = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测\results"
path = sorted(glob.glob(os.path.join(d, "run_smoke_*.jsonl")))[-1]
print("日志文件:", os.path.basename(path))
rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
for i, r in enumerate(rows, 1):
    print("=" * 70)
    print(f"[{i}] {r['id']} | {r['subject']} | {r['question_type']} | 耗时 {r['latency_sec']}s")
    print("题干:", r["stem"])
    for k, v in r["options"].items():
        print(f"  {k}. {v}")
    print(f"金标答案: {''.join(r['gold_answer'])}  | 模型答案: {''.join(r['model_answer'])}  | 判定: {r['score_status']}")
    print("模型原始返回:", r["raw_output"])
