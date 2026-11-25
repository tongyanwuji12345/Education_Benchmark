# -*- coding: utf-8 -*-
"""从图文题池 visual_pool.json 剔除第一批、第二批已跑的 200 道，
生成剩余题集 dataset_visual_rest.json，保证与已跑题目零重叠。"""
import json, os
from collections import Counter

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测"
pool = json.load(open(os.path.join(BASE, "visual_pool.json"), encoding="utf-8"))
d1 = json.load(open(os.path.join(BASE, "dataset_visual_50.json"), encoding="utf-8"))
d2 = json.load(open(os.path.join(BASE, "dataset_visual_50_b.json"), encoding="utf-8"))
done = {q["id"] for q in d1} | {q["id"] for q in d2}

# 保持题池原有顺序：物理在前、化学在后
pool_items = pool["physics"] + pool["chemistry"]
remaining = [q for q in pool_items if q["id"] not in done]

# 复检：与已跑集合零重叠
rest_ids = {q["id"] for q in remaining}
assert not (rest_ids & done), f"存在重复题号：{rest_ids & done}"
assert len(rest_ids) == len(remaining), "剩余题集内部存在重复 id"

dst = os.path.join(BASE, "dataset_visual_rest.json")
json.dump(remaining, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

print("剩余题集:", dst)
print("总数:", len(remaining))
print("分科:", dict(Counter(q["subject"] for q in remaining)))
print("分题型:", dict(Counter(q["question_type"] for q in remaining)))
print("与已跑 200 道重叠:", len(rest_ids & done))
print("物理样例:", [q["id"] for q in remaining if q["subject"] == "physics"][:3])
print("化学样例:", [q["id"] for q in remaining if q["subject"] == "chemistry"][:3])
