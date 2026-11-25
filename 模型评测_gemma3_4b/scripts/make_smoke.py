# -*- coding: utf-8 -*-
"""抽 10 道代表题做小批试跑：化学单选 4、化学多选 2、物理单选 4。"""
import json, os

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库"
src = os.path.join(BASE, "评测", "dataset_eval.json")
dst = os.path.join(BASE, "评测", "dataset_smoke.json")

data = json.load(open(src, encoding="utf-8"))

chem_single = [x for x in data if x["subject"] == "chemistry" and x["question_type"] == "single_choice"]
chem_multi = [x for x in data if x["subject"] == "chemistry" and x["question_type"] == "multiple_choice"]
phy_single = [x for x in data if x["subject"] == "physics" and x["question_type"] == "single_choice"]

smoke = chem_single[:4] + chem_multi[:2] + phy_single[:4]
with open(dst, "w", encoding="utf-8") as f:
    json.dump(smoke, f, ensure_ascii=False, indent=2)

print("小批题数:", len(smoke))
for x in smoke:
    print(" ", x["id"], x["subject"], x["question_type"], "答案", "".join(x["answer"]))
