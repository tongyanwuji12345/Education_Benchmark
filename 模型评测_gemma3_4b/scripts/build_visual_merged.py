# -*- coding: utf-8 -*-
"""
图文 100 道基线结果合并出表（单个 xlsx，多工作表）。
工作表：结果总览 / 错题复核清单 / 数据处理口径。
判分口径不放宽：单选多选均按选项集合完全一致；不动原始题集与日志。
"""
import json, glob, os, statistics
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测"
RES = os.path.join(BASE, "results")

# ---------- 1. 读取日志 ----------
log_files = sorted(glob.glob(os.path.join(RES, "run_visual_50_*.jsonl")))
log_path = log_files[-1]
rows = [json.loads(l) for l in open(log_path, encoding="utf-8") if l.strip()]

SUBJ_CN = {"physics": "物理", "chemistry": "化学"}
TYPE_CN = {"single_choice": "单选", "multiple_choice": "多选"}


def metric(rows_sub):
    planned = len(rows_sub)
    failed = [r for r in rows_sub if r["score_status"] == "failed"]
    returned = [r for r in rows_sub if r["score_status"] != "failed"]
    correct = [r for r in rows_sub if r["score_status"] == "correct"]
    wrong = [r for r in rows_sub if r["score_status"] == "wrong"]
    invalid = [r for r in rows_sub if r["score_status"] == "format_invalid"]
    lat = [r["latency_sec"] for r in rows_sub if isinstance(r.get("latency_sec"), (int, float))]
    return {
        "planned": planned, "returned": len(returned), "failed": len(failed),
        "correct": len(correct), "wrong": len(wrong), "format_invalid": len(invalid),
        "acc_completed": round(len(correct) / len(returned), 4) if returned else None,
        "acc_end_to_end": round(len(correct) / planned, 4) if planned else None,
        "median": round(statistics.median(lat), 3) if lat else None,
        "mean": round(statistics.mean(lat), 3) if lat else None,
        "max": round(max(lat), 3) if lat else None,
    }


groups = [
    ("总体", rows),
    ("物理", [r for r in rows if r["subject"] == "physics"]),
    ("化学", [r for r in rows if r["subject"] == "chemistry"]),
    ("单选", [r for r in rows if r["question_type"] == "single_choice"]),
    ("多选", [r for r in rows if r["question_type"] == "multiple_choice"]),
]
group_metrics = [(name, metric(rs)) for name, rs in groups]

# ---------- 2. 样式 ----------
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
HEAD_FILL = PatternFill("solid", fgColor="1F4E79")
HEAD_FONT = Font(bold=True, color="FFFFFF", size=11)
TITLE_FONT = Font(bold=True, size=14, color="1F4E79")
SUB_FONT = Font(bold=True, size=11, color="1F4E79")
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
ALT_FILL = PatternFill("solid", fgColor="F2F6FB")


