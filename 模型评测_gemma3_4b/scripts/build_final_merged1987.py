# -*- coding: utf-8 -*-
"""
最终合并总表：纯文本基线 501 + 图文基线 1486 = 1987 道。
- 分别保留两套题集的逐题明细；
- 生成合并总题库 1987 道逐题表；
- 主结果按 纯文本 / 图文 / 合并池 三档分列；
- 错题复核清单合并两套待复核记录（纯文本 395 + 图文 1273 = 1668）。
数据全部来自本机 JSONL 与纯文本预归因清单 xlsx，不手工编造。
"""
import json
import os
import re
import statistics
from collections import defaultdict

import openpyxl
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.chart import BarChart, Reference

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测"
TEXT_JSONL = os.path.join(BASE, "results", "run_full_20261118_145633.jsonl")
B1_JSONL = os.path.join(BASE, "results", "run_visual_50_20261119_000818.jsonl")
B2_JSONL = os.path.join(BASE, "results", "run_visual_50_b_20261119_083706.jsonl")
B3_JSONL = os.path.join(BASE, "results", "run_visual_rest_20261122_191016.jsonl")
POOL = os.path.join(BASE, "visual_pool.json")
TEXT_REVIEW = os.path.join(BASE, "错题复核清单_预归因.xlsx")
OUT = os.path.join(BASE, "gemma3_4b_基线结果_合并总表_纯文本+图文_1987.xlsx")

# ---------- 样式常量 ----------
HEADER_FILL = PatternFill("solid", fgColor="3370FF")
GROUP_FILL = PatternFill("solid", fgColor="E1EAFF")
HEADER_FONT = Font(name="微软雅黑", bold=True, color="FFFFFF", size=11)
HEADER_FONT_S = Font(name="微软雅黑", bold=True, color="FFFFFF", size=10)
GROUP_FONT = Font(name="微软雅黑", bold=True, color="133C9A", size=10)
TITLE_FONT = Font(name="微软雅黑", bold=True, size=12, color="133C9A")
BODY = Font(name="微软雅黑", size=10)
BOLD = Font(name="微软雅黑", bold=True, size=10)
THIN = Side(style="thin", color="B8C7D9")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)

SUBJ_CN = {"chemistry": "化学", "physics": "物理"}
TYPE_CN = {"single_choice": "单选", "multiple_choice": "多选"}
STATUS_CN = {"correct": "答对", "wrong": "答错", "format_invalid": "格式无效", "failed": "失败"}


def load_jsonl(path):
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


text_rows = load_jsonl(TEXT_JSONL)
r1 = load_jsonl(B1_JSONL)
r2 = load_jsonl(B2_JSONL)
r3 = load_jsonl(B3_JSONL)
for _r in r1:
    _r["_batch"] = "第一批"
for _r in r2:
    _r["_batch"] = "第二批"
for _r in r3:
    _r["_batch"] = "第三批"
vis_rows = r1 + r2 + r3
all_rows = text_rows + vis_rows
pool = json.load(open(POOL, encoding="utf-8"))

# ---------- 读取纯文本预归因清单（按题号映射，保留终审前 AI 归因） ----------
wb_tr = openpyxl.load_workbook(TEXT_REVIEW, read_only=True, data_only=True)
ws_tr = wb_tr[wb_tr.sheetnames[0]]
tr_rows = list(ws_tr.iter_rows(values_only=True))
tr_header = tr_rows[0]
idx = {name: i for i, name in enumerate(tr_header)}
text_attr = {}
for row in tr_rows[1:]:
    if not row or row[idx["题号"]] is None:
        continue
    text_attr[str(row[idx["题号"]])] = {
        "forecast": row[idx["规则预判形态"]],
        "etype": row[idx["错误类型(可多标)"]],
        "main": row[idx["主要原因"]],
        "conclusion": row[idx["复核结论"]],
        "note": row[idx["备注"]],
    }
wb_tr.close()

# 勾稽：纯文本待复核题号应与日志中非答对记录一致
text_review_ids = {r["id"] for r in text_rows if not r["is_correct"]}
tr_ids = set(text_attr.keys())
assert text_review_ids == tr_ids, f"纯文本复核清单题号不一致：缺 {text_review_ids - tr_ids}，多 {tr_ids - text_review_ids}"

# ---------- 指标 ----------
def metrics(rs):
    planned = len(rs)
    returned = [r for r in rs if r["score_status"] != "failed"]
    correct = [r for r in rs if r["score_status"] == "correct"]
    wrong = [r for r in rs if r["score_status"] == "wrong"]
    invalid = [r for r in rs if r["score_status"] == "format_invalid"]
    lat = [r["latency_sec"] for r in rs if isinstance(r.get("latency_sec"), (int, float))]
    return {
        "planned": planned,
        "returned": len(returned),
        "failed": planned - len(returned),
        "correct": len(correct),
        "wrong": len(wrong),
        "format_invalid": len(invalid),
        "acc_completed": round(len(correct) / len(returned), 4) if returned else None,
        "acc_end_to_end": round(len(correct) / planned, 4) if planned else None,
        "latency_median": round(statistics.median(lat), 3) if lat else None,
    }


