# -*- coding: utf-8 -*-
"""
从全量评测日志导出 395 道错题的人工复核清单。
机器只填可由规则判定的"预判形态"；错误类型/主要原因/复核结论留空，供人工填写。
只读 jsonl，不修改原始日志。
"""
import json
import os
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测"
JSONL = os.path.join(BASE, "results", "run_full_20261118_145633.jsonl")
OUT = os.path.join(BASE, "错题复核清单.xlsx")

# 组长第 9 节错误类型枚举（+ 原因未明）
ERROR_TYPES = ["读图或OCR", "知识", "物理/化学建模", "推理", "计算",
               "多选漏选或多选", "格式", "数据问题", "原因未明"]
REVIEW_CONCLUSIONS = ["确认模型错误", "题目/答案存疑", "数据问题待清洗", "其他"]

SUBJECT_CN = {"chemistry": "化学", "physics": "物理"}
TYPE_CN = {"single_choice": "单选", "multiple_choice": "多选"}


def rule_forecast(item):
    """只依据标准答案与模型答案的集合关系，给出机器预判形态，不做知识归因。"""
    gold = set(item["gold_answer"])
    pred = set(item["model_answer"])
    qt = item["question_type"]
    if item["score_status"] in ("format_invalid", "failed"):
        return "格式/调用异常（待人工核）"
    if qt == "single_choice":
        if len(pred) > 1:
            return "单选误选多个选项"
        return "单选选错（待人工判断知识/推理/计算等）"
    # 多选
    if not pred:
        return "多选空答案"
    if pred < gold:
        return "多选漏选"
    if gold < pred:
        return "多选过度多选"
    if pred & gold:
        return "多选部分错选"
    return "多选完全不符"


# 读取日志，筛错题
wrong = []
with open(JSONL, encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        if not r["is_correct"]:
            wrong.append(r)

print("错题数:", len(wrong))

wb = Workbook()
ws = wb.active
ws.title = "错题复核清单"

headers = ["题号", "学科", "题型", "知识点标签", "题干", "选项", "标准答案",
           "模型答案", "模型原始返回", "耗时(s)", "规则预判形态",
           "错误类型(可多标)", "主要原因", "复核结论", "复核人", "备注"]
ws.append(headers)

# 样式
HEADER_FILL = PatternFill("solid", fgColor="3370FF")
HEADER_FONT = Font(name="微软雅黑", bold=True, color="FFFFFF", size=10)
BODY_FONT = Font(name="微软雅黑", size=10)
THIN = Side(style="thin", color="B8C7D9")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)

for c in range(1, len(headers) + 1):
    cell = ws.cell(row=1, column=c)
    cell.fill = HEADER_FILL
    cell.font = HEADER_FONT
    cell.alignment = CENTER
    cell.border = BORDER

for r in wrong:
    options_text = "\n".join(f"{k}. {v}" for k, v in (r.get("options") or {}).items())
    tags = r.get("knowledge_tags") or []
    if isinstance(tags, list):
        tags_text = "、".join(str(t) for t in tags)
    else:
        tags_text = str(tags)
    row = [
        r["id"],
        SUBJECT_CN.get(r["subject"], r["subject"]),
        TYPE_CN.get(r["question_type"], r["question_type"]),
        tags_text,
        r["stem"],
        options_text,
        "".join(r["gold_answer"]),
        "".join(r["model_answer"]),
        r.get("raw_output"),
        r.get("latency_sec"),
        rule_forecast(r),
        "", "", "", "", "",
    ]
    ws.append(row)

# 数据区样式
max_row = ws.max_row
for row in ws.iter_rows(min_row=2, max_row=max_row, min_col=1, max_col=len(headers)):
    for cell in row:
        cell.font = BODY_FONT
        cell.border = BORDER
        if cell.column in (5, 6, 9, 16):
            cell.alignment = LEFT
        else:
            cell.alignment = CENTER

# 下拉选项
dv_type = DataValidation(type="list", formula1='"' + ",".join(ERROR_TYPES) + '"', allow_blank=True)
dv_main = DataValidation(type="list", formula1='"' + ",".join(ERROR_TYPES) + '"', allow_blank=True)
dv_concl = DataValidation(type="list", formula1='"' + ",".join(REVIEW_CONCLUSIONS) + '"', allow_blank=True)
ws.add_data_validation(dv_type)
ws.add_data_validation(dv_main)
ws.add_data_validation(dv_concl)
dv_type.add(f"L2:L{max_row}")
dv_main.add(f"M2:M{max_row}")
dv_concl.add(f"N2:N{max_row}")

# 列宽
widths = [14, 7, 7, 16, 40, 30, 9, 9, 24, 8, 18, 16, 14, 14, 9, 18]
for i, w in enumerate(widths, 1):
    ws.column_dimensions[get_column_letter(i)].width = w

# 冻结表头 + 题号列，开筛选
ws.freeze_panes = "B2"
ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max_row}"

# 第二个 sheet：填写说明
ws2 = wb.create_sheet("填写说明")
notes = [
    ["错题复核清单 · 填写说明"],
    [""],
    ["1. 本表共 395 道错题，来自全量基线评测日志（run_full_20261118_145633.jsonl），判分口径为选项集合完全一致。"],
    ["2. 「规则预判形态」由机器按答案集合关系自动标注，仅供参考，不替代人工归因。"],
    ["3. 「错误类型」可多标（多个用顿号分隔）；「主要原因」只填一个最主要的类型。"],
    ["4. 错误类型枚举：" + "、".join(ERROR_TYPES)],
    ["5. 「复核结论」枚举：" + "、".join(REVIEW_CONCLUSIONS)],
    ["6. 本轮为纯文本题，「读图或OCR」一般不适用；题干符号/上下标异常归入「数据问题」。"],
    ["7. 无法判断原因时，主要原因填「原因未明」，不要凭猜测硬归类。"],
]
for n in notes:
    ws2.append(n)
ws2.cell(row=1, column=1).font = Font(name="微软雅黑", bold=True, size=12, color="133C9A")
for r in range(3, len(notes) + 1):
    ws2.cell(row=r, column=1).font = Font(name="微软雅黑", size=10)
    ws2.cell(row=r, column=1).alignment = LEFT
ws2.column_dimensions["A"].width = 100

wb.save(OUT)
print("已生成:", OUT, " 行数:", max_row - 1)
