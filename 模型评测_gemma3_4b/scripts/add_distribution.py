# -*- coding: utf-8 -*-
"""向基线结果表追加：知识模块分布表 + 分科/题型准确率对比图。数据全部从 JSONL 与原始题库现算。"""
import json
import os
import re
from collections import defaultdict
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.chart import BarChart, Reference
from openpyxl.utils import get_column_letter

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库"
JSONL = os.path.join(BASE, "评测", "results", "run_full_20261118_145633.jsonl")
CHEM = os.path.join(BASE, "化学纯文本", "纯文本题目", "questions.json")
phy_dir = os.path.join(BASE, "物理纯文本")
PHY = [os.path.join(phy_dir, f) for f in os.listdir(phy_dir)
       if f.endswith(".json") and os.path.getsize(os.path.join(phy_dir, f)) > 80 * 1024][0]
SRC = os.path.join(BASE, "评测", "gemma3_4b_基线结果.xlsx")
OUT = os.path.join(BASE, "评测", "gemma3_4b_基线结果_补充.xlsx")

# ---------- 读取数据 ----------
rows = [json.loads(l) for l in open(JSONL, encoding="utf-8") if l.strip()]

# 化学 id -> chapter（大模块，原始规整字段）
chem_raw = json.load(open(CHEM, encoding="utf-8"))
chem_chapter = {str(q.get("id")): (q.get("chapter") or "未标注") for q in chem_raw}

# 物理模块关键词归并（顺序即优先级，可追溯）
PHY_RULES = [
    ("电磁学", ["电场", "电荷", "电流", "电源", "电动势", "电阻", "电功率", "电功",
               "磁场", "磁感线", "电磁感应", "电容", "电路", "电压", "起电", "用电"]),
    ("能量与功", ["功", "功率", "动能", "势能", "机械能"]),
    ("力学与运动", ["矢量", "标量", "力学单位", "运动", "位移", "速度", "加速度",
                 "平抛", "圆周", "卫星", "受力", "摩擦", "重力", "弹力", "机车", "牛顿", "质点"]),
]


def phy_module(tags):
    text = " ".join(tags or [])
    for name, kws in PHY_RULES:
        if any(k in text for k in kws):
            return name
    return "其他"


# 聚合：(subject, module) -> [题数, 答对]
mod = defaultdict(lambda: [0, 0])
for r in rows:
    if r["subject"] == "chemistry":
        module = chem_chapter.get(r["id"], "未标注")
    else:
        module = phy_module(r.get("knowledge_tags"))
    key = (r["subject"], module)
    mod[key][0] += 1
    if r["is_correct"]:
        mod[key][1] += 1

# 分科 / 题型汇总（现算，与 summary 对账）
def agg(pred):
    n = sum(1 for r in rows if pred(r))
    c = sum(1 for r in rows if pred(r) and r["is_correct"])
    return n, c

subj = {s: agg(lambda r, s=s: r["subject"] == s) for s in ("chemistry", "physics")}
typ = {t: agg(lambda r, t=t: r["question_type"] == t) for t in ("single_choice", "multiple_choice")}

# ---------- 写表 ----------
wb = openpyxl.load_workbook(SRC)
for name in ("知识模块分布", "成绩对比图"):
    if name in wb.sheetnames:
        del wb[name]

HEADER_FILL = PatternFill("solid", fgColor="3370FF")
HEADER_FONT = Font(name="微软雅黑", bold=True, color="FFFFFF", size=10)
TITLE_FONT = Font(name="微软雅黑", bold=True, size=12, color="133C9A")
BODY = Font(name="微软雅黑", size=10)
BOLD = Font(name="微软雅黑", bold=True, size=10)
THIN = Side(style="thin", color="B8C7D9")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)

# 模块分布 sheet
ws = wb.create_sheet("知识模块分布")
ws.merge_cells("A1:F1")
ws["A1"] = "知识模块分布（题数 / 答对 / 准确率，按学科与模块）"
ws["A1"].font = TITLE_FONT
headers = ["学科", "知识模块", "题数", "答对", "答错", "准确率"]
for j, h in enumerate(headers, 1):
    cell = ws.cell(2, j, h)
    cell.fill = HEADER_FILL
    cell.font = HEADER_FONT
    cell.alignment = CENTER
    cell.border = BORDER