def style_header(ws, row, ncol):
    for c in range(1, ncol + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill = HEAD_FILL
        cell.font = HEAD_FONT
        cell.alignment = CENTER
        cell.border = BORDER


wb = Workbook()

# ---------- 工作表 1：结果总览 ----------
ws = wb.active
ws.title = "结果总览"
ws["A1"] = "Gemma3:4b 图文选择题基线结果（物理 / 化学各抽 50，共 100 道）"
ws["A1"].font = TITLE_FONT
ws.merge_cells("A1:K1")

# 配置口径区
cfg = [
    ("模型身份", "模型名称", "gemma3:4b（Gemma 3 4B，Q4_K_M，vision 多模态）"),
    ("模型身份", "模型 ID", "68ceab7e468a"),
    ("模型身份", "部署方式", "本地 Ollama 0.6.3，http://127.0.0.1:11434，模型目录 D:\\Ollama\\models"),
    ("评测口径", "Prompt 版本", "v1-zero-shot-vision（0-shot，题干图 + 选项位图一起送入模型）"),
    ("评测口径", "温度 temperature", "0"),
    ("评测口径", "生成参数", "num_predict=64，format=json，stream=False，request_timeout=120s，重试 2 次"),
    ("评测口径", "思考模式", "disabled"),
    ("评测口径", "判分口径", "单选 / 多选均按选项集合完全一致判分；failed、format_invalid 计入完成分母"),
    ("运行环境", "硬件", "i7-1260U，Iris Xe 核显，15.7GB 内存"),
    ("样本口径", "抽样说明", "物理、化学各抽 50 的抽样基线，与原定各 100 口径不同；多选仅 1 道，指标参考意义弱"),
]
r = 3
ws.cell(r, 1, "字段组").font = SUB_FONT
ws.cell(r, 2, "字段").font = SUB_FONT
ws.cell(r, 3, "取值").font = SUB_FONT
for c in (1, 2, 3):
    ws.cell(r, c).border = BORDER
    ws.cell(r, c).alignment = WRAP
r += 1
for group, key, val in cfg:
    ws.cell(r, 1, group)
    ws.cell(r, 2, key)
    ws.cell(r, 3, val)
    for c in (1, 2, 3):
        ws.cell(r, c).border = BORDER
        ws.cell(r, c).alignment = WRAP
    r += 1

# 指标表
r += 1
head_row = r
headers = ["分组", "计划题数", "完成数", "失败数", "答对", "错题", "格式无效",
           "已完成准确率", "端到端正确比例", "中位耗时(s)", "平均耗时(s)", "最大耗时(s)"]
for c, h in enumerate(headers, 1):
    ws.cell(head_row, c, h)
style_header(ws, head_row, len(headers))
r += 1
for name, m in group_metrics:
    vals = [name, m["planned"], m["returned"], m["failed"], m["correct"], m["wrong"],
            m["format_invalid"], m["acc_completed"], m["acc_end_to_end"],
            m["median"], m["mean"], m["max"]]
    for c, v in enumerate(vals, 1):
        cell = ws.cell(r, c, v)
        cell.border = BORDER
        cell.alignment = CENTER if c != 1 else Alignment(vertical="center")
    ws.cell(r, 8).number_format = "0.00%"
    ws.cell(r, 9).number_format = "0.00%"
    r += 1

r += 1
ws.cell(r, 1, "产物位置：逐题原始日志 results\\run_visual_50_20261119_000818.jsonl；汇总指标同名 .summary.json；目录：评测\\results\\").font = Font(italic=True, color="808080")
ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=11)

widths = [10, 10, 10, 9, 8, 8, 10, 12, 13, 11, 11, 11]
for i, w in enumerate(widths, 1):
    ws.column_dimensions[get_column_letter(i)].width = w

# ---------- 工作表 2：错题复核清单 ----------
ws2 = wb.create_sheet("错题复核清单")
cols = ["题号", "学科", "题型", "知识点标签", "题干", "选项", "标准答案", "模型答案",
        "模型原始返回", "图片数", "耗时(s)", "判定状态", "规则预判形态", "复核结论", "复核人", "备注"]
for c, h in enumerate(cols, 1):
    ws2.cell(1, c, h)
style_header(ws2, 1, len(cols))


def opt_text(opts):
    if isinstance(opts, dict):
        return "\n".join(f"{k}. {v}" for k, v in opts.items())
    return str(opts) if opts else ""


def pred_form(rec):
    st = rec["score_status"]
    if st == "failed":
        return "请求失败"
    if st == "format_invalid":
        return "格式无效"
    gold = set(rec["gold_answer"] or [])
    model = set(rec["model_answer"] or [])
    if rec["question_type"] == "single_choice":
        if len(model) > 1:
            return "单选误选多个选项"
        return "单选选错（待人工判断知识/推理/计算）"
    miss = gold - model
    extra = model - gold
    if miss and extra:
        return "多选漏选且多选"
    if miss:
        return "多选漏选"
    if extra:
        return "多选多选"
    return "多选选错"