def group_split(rs):
    return {
        "总体": rs,
        "chemistry": [r for r in rs if r["subject"] == "chemistry"],
        "physics": [r for r in rs if r["subject"] == "physics"],
        "single_choice": [r for r in rs if r["question_type"] == "single_choice"],
        "multiple_choice": [r for r in rs if r["question_type"] == "multiple_choice"],
    }


t_split, v_split, p_split = group_split(text_rows), group_split(vis_rows), group_split(all_rows)
text_m = {k: metrics(v) for k, v in t_split.items()}
visual_m = {k: metrics(v) for k, v in v_split.items()}
pool_m = {k: metrics(v) for k, v in p_split.items()}

GROUP_CN = [("总体", "总体"), ("化学", "chemistry"), ("物理", "physics"),
            ("单选", "single_choice"), ("多选", "multiple_choice")]

# ---------- 预归因规则（与图文定稿脚本一致） ----------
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
CONF_NOTE = {
    "规则确定": "规则判定，置信高",
    "关键词预判": "关键词预判，置信低，待人工核",
    "字符检测": "字符检测，待人工核",
    "信号不足": "信号不足，原因未明，待人工核",
}


def classify(r):
    if r["score_status"] in ("format_invalid", "failed"):
        return "格式", "规则确定"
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


def rule_forecast(item):
    gold = set(item["gold_answer"])
    pred = set(item["model_answer"])
    qt = item["question_type"]
    if item["score_status"] in ("format_invalid", "failed"):
        return "格式/调用异常（待人工核）"
    if qt == "single_choice":
        if len(pred) > 1:
            return "单选误选多个选项"
        return "单选选错（待人工判断知识/推理/计算等）"
    if not pred:
        return "多选空答案"
    if pred < gold:
        return "多选漏选"
    if gold < pred:
        return "多选过度多选"
    if pred & gold:
        return "多选部分错选"
    return "多选完全不符"


PHY_RULES = [
    ("电磁学", ["电场", "电荷", "电流", "电源", "电动势", "电阻", "电功率", "电功",
               "磁场", "磁感线", "电磁感应", "电容", "电路", "电压", "起电", "用电", "电势", "电势能", "楞次", "洛伦兹", "安培"]),
    ("能量与功", ["功", "功率", "动能", "势能", "机械能", "能量", "守恒"]),
    ("力学与运动", ["矢量", "标量", "运动", "位移", "速度", "加速度", "平抛", "圆周", "卫星",
                 "受力", "摩擦", "重力", "弹力", "机车", "牛顿", "质点", "平衡", "超重", "失重", "简谐"]),
]
CHEM_RULES = [
    ("电化学", ["原电池", "电解池", "腐蚀", "电化学", "电镀"]),
    ("化学平衡", ["平衡", "反应速率", "转化率", "勒夏特列"]),
    ("化学反应与能量", ["热化学", "燃烧热", "中和热", "反应热", "焓变", "能量", "放热", "吸热", "键能", "化学键"]),
    ("物质结构与周期律", ["周期", "晶体", "原子结构", "分子"]),
    ("离子反应与溶液", ["离子", "溶液", "浓度", "物质的量", "摩尔", "阿伏", "分散系", "盐", "水解", "电离", "滴定"]),
    ("元素化合物", ["硫", "氯", "氮", "钠", "金属", "非金属", "化合物", "氧化", "还原", "酸", "碱", "铵", "氨", "硝酸", "硫酸"]),
]


def coarse_module(subject, tags):
    text = " ".join(tags or [])
    rules = PHY_RULES if subject == "physics" else CHEM_RULES
    for name, kws in rules:
        if any(k in text for k in kws):
            return name
    return "其他"


def options_text(r):
    return "\n".join(f"{k}. {v}" for k, v in (r.get("options") or {}).items())


def tags_text(r):
    tags = r.get("knowledge_tags") or []
    return "、".join(str(t) for t in tags) if isinstance(tags, list) else str(tags)


# ---------- 归因 / 分布 ----------
def visual_attr(r):
    label, conf = classify(r)
    conclusion = "确认模型错误" if conf == "规则确定" else "AI 预归因·待人工复核"
    return rule_forecast(r), label, label, conclusion, CONF_NOTE[conf]