SUBJ_CN = {"chemistry": "化学", "physics": "物理"}
r = 3
for subj_key in ("chemistry", "physics"):
    items = [(m, v) for (s, m), v in mod.items() if s == subj_key]
    items.sort(key=lambda x: -x[1][0])
    subj_n = subj_c = 0
    for module, (n, c) in items:
        ws.cell(r, 1, SUBJ_CN[subj_key])
        ws.cell(r, 2, module)
        ws.cell(r, 3, n)
        ws.cell(r, 4, c)
        ws.cell(r, 5, n - c)
        ws.cell(r, 6, c / n if n else 0)
        for j in range(1, 7):
            cell = ws.cell(r, j)
            cell.font = BODY
            cell.border = BORDER
            cell.alignment = LEFT if j == 2 else CENTER
        ws.cell(r, 6).number_format = "0.00%"
        subj_n += n
        subj_c += c
        r += 1
    ws.cell(r, 1, SUBJ_CN[subj_key])
    ws.cell(r, 2, "小计")
    ws.cell(r, 3, subj_n)
    ws.cell(r, 4, subj_c)
    ws.cell(r, 5, subj_n - subj_c)
    ws.cell(r, 6, subj_c / subj_n if subj_n else 0)
    for j in range(1, 7):
        cell = ws.cell(r, j)
        cell.font = BOLD
        cell.border = BORDER
        cell.alignment = LEFT if j == 2 else CENTER
    ws.cell(r, 6).number_format = "0.00%"
    r += 1

note_r = r + 1
notes = [
    "口径说明：",
    "1. 化学模块取自原始题库 chapter 字段；物理原始题库无上级模块，按知识点关键词归并为电磁学 / 能量与功 / 力学与运动。",
    "2. 准确率 = 答对 / 题数；分母为该模块题数。",
]
for i, n in enumerate(notes):
    ws.merge_cells(start_row=note_r + i, start_column=1, end_row=note_r + i, end_column=6)
    ws.cell(note_r + i, 1, n).font = BOLD if i == 0 else BODY
    ws.cell(note_r + i, 1).alignment = LEFT

for i, w in enumerate([8, 26, 8, 8, 8, 10], 1):
    ws.column_dimensions[get_column_letter(i)].width = w

# 对比图 sheet（含两张小数据表 + 两张柱状图）
wc = wb.create_sheet("成绩对比图")
wc["A1"] = "分科准确率"
wc["A1"].font = BOLD
wc.append(["学科", "题数", "答对", "准确率"])
for j in range(1, 5):
    wc.cell(2, j).font = HEADER_FONT
    wc.cell(2, j).fill = HEADER_FILL
    wc.cell(2, j).alignment = CENTER
    wc.cell(2, j).border = BORDER
subj_rows = [("化学",) + subj["chemistry"], ("物理",) + subj["physics"]]
rr = 3
for name, n, c in subj_rows:
    wc.cell(rr, 1, name); wc.cell(rr, 2, n); wc.cell(rr, 3, c); wc.cell(rr, 4, c / n)
    wc.cell(rr, 4).number_format = "0.00%"
    for j in range(1, 5):
        wc.cell(rr, j).font = BODY; wc.cell(rr, j).border = BORDER
        wc.cell(rr, j).alignment = CENTER if j > 1 else LEFT
    rr += 1

wc["A8"] = "题型准确率"
wc["A8"].font = BOLD
wc.append([])  # row9 占位由下面显式写
wc.cell(9, 1, "题型"); wc.cell(9, 2, "题数"); wc.cell(9, 3, "答对"); wc.cell(9, 4, "准确率")
for j in range(1, 5):
    wc.cell(9, j).font = HEADER_FONT
    wc.cell(9, j).fill = HEADER_FILL
    wc.cell(9, j).alignment = CENTER
    wc.cell(9, j).border = BORDER
