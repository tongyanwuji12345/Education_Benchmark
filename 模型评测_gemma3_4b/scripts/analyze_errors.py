# -*- coding: utf-8 -*-
"""只读分析：从全量日志统计错题形态，辅助判断准确率低的原因。不改原始文件。"""
import json
import os
from collections import Counter

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测"
JSONL = os.path.join(BASE, "results", "run_full_20261118_145633.jsonl")

rows = []
with open(JSONL, encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if line:
            rows.append(json.loads(line))

print("总题数:", len(rows))

# 1. 状态计数
status = Counter(r["score_status"] for r in rows)
print("状态分布:", dict(status))

# 2. 分科对错
for subj in ["chemistry", "physics"]:
    sub = [r for r in rows if r["subject"] == subj]
    ok = sum(1 for r in sub if r["is_correct"])
    print(f"{subj}: 对 {ok}/{len(sub)}")

# 3. 错题模型答案长度分布（按题型）
wrong = [r for r in rows if not r["is_correct"]]
print("\n错题总数:", len(wrong))
for qt in ["single_choice", "multiple_choice"]:
    w = [r for r in wrong if r["question_type"] == qt]
    len_dist = Counter(len(r["model_answer"]) for r in w)
    print(f"  {qt} 错题 {len(w)}，模型答案字母个数分布: {dict(sorted(len_dist.items()))}")

# 4. 模型答案字母频次（全部题）
letter_counter = Counter()
for r in rows:
    for a in r["model_answer"]:
        letter_counter[a] += 1
print("\n模型答案字母频次:", dict(sorted(letter_counter.items())))

# 5. 多选错题：漏选 / 多选 / 部分交集 / 完全不符
print("\n多选错题明细:")
for r in rows:
    if r["question_type"] == "multiple_choice" and not r["is_correct"]:
        gold = set(r["gold_answer"])
        pred = set(r["model_answer"])
        if not pred:
            kind = "空答案"
        elif pred < gold:
            kind = "漏选"
        elif gold < pred:
            kind = "多选"
        elif pred & gold:
            kind = "部分交集"
        else:
            kind = "完全不符"
        print(f"  {r['id']} gold={sorted(gold)} pred={sorted(pred)} -> {kind}")

# 6. 单选错题：模型选了几个字母（>1 说明把单选当多选）
single_wrong = [r for r in wrong if r["question_type"] == "single_choice"]
multi_pick = [r for r in single_wrong if len(r["model_answer"]) > 1]
print(f"\n单选错题 {len(single_wrong)}，其中模型选了多个字母: {len(multi_pick)}")

# 7. 抽样 8 条错题看题干与答案（化学/物理各半）
print("\n错题抽样:")
for subj in ["chemistry", "physics"]:
    w = [r for r in wrong if r["subject"] == subj][:4]
    for r in w:
        stem = r["stem"].replace("\n", " ")[:60]
        print(f"  [{subj}] {r['id']} gold={''.join(r['gold_answer'])} pred={''.join(r['model_answer'])} | {stem}")