# 文本归因来自预归因清单；图文归因按规则预判
def merged_review():
    items = []
    for r in text_rows:
        if r["is_correct"]:
            continue
        a = text_attr[r["id"]]
        items.append(("纯文本", "纯文本基线", r, a["forecast"],
                      a["etype"] or "原因未明", a["main"] or "原因未明", a["conclusion"], a["note"]))
    for r in vis_rows:
        if r["is_correct"]:
            continue
        fc, et, main, concl, note = visual_attr(r)
        items.append(("图文", r["_batch"], r, fc, et, main, concl, note))
    return items


review_items = merged_review()

# 错误类型分布：文本按清单归因，图文按规则预判
dist = {t: {"text_chem": 0, "text_phy": 0, "vis_chem": 0, "vis_phy": 0} for t in ALL_TYPES}
for modal, _, r, _, etype, _, _, _ in review_items:
    if modal == "纯文本":
        bucket = "text_chem" if r["subject"] == "chemistry" else "text_phy"
    else:
        bucket = "vis_chem" if r["subject"] == "chemistry" else "vis_phy"
    dist[etype][bucket] += 1

# 模块分布
def module_stat(rs):
    mod = defaultdict(lambda: [0, 0])
    for r in rs:
        m = coarse_module(r["subject"], r.get("knowledge_tags"))
        mod[(r["subject"], m)][0] += 1
        if r["is_correct"]:
            mod[(r["subject"], m)][1] += 1
    return mod


mod_text = module_stat(text_rows)
mod_vis = module_stat(vis_rows)

wb = Workbook()

# ============ Sheet 1：模型配置 ============
ws1 = wb.active
ws1.title = "模型配置"
config_rows = [
    ("模型身份", "模型名称", "gemma3:4b（Gemma 3 4B）"),
    ("模型身份", "模型 ID", "68ceab7e468a"),
    ("模型身份", "模型大小", "3.35 GB"),
    ("模型配置", "架构", "gemma3"),
    ("模型配置", "参数量", "3.9B"),
    ("模型配置", "量化方式", "Q4_K_M"),
    ("模型配置", "上下文长度", "131072"),
    ("模型配置", "视觉能力", "支持图文（capabilities: completion、vision；视觉投影 CLIP 419.82M）"),
    ("模型配置", "思考模式", "未启用显式思考（disabled；模板无 think 标签）"),
    ("模型配置", "模型默认参数", "top_p=0.95、top_k=64、temperature=1（本次调用温度覆盖为 0）"),
    ("运行环境", "Ollama 版本", "0.40.16"),
    ("运行环境", "操作系统", "Windows 11 家庭版 中文版（10.0.26200）"),
    ("运行环境", "CPU", "12th Gen Intel Core i7-1260U"),
    ("运行环境", "内存", "15.7 GB"),
    ("运行环境", "显卡", "Intel Iris Xe 核显（无独立 GPU）"),
    ("运行环境", "服务地址", "http://127.0.0.1:11434（本机回环）"),
    ("推理配置", "对话方式", "每题独立请求"),
    ("推理配置", "示例数量", "0-shot"),
    ("推理配置", "提示词版本", "纯文本 v1-zero-shot；图文 v1-zero-shot-vision"),
    ("推理配置", "温度", "0"),
    ("推理配置", "输出格式", 'JSON {"answers":["A"]}（format=json）'),
    ("推理配置", "输出上限", "num_predict=64 token"),
    ("推理配置", "单题超时", "120 秒"),
    ("推理配置", "重试次数", "连接失败最多 2 次"),
    ("推理配置", "流式", "关闭（stream=False）"),
    ("推理配置", "图片输入", "纯文本：仅题干文字；图文：题干图 + 选项位图同喂模型"),
    ("实验身份", "纯文本题集", "501 题（化学 423 / 物理 78；单选 495 / 多选 6），日志 run_full_20261118_145633.jsonl"),
    ("实验身份", "图文题集", "1486 题（化学 331 / 物理 1155；单选 1480 / 多选 6），三批 run_visual_50_20261119_000818 / run_visual_50_b_20261119_083706 / run_visual_rest_20261122_191016"),
    ("实验身份", "合并总题库", "1987 题（纯文本 501 + 图文 1486），两套题集 id 零重叠"),
    ("实验身份", "评测日期", "纯文本 2026-11-18；图文 2026-11-19 至 2026-11-23"),
    ("实验身份", "执行人", "武悦楷卉（20241100127）"),
    ("实验身份", "判分口径", "选项集合完全一致；统一大小写、去重、字母排序"),
]
ws1.append(["字段组", "字段", "取值"])
for c in range(1, 4):
    cell = ws1.cell(1, c)
    cell.fill = HEADER_FILL; cell.font = HEADER_FONT; cell.alignment = CENTER; cell.border = BORDER
for group, field, value in config_rows:
    ws1.append([group, field, value])