typ_rows = [("单选",) + typ["single_choice"], ("多选",) + typ["multiple_choice"]]
rr = 10
for name, n, c in typ_rows:
    wc.cell(rr, 1, name); wc.cell(rr, 2, n); wc.cell(rr, 3, c); wc.cell(rr, 4, c / n)
    wc.cell(rr, 4).number_format = "0.00%"
    for j in range(1, 5):
        wc.cell(rr, j).font = BODY; wc.cell(rr, j).border = BORDER
        wc.cell(rr, j).alignment = CENTER if j > 1 else LEFT
    rr += 1

# 模块绘图数据（排除小计行）
detail = []
for s in ("chemistry", "physics"):
    items = [(m, v) for (ss, m), v in mod.items() if ss == s]
    items.sort(key=lambda x: -(x[1][1] / x[1][0] if x[1][0] else 0))
    for m, (n, c) in items:
        detail.append((f"{SUBJ_CN[s]}·{m}", c / n if n else 0))

wc.cell(13, 1, "各模块准确率（绘图数据）").font = BOLD
wc.cell(14, 1, "模块"); wc.cell(14, 2, "准确率")
for j in (1, 2):
    wc.cell(14, j).font = HEADER_FONT
    wc.cell(14, j).fill = HEADER_FILL
    wc.cell(14, j).alignment = CENTER
    wc.cell(14, j).border = BORDER
mr = 15
for label, acc in detail:
    wc.cell(mr, 1, label)
    wc.cell(mr, 2, acc)
    wc.cell(mr, 2).number_format = "0.00%"
    for j in (1, 2):
        wc.cell(mr, j).font = BODY
        wc.cell(mr, j).border = BORDER
        wc.cell(mr, j).alignment = LEFT if j == 1 else CENTER
    mr += 1
mod_last = mr - 1

for i, w in enumerate([26, 10, 8, 10], 1):
    wc.column_dimensions[get_column_letter(i)].width = w

# 图1 分科
ch1 = BarChart()
ch1.type = "col"
ch1.title = "分科准确率（化学 / 物理）"
ch1.y_axis.title = "准确率"
data1 = Reference(wc, min_col=4, min_row=2, max_row=4)
cats1 = Reference(wc, min_col=1, min_row=3, max_row=4)
ch1.add_data(data1, titles_from_data=True)
ch1.set_categories(cats1)
ch1.height = 8; ch1.width = 14; ch1.legend = None
wc.add_chart(ch1, "F2")

# 图2 题型
ch2 = BarChart()
ch2.type = "col"
ch2.title = "题型准确率（单选 / 多选）"
ch2.y_axis.title = "准确率"
data2 = Reference(wc, min_col=4, min_row=9, max_row=11)
cats2 = Reference(wc, min_col=1, min_row=10, max_row=11)
ch2.add_data(data2, titles_from_data=True)
ch2.set_categories(cats2)
ch2.height = 8; ch2.width = 14; ch2.legend = None
wc.add_chart(ch2, "F18")

# 图3 各模块准确率横向条形图
ch3 = BarChart()
ch3.type = "bar"
ch3.title = "各模块准确率"
ch3.x_axis.title = "准确率"
data3 = Reference(wc, min_col=2, min_row=14, max_row=mod_last)
cats3 = Reference(wc, min_col=1, min_row=15, max_row=mod_last)
ch3.add_data(data3, titles_from_data=True)
ch3.set_categories(cats3)
ch3.height = 12; ch3.width = 18; ch3.legend = None
wc.add_chart(ch3, "F34")

# 保存（原文件被占用则另存副本）
try:
    wb.save(SRC)
    saved = SRC
except PermissionError:
    wb.save(OUT)
    saved = OUT

print("已保存:", saved)
print("分科:", {k: v for k, v in subj.items()})
print("题型:", {k: v for k, v in typ.items()})
print("\n模块分布:")
for (s, m), (n, c) in sorted(mod.items(), key=lambda x: (x[0][0], -x[1][0])):
    print(f"  {SUBJ_CN[s]} | {m} | {c}/{n} | {c/n*100:.1f}%")
