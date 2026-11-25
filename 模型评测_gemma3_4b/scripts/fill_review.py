# -*- coding: utf-8 -*-
"""
对 395 道错题回填 AI 预归因，生成错误类型分布表与条形图。
规则确定类直接判定；关键词/信号类标注"待人工复核"，不冒充人工终审。
"""
import json
import os
import re
from collections import defaultdict
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.chart import BarChart, Reference
from openpyxl.utils import get_column_letter

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测"
JSONL = os.path.join(BASE, "results", "run_full_20261118_145633.jsonl")
XLSX = os.path.join(BASE, "错题复核清单.xlsx")
OUT = os.path.join(BASE, "错题复核清单_预归因.xlsx")

GARBLED = set("´¨�`¦§")
CALC_WORDS = ["求", "计算", "质量", "浓度", "物质的量", "速度", "加速度", "电荷量",
              "电压", "电流", "功率", "密度", "体积", "摩尔", "pH", "转化率", "平衡常数",
              "功", "动能", "势能", "电阻", "电容", "压强"]
PHYS_WORDS = ["静电", "电荷", "电场", "电容", "受力", "摩擦", "电路", "电阻", "运动",
              "位移", "平抛", "圆周", "透镜", "光", "重力", "弹力", "加速度", "速度"]
CHEM_CONCEPT = ["反应", "方程式", "元素", "化合物", "性质", "周期", "化学键", "氧化",
                "还原", "离子", "水解", "平衡", "电化学", "金属", "非金属", "晶体", "溶液"]
REASON_WORDS = ["下列说法", "判断", "正确的是", "错误的是", "可能", "推断"]

ALL_TYPES = ["读图或OCR", "知识", "物理/化学建模", "推理", "计算",
             "多选漏选或多选", "格式", "数据问题", "原因未明"]


def classify(r):
    gold = set(r["gold_answer"])
    pred = set(r["model_answer"])
    qt = r["question_type"]
    stem = str(r["stem"])
    opts = " ".join(str(v) for v in (r.get("options") or {}).values())
    full = stem + " " + opts

    if qt == "single_choice" and len(pred) > 1:
        return "多选漏选或多选", "规则确定"
    if qt == "multiple_choice":
        return "多选漏选或多选", "规则确定"
    if any(ch in GARBLED for ch in full):
        return "数据问题", "字符检测"
    if any(w in stem for w in CALC_WORDS) and re.search(r"\d", stem):
        return "计算", "关键词预判"
    if r["subject"] == "physics" and any(w in stem for w in PHYS_WORDS):
        return "物理/化学建模", "关键词预判"
    if any(w in stem for w in REASON_WORDS):
        return "推理", "关键词预判"
    if r["subject"] == "chemistry" and any(w in stem for w in CHEM_CONCEPT):
        return "知识", "关键词预判"
    return "原因未明", "信号不足"


CONF_NOTE = {
    "规则确定": "规则判定，置信高",
    "关键词预判": "关键词预判，置信低，待人工核",
    "字符检测": "字符检测，待人工核",
    "信号不足": "信号不足，原因未明，待人工核",
}

# 读日志建立 id -> 归因
records = {}
with open(JSONL, encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if line:
            r = json.loads(line)
            if not r["is_correct"]:
                label, conf = classify(r)
                records[r["id"]] = (label, conf, r["subject"])

# 回填现有清单
wb = openpyxl.load_workbook(XLSX)
ws = wb["错题复核清单"]
# 列：L=12 错误类型, M=13 主要原因, N=14 复核结论, O=15 复核人, P=16 备注
for row in range(2, ws.max_row + 1):
    rid = ws.cell(row, 1).value
    label, conf, _ = records[rid]
    ws.cell(row, 12).value = label
    ws.cell(row, 13).value = label
    if conf == "规则确定":
        ws.cell(row, 14).value = "确认模型错误"
    else:
        ws.cell(row, 14).value = "AI 预归因·待人工复核"
    ws.cell(row, 16).value = CONF_NOTE[conf]

# 统计分布：类型 -> {chemistry, physics}
dist = defaultdict(lambda: {"chemistry": 0, "physics": 0})
for _, (label, _, subj) in records.items():
    dist[label][subj] += 1

total = len(records)
chem_total = sum(v["chemistry"] for v in dist.values())
phy_total = sum(v["physics"] for v in dist.values())

# 样式
HEADER_FILL = PatternFill("solid", fgColor="3370FF")
HEADER_FONT = Font(name="微软雅黑", bold=True, color="FFFFFF", size=10)
BODY_FONT = Font(name="微软雅黑", size=10)
THIN = Side(style="thin", color="B8C7D9")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)