r = 2
while r <= len(config_rows) + 1:
    g = ws1.cell(r, 1).value
    end = r
    while end + 1 <= len(config_rows) + 1 and ws1.cell(end + 1, 1).value == g:
        end += 1
    if end > r:
        ws1.merge_cells(start_row=r, start_column=1, end_row=end, end_column=1)
    ws1.cell(r, 1).fill = GROUP_FILL
    ws1.cell(r, 1).font = GROUP_FONT
    ws1.cell(r, 1).alignment = CENTER
    r = end + 1
for row in ws1.iter_rows(min_row=2, max_row=len(config_rows) + 1, min_col=2, max_col=3):
    for cell in row:
        cell.font = BODY; cell.alignment = LEFT
for rr in range(1, len(config_rows) + 2):
    for cc in range(1, 4):
        ws1.cell(rr, cc).border = BORDER
ws1.column_dimensions["A"].width = 12
ws1.column_dimensions["B"].width = 18
ws1.column_dimensions["C"].width = 66
ws1.freeze_panes = "A2"

# ============ Sheet 2：主结果总览 ============
ws2 = wb.create_sheet("主结果总览")
ws2.merge_cells("A1:J1")
ws2["A1"] = "Gemma 3-4B 基线 · 纯文本 / 图文 / 合并池 主结果总览（共 1987 题）"
ws2["A1"].font = TITLE_FONT; ws2["A1"].alignment = LEFT
ov_header = ["分组", "模态", "计划题数", "完成数", "答对", "答错", "失败", "格式无效", "准确率", "中位耗时(s)"]
ws2.append(ov_header)
for c in range(1, 11):
    cell = ws2.cell(2, c)
    cell.fill = HEADER_FILL; cell.font = HEADER_FONT; cell.alignment = CENTER; cell.border = BORDER

modes = [("纯文本", text_m), ("图文", visual_m), ("合并池", pool_m)]
rr = 3
for cn, key in GROUP_CN:
    start = rr
    for mode_name, m in modes:
        mm = m[key]
        med = "—" if mode_name == "合并池" else mm["latency_median"]
        ws2.append([cn, mode_name, mm["planned"], mm["returned"], mm["correct"], mm["wrong"],
                    mm["failed"], mm["format_invalid"], mm["acc_completed"], med])
        for c in range(1, 11):
            cell = ws2.cell(rr, c); cell.font = BODY; cell.alignment = CENTER; cell.border = BORDER
        ws2.cell(rr, 9).number_format = "0.00%"
        if isinstance(med, (int, float)):
            ws2.cell(rr, 10).number_format = "0.000"
        rr += 1
    if rr - start > 1:
        ws2.merge_cells(start_row=start, start_column=1, end_row=rr - 1, end_column=1)
        ws2.cell(start, 1).alignment = CENTER

note_start = rr + 1
ov_notes = [
    "口径说明",
    f"纯文本：501 题（化学 423 / 物理 78；单选 495 / 多选 6）；图文：1486 题（化学 331 / 物理 1155；单选 1480 / 多选 6）；两套题集 id 零重叠。",
    f"合并池为两套题集粗口径汇总：总体 {pool_m['总体']['correct']}/{pool_m['总体']['planned']}（{pool_m['总体']['acc_completed']*100:.2f}%）；两套题集构成不同，模态能力对比以分列准确率为准，合并池不作为同一题集的图文消融对照。",
    "中位耗时不跨模态合并：纯文本无图片输入，图文含题干图 + 选项位图，耗时量级不同，故合并池耗时标「—」。",
    "判分口径一致：选项集合完全一致（统一大小写、去重、字母排序）；0-shot、temperature=0、num_predict=64。",
    f"待复核：纯文本错题 {text_m['总体']['wrong']} 道；图文待复核 {visual_m['总体']['wrong'] + visual_m['总体']['format_invalid']} 道（错题 {visual_m['总体']['wrong']} + 格式无效 {visual_m['总体']['format_invalid']}）；合并待复核 {len(review_items)} 道，明细见「错题复核清单」。",
]
for i, text in enumerate(ov_notes):
    ws2.merge_cells(start_row=note_start + i, start_column=1, end_row=note_start + i, end_column=10)
    cell = ws2.cell(note_start + i, 1, text)
    cell.alignment = LEFT
    cell.font = BOLD if i == 0 else BODY
for i, w in enumerate([10, 10, 10, 10, 8, 8, 8, 10, 10, 12], 1):
    ws2.column_dimensions[get_column_letter(i)].width = w
ws2.freeze_panes = "A3"

# ============ 逐题明细通用写入 ============
def write_detail(ws, headers, rows_iter, widths, left_cols):
    ws.append(headers)
    for c in range(1, len(headers) + 1):
        cell = ws.cell(1, c)
        cell.fill = HEADER_FILL; cell.font = HEADER_FONT_S; cell.alignment = CENTER; cell.border = BORDER
    for row in rows_iter:
        ws.append(row)
    max_row = ws.max_row
    for row in ws.iter_rows(min_row=2, max_row=max_row, min_col=1, max_col=len(headers)):
        for cell in row:
            cell.font = BODY; cell.border = BORDER
            cell.alignment = LEFT if cell.column in left_cols else CENTER
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max_row}"
    return max_row