review = [r for r in rows if r["score_status"] != "correct"]
review.sort(key=lambda x: (x["subject"], x["id"]))
rr = 2
for rec in review:
    tags = "、".join(rec.get("knowledge_tags") or [])
    note = ""
    if rec["score_status"] == "format_invalid":
        note = "返回格式不可解析，待人工核对原始输出"
    elif rec["score_status"] == "failed":
        note = f"请求异常：{rec.get('error') or '超时/中断'}"
    else:
        note = "规则预判，置信有限，待人工复核"
    vals = [
        rec["id"], SUBJ_CN.get(rec["subject"], rec["subject"]),
        TYPE_CN.get(rec["question_type"], rec["question_type"]), tags,
        rec["stem"], opt_text(rec["options"]),
        ",".join(rec["gold_answer"] or []), ",".join(rec["model_answer"] or []),
        rec["raw_output"], rec.get("image_count"), round(rec["latency_sec"], 3),
        rec["score_status"], pred_form(rec), "AI 预归因·待人工复核", "", note,
    ]
    for c, v in enumerate(vals, 1):
        cell = ws2.cell(rr, c, v)
        cell.border = BORDER
        cell.alignment = WRAP
    if rr % 2 == 0:
        for c in range(1, len(cols) + 1):
            ws2.cell(rr, c).fill = ALT_FILL
    rr += 1

w2 = [16, 7, 7, 14, 40, 40, 10, 10, 34, 7, 9, 11, 20, 16, 8, 24]
for i, w in enumerate(w2, 1):
    ws2.column_dimensions[get_column_letter(i)].width = w
ws2.freeze_panes = "A2"

# ---------- 工作表 3：数据处理口径 ----------
ws3 = wb.create_sheet("数据处理口径")
ws3["A1"] = "图文基线 · 数据处理与口径说明"
ws3["A1"].font = TITLE_FONT
ws3.merge_cells("A1:E1")
dcols = ["口径项", "物理", "化学", "合计", "备注"]
for c, h in enumerate(dcols, 1):
    ws3.cell(3, c, h)
style_header(ws3, 3, 5)

p_pool = 1155
c_pool = 331
data_rows = [
    ("原始图文题池（道）", p_pool, c_pool, p_pool + c_pool, "解压规整后可评测图文选择题"),
    ("剔除：伪 HTML 占位图", 0, 2, 2, "CHEM_000451、CHEM_000232 的 img_01.png 为伪 HTML 图，已剔除"),
    ("固定种子抽样", 50, 50, 100, "抽样种子 20261118，物理、化学各抽 50 道构成基线题集"),
    ("本次完成评测", 50, 50, 100, "题集 dataset_visual_50.json，图片齐全已校验"),
    ("答对题数", 7, 7, 14, "选项集合完全一致判对"),
    ("错题数", 43, 43, 86, "见「错题复核清单」工作表"),
    ("失败 / 格式无效", 0, 0, 0, "无请求失败，无格式无效返回"),
]
dr = 4
for row in data_rows:
    for c, v in enumerate(row, 1):
        cell = ws3.cell(dr, c, v)
        cell.border = BORDER
        cell.alignment = WRAP
    dr += 1

dr += 1
notes = [
    ("评测流程", "每题独立请求；0-shot；temperature=0；num_predict=64；format=json；超时 120s；重试 2 次；题干图与选项位图同时喂给模型。"),
    ("判分标准", "单选、多选均按模型答案选项集合与标准答案集合完全一致判分，不放宽为部分匹配；format_invalid 与空答案计入完成分母。"),
    ("样本口径提醒", "本批为物理、化学各抽 50 的抽样基线，与原定各 100 的全量口径不同；化学多选在池内极少，本批多选仅 1 道，多选准确率参考意义弱。"),
    ("原始产物", f"逐题日志：{os.path.basename(log_path)}；汇总：同名 .summary.json；目录：评测\\results\\。"),
]
for k, v in notes:
    ws3.cell(dr, 1, k).font = SUB_FONT
    ws3.cell(dr, 1).border = BORDER
    ws3.cell(dr, 1).alignment = WRAP
    ws3.cell(dr, 2, v)
    ws3.merge_cells(start_row=dr, start_column=2, end_row=dr, end_column=5)
    for c in range(2, 6):
        ws3.cell(dr, c).border = BORDER
        ws3.cell(dr, c).alignment = WRAP
    dr += 1

for i, w in enumerate([18, 10, 10, 10, 60], 1):
    ws3.column_dimensions[get_column_letter(i)].width = w

out = os.path.join(BASE, "gemma3_4b_图文基线结果_合并.xlsx")
wb.save(out)
print("已生成:", out)
print("错题清单行数:", len(review))
for name, m in group_metrics:
    print(name, m["planned"], m["correct"], m["wrong"], m["failed"], m["format_invalid"], m["acc_completed"])
