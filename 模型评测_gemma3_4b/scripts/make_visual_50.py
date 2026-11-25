# -*- coding: utf-8 -*-
"""从图文 200 题集中各取物理 50、化学 50，生成 dataset_visual_50.json。
已跑过的物理题保留在前 50 内，断点续跑时不会重跑。"""
import json
import os

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测"
SRC = os.path.join(BASE, "dataset_visual.json")
DST = os.path.join(BASE, "dataset_visual_50.json")
PER = 50

with open(SRC, encoding="utf-8") as f:
    data = json.load(f)

phy = [q for q in data if q["subject"] == "physics"][:PER]
chem = [q for q in data if q["subject"] == "chemistry"][:PER]
out = phy + chem

with open(DST, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

print(f"物理 {len(phy)}，化学 {len(chem)}，合计 {len(out)} -> {DST}")