# ============ Sheet 3：纯文本逐题明细 ============
ws3 = wb.create_sheet("纯文本逐题明细")
h3 = ["题号", "学科", "题型", "知识点标签", "题干", "选项", "标准答案", "模型答案",
      "判分状态", "是否正确", "规则预判形态", "耗时(s)", "时间戳", "模型原始返回"]

def text_detail_rows():
    for r in text_rows:
        attr = text_attr.get(r["id"])
        forecast = attr["forecast"] if attr else rule_forecast(r)
        yield [
            r["id"], SUBJ_CN.get(r["subject"], r["subject"]), TYPE_CN.get(r["question_type"], r["question_type"]),
            tags_text(r), r["stem"], options_text(r), "".join(r["gold_answer"]), "".join(r["model_answer"]),
            STATUS_CN.get(r["score_status"], r["score_status"]), "是" if r["is_correct"] else "否",
            forecast, r.get("latency_sec"), r.get("timestamp"), r.get("raw_output"),
        ]

write_detail(ws3, h3, text_detail_rows(),
             [14, 7, 7, 16, 40, 30, 9, 9, 9, 8, 18, 8, 20, 24],
             left_cols=(5, 6, 14))

# ============ Sheet 4：图文逐题明细 ============
ws4 = wb.create_sheet("图文逐题明细")
h4 = ["题号", "批次", "学科", "题型", "知识点标签", "题干", "选项", "标准答案", "模型答案",
      "判分状态", "是否正确", "图片数", "规则预判形态", "耗时(s)", "时间戳", "模型原始返回"]

def vis_detail_rows():
    for r in vis_rows:
        yield [
            r["id"], r["_batch"], SUBJ_CN.get(r["subject"], r["subject"]), TYPE_CN.get(r["question_type"], r["question_type"]),
            tags_text(r), r["stem"], options_text(r), "".join(r["gold_answer"]), "".join(r["model_answer"]),
            STATUS_CN.get(r["score_status"], r["score_status"]), "是" if r["is_correct"] else "否",
            r.get("image_count", 0), rule_forecast(r), r.get("latency_sec"), r.get("timestamp"), r.get("raw_output"),
        ]

write_detail(ws4, h4, vis_detail_rows(),
             [14, 8, 7, 7, 16, 40, 30, 9, 9, 9, 8, 7, 18, 8, 20, 24],
             left_cols=(6, 7, 16))

# ============ Sheet 5：合并总题库 ============
ws5 = wb.create_sheet("合并总题库")
h5 = ["模态", "题号", "来源批次", "学科", "题型", "知识点标签", "题干", "选项", "标准答案",
      "模型答案", "判分状态", "是否正确", "图片数", "耗时(s)", "时间戳"]

def pooled_rows():
    for r in text_rows:
        yield [
            "纯文本", r["id"], "纯文本基线", SUBJ_CN.get(r["subject"], r["subject"]),
            TYPE_CN.get(r["question_type"], r["question_type"]), tags_text(r), r["stem"], options_text(r),
            "".join(r["gold_answer"]), "".join(r["model_answer"]),
            STATUS_CN.get(r["score_status"], r["score_status"]), "是" if r["is_correct"] else "否",
            0, r.get("latency_sec"), r.get("timestamp"),
        ]
    for r in vis_rows:
        yield [
            "图文", r["id"], r["_batch"], SUBJ_CN.get(r["subject"], r["subject"]),
            TYPE_CN.get(r["question_type"], r["question_type"]), tags_text(r), r["stem"], options_text(r),
            "".join(r["gold_answer"]), "".join(r["model_answer"]),
            STATUS_CN.get(r["score_status"], r["score_status"]), "是" if r["is_correct"] else "否",
            r.get("image_count", 0), r.get("latency_sec"), r.get("timestamp"),
        ]

write_detail(ws5, h5, pooled_rows(),
             [8, 14, 10, 7, 7, 16, 40, 30, 9, 9, 9, 8, 7, 8, 20],
             left_cols=(7, 8))

# ============ Sheet 6：错题复核清单（合并） ============
ws6 = wb.create_sheet("错题复核清单")
h6 = ["模态", "题号", "来源批次", "学科", "题型", "知识点标签", "题干", "选项", "标准答案",
      "模型答案", "模型原始返回", "耗时(s)", "规则预判形态", "错误类型(可多标)", "主要原因",
      "复核结论", "复核人", "备注"]
ws6.append(h6)
for c in range(1, len(h6) + 1):
    cell = ws6.cell(1, c)
    cell.fill = HEADER_FILL; cell.font = HEADER_FONT_S; cell.alignment = CENTER; cell.border = BORDER

