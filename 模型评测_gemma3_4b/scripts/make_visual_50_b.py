# -*- coding: utf-8 -*-
"""第二批图文题集：从 dataset_visual.json 中剔除第一批 dataset_visual_50.json 已跑题号，
剩余物理 50、化学 50 写入 dataset_visual_50_b.json，保持原洗牌顺序，保证零重叠。"""
import json, os
from collections import Counter

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测"
vis = json.load(open(os.path.join(BASE, "dataset_visual.json"), encoding="utf-8"))
run50 = json.load(open(os.path.join(BASE, "dataset_visual_50.json"), encoding="utf-8"))
run_ids = {q["id"] for q in run50}

remaining = [q for q in vis if q["id"] not in run_ids]
phy = [q for q in remaining if q["subject"] == "physics"]
chem = [q for q in remaining if q["subject"] == "chemistry"]

# 防御：若某科超过 50，只取前 50；不足则告警
phy = phy[:50]
chem = chem[:50]
out = phy + chem

# 重叠复检
out_ids = {q["id"] for q in out}
assert not (out_ids & run_ids), "存在与第一批重复的题号！"
assert len(phy) == 50 and len(chem) == 50, f"题量不足：物理 {len(phy)} 化学 {len(chem)}"

dst = os.path.join(BASE, "dataset_visual_50_b.json")
json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

print("第二批题集:", dst)
print("总数:", len(out), Counter(q["subject"] for q in out), Counter(q["question_type"] for q in out))
print("与第一批重叠:", len(out_ids & run_ids))
print("物理题号样例:", [q["id"] for q in phy[:3]])
print("化学题号样例:", [q["id"] for q in chem[:3]])
