# -*- coding: utf-8 -*-
"""只读探查：按规则对 395 道错题做预归因试分类，输出分布与抽样，不写表。"""
import json
import os
import re
from collections import Counter, defaultdict

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测"
JSONL = os.path.join(BASE, "results", "run_full_20261118_145633.jsonl")

rows = []
with open(JSONL, encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if line:
            rows.append(json.loads(line))
wrong = [r for r in rows if not r["is_correct"]]

# 确定乱码字符（保守，只认明显异常符号）
GARBLED = set("´¨�`¦§")
# 计算信号词
CALC_WORDS = ["求", "计算", "质量", "浓度", "物质的量", "速度", "加速度", "电荷量",
              "电压", "电流", "功率", "密度", "体积", "摩尔", "pH", "转化率", "平衡常数",
              "功", "动能", "势能", "电阻", "电容", "压强"]
# 物理情境/建模信号
PHYS_WORDS = ["静电", "电荷", "电场", "电容", "受力", "摩擦", "电路", "电阻", "运动",
              "位移", "平抛", "圆周", "透镜", "光", "重力", "弹力", "加速度", "速度"]
# 化学概念信号
CHEM_CONCEPT = ["反应", "方程式", "元素", "化合物", "性质", "周期", "化学键", "氧化",
                "还原", "离子", "水解", "平衡", "电化学", "金属", "非金属", "晶体", "溶液"]
# 推理辨析信号
REASON_WORDS = ["下列说法", "判断", "正确的是", "错误的是", "可能", "推断"]


def has_garbled(text):
    return any(ch in GARBLED for ch in str(text))


def classify(r):
    gold = set(r["gold_answer"])
    pred = set(r["model_answer"])
    qt = r["question_type"]
    stem = str(r["stem"])
    opts = " ".join(str(v) for v in (r.get("options") or {}).values())
    full = stem + " " + opts

    # 1. 规则确定：选项集合形态问题
    if qt == "single_choice" and len(pred) > 1:
        return "多选漏选或多选", "规则确定"
    if qt == "multiple_choice":
        if not pred or pred < gold:
            return "多选漏选或多选", "规则确定"
        if gold < pred or (pred & gold):
            return "多选漏选或多选", "规则确定"
        return "多选漏选或多选", "规则确定"

    # 2. 数据问题：明显乱码字符
    if has_garbled(full):
        return "数据问题", "字符检测"

    # 3. 计算：含计算信号词且题干出现数字
    if any(w in stem for w in CALC_WORDS) and re.search(r"\d", stem):
        return "计算", "关键词预判"

    # 4. 物理建模/情境
    if r["subject"] == "physics" and any(w in stem for w in PHYS_WORDS):
        return "物理/化学建模", "关键词预判"

    # 5. 推理辨析
    if any(w in stem for w in REASON_WORDS):
        return "推理", "关键词预判"

    # 6. 化学概念记忆
    if r["subject"] == "chemistry" and any(w in stem for w in CHEM_CONCEPT):
        return "知识", "关键词预判"

    return "原因未明", "信号不足"


dist = Counter()
conf = Counter()
samples = defaultdict(list)
for r in wrong:
    label, c = classify(r)
    dist[label] += 1
    conf[(label, c)] += 1
    if len(samples[label]) < 4:
        samples[label].append((r["id"], r["subject"], "".join(r["gold_answer"]),
                               "".join(r["model_answer"]), str(r["stem"])[:40]))

print("总错题:", len(wrong))
print("\n=== 类型分布 ===")
for k, v in dist.most_common():
    print(f"{k}: {v}")
print("\n=== 置信档位 ===")
for k, v in sorted(conf.items()):
    print(k, v)

print("\n=== 各类型抽样 ===")
for label, lst in samples.items():
    print(f"\n[{label}]")
    for s in lst:
        print("  ", s)