for modal, source, r, fc, etype, main, concl, note in review_items:
    ws6.append([
        modal, r["id"], source, SUBJ_CN.get(r["subject"], r["subject"]), TYPE_CN.get(r["question_type"], r["question_type"]),
        tags_text(r), r["stem"], options_text(r), "".join(r["gold_answer"]), "".join(r["model_answer"]),
        r.get("raw_output"), r.get("latency_sec"), fc, etype, main, concl, "", note,
    ])
max_row6 = ws6.max_row
for row in ws6.iter_rows(min_row=2, max_row=max_row6, min_col=1, max_col=len(h6)):
    for cell in row:
        cell.font = BODY; cell.border = BORDER
        cell.alignment = LEFT if cell.column in (7, 8, 11, 18) else CENTER

REVIEW_CONCLUSIONS = ["确认模型错误", "题目/答案存疑", "数据问题待清洗", "其他"]
dv_type = DataValidation(type="list", formula1='"' + ",".join(ALL_TYPES) + '"', allow_blank=True)
dv_main = DataValidation(type="list", formula1='"' + ",".join(ALL_TYPES) + '"', allow_blank=True)
dv_concl = DataValidation(type="list", formula1='"' + ",".join(REVIEW_CONCLUSIONS) + '"', allow_blank=True)
ws6.add_data_validation(dv_type); ws6.add_data_validation(dv_main); ws6.add_data_validation(dv_concl)
dv_type.add(f"N2:N{max_row6}"); dv_main.add(f"O2:O{max_row6}"); dv_concl.add(f"P2:P{max_row6}")
widths6 = [8, 14, 10, 7, 7, 16, 40, 30, 9, 9, 24, 8, 18, 16, 14, 16, 9, 18]
for i, w in enumerate(widths6, 1):
    ws6.column_dimensions[get_column_letter(i)].width = w
ws6.freeze_panes = "C2"
ws6.auto_filter.ref = f"A1:{get_column_letter(len(h6))}{max_row6}"

# ============ Sheet 7：错误类型分布 ============
ws7 = wb.create_sheet("错误类型分布")
ws7.merge_cells("A1:G1")
ws7["A1"] = "错误类型分布（AI 预归因，待人工复核；纯文本 + 图文合并）"
ws7["A1"].font = TITLE_FONT
h7 = ["错误类型", "纯文本化学", "纯文本物理", "图文化学", "图文物理", "合计", "占合计比例"]
for j, h in enumerate(h7, 1):
    cell = ws7.cell(2, j, h); cell.fill = HEADER_FILL; cell.font = HEADER_FONT_S; cell.alignment = CENTER; cell.border = BORDER

total_review = len(review_items)
ordered = sorted(ALL_TYPES, key=lambda t: -(dist[t]["text_chem"] + dist[t]["text_phy"] + dist[t]["vis_chem"] + dist[t]["vis_phy"]))
r = 3
for t in ordered:
    d = dist[t]
    cnt = d["text_chem"] + d["text_phy"] + d["vis_chem"] + d["vis_phy"]
    ws7.append([t, d["text_chem"], d["text_phy"], d["vis_chem"], d["vis_phy"], cnt, cnt / total_review if total_review else 0])
    for c in range(1, 8):
        cell = ws7.cell(r, c); cell.font = BODY; cell.border = BORDER
        cell.alignment = CENTER if c > 1 else LEFT
    ws7.cell(r, 7).number_format = "0.0%"
    r += 1
t_tc = sum(dist[t]["text_chem"] for t in ALL_TYPES)
t_tp = sum(dist[t]["text_phy"] for t in ALL_TYPES)
t_vc = sum(dist[t]["vis_chem"] for t in ALL_TYPES)
t_vp = sum(dist[t]["vis_phy"] for t in ALL_TYPES)
ws7.append(["合计", t_tc, t_tp, t_vc, t_vp, total_review, 1.0])
for c in range(1, 8):
    cell = ws7.cell(r, c); cell.font = BOLD; cell.border = BORDER
    cell.alignment = CENTER if c > 1 else LEFT
ws7.cell(r, 7).number_format = "0.0%"
note_row = r + 2
notes7 = [
    "口径说明：",
    "1. 本表为 AI 预归因，非人工终审；纯文本归因沿用「错题复核清单_预归因.xlsx」定稿预判，图文按同一套规则预判。",
    "2. 仅“多选漏选或多选”“格式”为规则确定，其余为关键词 / 信号预判，需人工复核。",
    f"3. 占比分母为合并待复核记录总数 {total_review}；纯文本 {t_tc + t_tp}（化学 {t_tc}、物理 {t_tp}），图文 {t_vc + t_vp}（化学 {t_vc}、物理 {t_vp}，含 2 道格式无效）。",
]
for i, ntext in enumerate(notes7):
    ws7.merge_cells(start_row=note_row + i, start_column=1, end_row=note_row + i, end_column=7)
    ws7.cell(note_row + i, 1, ntext).font = BOLD if i == 0 else BODY
    ws7.cell(note_row + i, 1).alignment = LEFT