# 新建分布 sheet
if "错误类型分布" in wb.sheetnames:
    del wb["错误类型分布"]
wsd = wb.create_sheet("错误类型分布")

wsd.append(["错误类型分布（AI 预归因，待人工复核）"])
wsd.merge_cells("A1:E1")
wsd.cell(1, 1).font = Font(name="微软雅黑", bold=True, size=12, color="133C9A")

headers = ["错误类型", "化学错题", "物理错题", "合计", "占错题比例"]
wsd.append(headers)
for c in range(1, 6):
    cell = wsd.cell(2, c)
    cell.fill = HEADER_FILL
    cell.font = HEADER_FONT
    cell.alignment = CENTER
    cell.border = BORDER

# 按合计降序
ordered = sorted(ALL_TYPES, key=lambda t: -(dist[t]["chemistry"] + dist[t]["physics"]))
r = 3
for t in ordered:
    chem = dist[t]["chemistry"]
    phy = dist[t]["physics"]
    cnt = chem + phy
    wsd.append([t, chem, phy, cnt, cnt / total if total else 0])
    for c in range(1, 6):
        cell = wsd.cell(r, c)
        cell.font = BODY_FONT
        cell.border = BORDER
        cell.alignment = CENTER if c > 1 else LEFT
    wsd.cell(r, 5).number_format = "0.0%"
    r += 1

# 合计行
wsd.append(["合计", chem_total, phy_total, total, 1.0])
for c in range(1, 6):
    cell = wsd.cell(r, c)
    cell.font = Font(name="微软雅黑", bold=True, size=10)
    cell.border = BORDER
    cell.alignment = CENTER if c > 1 else LEFT
wsd.cell(r, 5).number_format = "0.0%"
total_row = r

note_row = r + 2
notes = [
    "口径说明：",
    "1. 本表为 AI 预归因，非人工终审；仅“多选漏选或多选”为规则确定，其余为关键词/信号预判，需人工复核。",
    "2. 本轮为纯文本题，“读图或OCR”“格式”计数为 0；格式无效与调用失败本轮均为 0。",
    "3. 占比分母为错题总数 395；化学错题 340、物理错题 55。",
]
for i, n in enumerate(notes):
    wsd.cell(note_row + i, 1, n)
    wsd.merge_cells(start_row=note_row + i, start_column=1, end_row=note_row + i, end_column=5)
    wsd.cell(note_row + i, 1).font = Font(name="微软雅黑", size=10, bold=(i == 0))
    wsd.cell(note_row + i, 1).alignment = LEFT

widths = [18, 10, 10, 10, 12]
for i, w in enumerate(widths, 1):
    wsd.column_dimensions[get_column_letter(i)].width = w

# 条形图（独立 sheet）
if "错误分布图" in wb.sheetnames:
    del wb["错误分布图"]
wsc = wb.create_sheet("错误分布图")
chart = BarChart()
chart.type = "bar"
chart.title = "错题错误类型分布（AI 预归因）"
chart.y_axis.title = "错误类型"
chart.x_axis.title = "错题数"
data = Reference(wsd, min_col=4, min_row=2, max_row=2 + len(ordered))
cats = Reference(wsd, min_col=1, min_row=3, max_row=2 + len(ordered))
chart.add_data(data, titles_from_data=True)
chart.set_categories(cats)
chart.height = 10
chart.width = 20
chart.legend = None
wsc.add_chart(chart, "B2")

wb.save(OUT)
print("回填完成，错题总数:", total, "化学:", chem_total, "物理:", phy_total)
print("输出:", OUT)
for t in ordered:
    print(t, dist[t]["chemistry"] + dist[t]["physics"])
