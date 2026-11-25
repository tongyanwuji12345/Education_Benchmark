# -*- coding: utf-8 -*-
"""细看题干重复组与图片字段残留。只读。"""
import json
import os
import re
from collections import defaultdict

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库"
chem_path = os.path.join(BASE, "化学纯文本", "纯文本题目", "questions.json")
phy_dir = os.path.join(BASE, "物理纯文本")
phy_path = [os.path.join(phy_dir, f) for f in os.listdir(phy_dir)
            if f.endswith(".json") and os.path.getsize(os.path.join(phy_dir, f)) > 80 * 1024][0]


def norm(s):
    return re.sub(r"\s+", "", str(s or ""))


def show_dup(name, raw, id_key, ans_key):
    groups = defaultdict(list)
    for q in raw:
        groups[norm(q.get("stem"))].append(q)
    print(f"\n===== {name} 题干重复组 =====")
    for stem, items in groups.items():
        if len(items) > 1:
            print(f"\n题干({len(items)}): {stem[:50]}")
            for q in items:
                print("   ", q.get(id_key), "答案=", q.get(ans_key), "| 选项数=", len(q.get("options") or {}))


show_dup("化学", json.load(open(chem_path, encoding="utf-8")), "id", "answer")
show_dup("物理", json.load(open(phy_path, encoding="utf-8")), "benchmark_id", "answer")

# 图片字段残留
chem = json.load(open(chem_path, encoding="utf-8"))
phy = json.load(open(phy_path, encoding="utf-8"))
print("\n===== 图片字段残留 =====")
chem_img = sum(1 for q in chem if q.get("stemImage") or q.get("extraImage"))
print("化学 stemImage/extraImage 非空:", chem_img)
for fld in ["images", "image_paths", "original_screenshot", "stem_html_local", "options_html_local"]:
    n = sum(1 for q in phy if q.get(fld))
    print(f"物理 {fld} 非空: {n}")