for i, w in enumerate([18, 10, 10, 10, 10, 10, 12], 1):
    ws7.column_dimensions[get_column_letter(i)].width = w

# ============ Sheet 8：知识模块分布 ============
ws8 = wb.create_sheet("知识模块分布")
ws8.merge_cells("A1:E1")
ws8["A1"] = "知识模块分布（题数 / 答对 / 准确率，按模态、学科与模块）"
ws8["A1"].font = TITLE_FONT
h8 = ["模态", "学科·模块", "题数", "答对", "准确率"]
for j, h in enumerate(h8, 1):
    cell = ws8.cell(2, j, h); cell.fill = HEADER_FILL; cell.font = HEADER_FONT_S; cell.alignment = CENTER; cell.border = BORDER
r = 3
for modal, mod in (("纯文本", mod_text), ("图文", mod_vis)):
    for s in ("chemistry", "physics"):
        items = [(m, v) for (ss, m), v in mod.items() if ss == s]
        items.sort(key=lambda x: -(x[1][1] / x[1][0] if x[1][0] else 0))
        for m, (n, c) in items:
            ws8.append([modal, f"{SUBJ_CN[s]}·{m}", n, c, c / n if n else 0])
            for j in range(1, 6):
                cell = ws8.cell(r, j); cell.font = BODY; cell.border = BORDER
                cell.alignment = CENTER if j > 1 else LEFT
            ws8.cell(r, 5).number_format = "0.00%"
            r += 1
for i, w in enumerate([10, 20, 8, 8, 10], 1):
    ws8.column_dimensions[get_column_letter(i)].width = w

# ============ Sheet 9：成绩对比图 ============
wc = wb.create_sheet("成绩对比图")
wc.merge_cells("A1:D1")
wc["A1"] = "分科 / 总体准确率对比（纯文本 vs 图文）"; wc["A1"].font = TITLE_FONT
comp_header = ["分组", "纯文本准确率", "图文准确率"]
for j, h in enumerate(comp_header, 1):
    cell = wc.cell(2, j, h); cell.fill = HEADER_FILL; cell.font = HEADER_FONT_S; cell.alignment = CENTER; cell.border = BORDER
comp_rows = [("总体", "总体"), ("化学", "chemistry"), ("物理", "physics"), ("单选", "single_choice"), ("多选", "multiple_choice")]
rr = 3
for cn, key in comp_rows:
    wc.cell(rr, 1, cn); wc.cell(rr, 2, text_m[key]["acc_completed"]); wc.cell(rr, 3, visual_m[key]["acc_completed"])
    wc.cell(rr, 2).number_format = "0.00%"; wc.cell(rr, 3).number_format = "0.00%"
    for j in range(1, 4):
        cell = wc.cell(rr, j); cell.font = BODY; cell.border = BORDER
        cell.alignment = CENTER if j > 1 else LEFT
    rr += 1
for i, w in enumerate([12, 14, 14], 1):
    wc.column_dimensions[get_column_letter(i)].width = w
ch1 = BarChart(); ch1.type = "col"; ch1.title = "总体 / 分科准确率对比"; ch1.y_axis.title = "准确率"
ch1.add_data(Reference(wc, min_col=2, max_col=3, min_row=2, max_row=5), titles_from_data=True)
ch1.set_categories(Reference(wc, min_col=1, min_row=3, max_row=5))
ch1.height = 8; ch1.width = 16
wc.add_chart(ch1, "E2")
ch2 = BarChart(); ch2.type = "col"; ch2.title = "题型准确率对比"; ch2.y_axis.title = "准确率"
ch2.add_data(Reference(wc, min_col=2, max_col=3, min_row=2, max_row=7), titles_from_data=True)
ch2.set_categories(Reference(wc, min_col=1, min_row=6, max_row=7))
ch2.height = 8; ch2.width = 16
wc.add_chart(ch2, "E18")

# ============ Sheet 10：错误分布图 ============
ws10 = wb.create_sheet("错误分布图")
chart = BarChart(); chart.type = "bar"; chart.title = "合并待复核记录错误类型分布（AI 预归因）"
chart.y_axis.title = "错误类型"; chart.x_axis.title = "记录数"
data = Reference(ws7, min_col=6, min_row=2, max_row=2 + len(ordered))
cats = Reference(ws7, min_col=1, min_row=3, max_row=2 + len(ordered))
chart.add_data(data, titles_from_data=True); chart.set_categories(cats)
chart.height = 10; chart.width = 20; chart.legend = None
ws10.add_chart(chart, "B2")

# ============ Sheet 11：数据处理总表 ============
ws11 = wb.create_sheet("数据处理总表")
ws11.merge_cells("A1:E1")
ws11["A1"] = "数据处理总表（gemma3:4b 基线 · 纯文本 501 + 图文 1486，合并 1987）"
ws11["A1"].font = TITLE_FONT; ws11["A1"].alignment = LEFT
for j, h in enumerate(["口径", "化学", "物理", "合计", "备注"], 1):
    cell = ws11.cell(2, j, h); cell.fill = HEADER_FILL; cell.font = HEADER_FONT_S; cell.alignment = CENTER; cell.border = BORDER

pool_chem = len(pool["chemistry"]); pool_phy = len(pool["physics"])
raw_chem_v = 1567; raw_phy_v = 1307
rows11 = [
    ("【纯文本】原始收集记录", 424, 79, 503, "化学 questions.json / 物理纯文本 JSON 原始条数"),
    ("【纯文本】重复记录", 2, 0, 2, "化学 1 组：CHEM-0382 与 CHEM-1271 题干+选项+答案完全一致；保留未去重，待组长确认"),
    ("【纯文本】答案缺失或异常", 0, 0, 0, "答案缺失 0、答案越界 0"),
    ("【纯文本】其他剔除记录（残缺剔除）", 1, 1, 2, "CHEM-0525 缺 A 选项；PHY_002034 缺 D 选项"),
    ("【纯文本】最终复核通过", 423, 78, 501, "与 dataset_eval.json 一致；2 道重复题含在通过集内"),
    ("【图文】原始收集记录", raw_chem_v, raw_phy_v, raw_chem_v + raw_phy_v, "化学 / 物理解压包 questions.json 原始条数"),
    ("【图文】重复记录", 0, 0, 0, "未检出题干 + 选项 + 答案完全一致的严格重复"),
    ("【图文】答案缺失或异常", 0, 0, 0, "答案缺失 0、答案越界 0"),
    ("【图文】其他剔除记录（非选择 / 选项残缺 / 无有效位图）", raw_chem_v - pool_chem, raw_phy_v - pool_phy,
     (raw_chem_v - pool_chem) + (raw_phy_v - pool_phy), "非选择题、选项残缺、答案缺失、无有效位图；伪 HTML 占位图 2 张"),
    ("【图文】最终复核通过（可纳入图文题池）", pool_chem, pool_phy, pool_chem + pool_phy, "与 visual_pool.json 一致"),
    ("合并：正式参与评测", 423 + pool_chem, 78 + pool_phy, 501 + pool_chem + pool_phy,
     "纯文本 501 全部完成（失败 0、无效 0）；图文 1486 全部完成（失败 0、格式无效 2）"),
]
r = 3
for name, cv, pv, tv, note in rows11:
    ws11.cell(r, 1, name); ws11.cell(r, 2, cv); ws11.cell(r, 3, pv); ws11.cell(r, 4, tv); ws11.cell(r, 5, note)
    for j in range(1, 6):
        cell = ws11.cell(r, j); cell.border = BORDER; cell.font = BODY
        cell.alignment = LEFT if j in (1, 5) else CENTER
    r += 1
ws11.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5)
ws11.cell(r, 1, "勾稽：纯文本 503 − 残缺剔除 2 = 501；图文原始 %d − 其他剔除 %d = 题池 %d；合并正式评测 501 + %d = %d。"
          % (raw_chem_v + raw_phy_v, (raw_chem_v - pool_chem) + (raw_phy_v - pool_phy),
             pool_chem + pool_phy, pool_chem + pool_phy, 501 + pool_chem + pool_phy))
ws11.cell(r, 1).font = BOLD; ws11.cell(r, 1).alignment = LEFT
r += 1
ws11.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5)
ws11.cell(r, 1, "口径：两套题集独立规整、id 零重叠；纯文本为文字题干，图文题干图与选项位图同喂模型。")
ws11.cell(r, 1).font = BODY; ws11.cell(r, 1).alignment = LEFT
for i, w in enumerate([30, 8, 8, 8, 52], 1):
    ws11.column_dimensions[get_column_letter(i)].width = w

# ---------- 保存 ----------
wb.save(OUT)
print("已保存:", OUT)
print("工作表:", wb.sheetnames)
print("纯文本:", text_m["总体"]["planned"], "答对:", text_m["总体"]["correct"], "图文:", visual_m["总体"]["planned"],
      "答对:", visual_m["总体"]["correct"], "合并:", pool_m["总体"]["planned"], "答对:", pool_m["总体"]["correct"])
print("合并待复核:", len(review_items), "文本:", text_m["总体"]["wrong"], "图文:", visual_m["总体"]["wrong"] + visual_m["总体"]["format_invalid"])
print("错误类型合计校验:", t_tc + t_tp + t_vc + t_vp)
