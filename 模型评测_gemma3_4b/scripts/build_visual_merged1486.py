# -*- coding: utf-8 -*-
"""
三批图文基线合并（第一批 100 + 第二批 100 + 第三批 1286，id 零重叠，共 1486 道，题池全量）生成总工作簿。
版式复用 build_visual_merged200.py：模型配置 / 主结果 / 知识模块分布 / 成绩对比图 /
错题复核清单 / 填写说明 / 错误类型分布 / 错误分布图 / 数据处理总表。
数据全部来自本机三份 JSONL、visual_pool.json，不手工编造。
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
B1_JSONL = os.path.join(BASE, "results", "run_visual_50_20261119_000818.jsonl")
B2_JSONL = os.path.join(BASE, "results", "run_visual_50_b_20261119_083706.jsonl")
B3_JSONL = os.path.join(BASE, "results", "run_visual_rest_20261122_191016.jsonl")
TEXT_JSONL = os.path.join(BASE, "results", "run_full_20261118_145633.jsonl")
POOL = os.path.join(BASE, "visual_pool.json")
OUT = os.path.join(BASE, "gemma3_4b_图文基线结果_合并_1486.xlsx")

# ---------- 样式常量（与原表一致） ----------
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

# ---------- 读取三批数据 ----------
def load_jsonl(path):
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


r1 = load_jsonl(B1_JSONL)
r2 = load_jsonl(B2_JSONL)
r3 = load_jsonl(B3_JSONL)
# 批次按来源文件标注（内存内标记，不写回日志）；run_id 因断点续跑可能混入更早值，不能用作批次依据
for _r in r1:
    _r["_batch"] = "第一批"
for _r in r2:
    _r["_batch"] = "第二批"
for _r in r3:
    _r["_batch"] = "第三批"
rows = r1 + r2 + r3
text_rows = load_jsonl(TEXT_JSONL)  # 纯文本基线 501 题（独立题集，与图文 id 零重叠）
pool = json.load(open(POOL, encoding="utf-8"))

# 保险：校验 id 零重叠且全覆盖题池
ids1, ids2, ids3 = {r["id"] for r in r1}, {r["id"] for r in r2}, {r["id"] for r in r3}
assert not (ids1 & ids2), f"第一批/第二批重叠：{ids1 & ids2}"
assert not (ids1 & ids3), f"第一批/第三批重叠：{ids1 & ids3}"
assert not (ids2 & ids3), f"第二批/第三批重叠：{ids2 & ids3}"
pool_ids = {x["id"] for x in pool["physics"]} | {x["id"] for x in pool["chemistry"]}
assert set(ids1 | ids2 | ids3) == pool_ids, "评测题集与题池不一致"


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
        "latency_mean": round(statistics.mean(lat), 3) if lat else None,
        "latency_median": round(statistics.median(lat), 3) if lat else None,
        "latency_max": round(max(lat), 3) if lat else None,
    }


ov = metrics(rows)
by_subj = {
    "chemistry": metrics([r for r in rows if r["subject"] == "chemistry"]),
    "physics": metrics([r for r in rows if r["subject"] == "physics"]),
}
by_type = {
    "single_choice": metrics([r for r in rows if r["question_type"] == "single_choice"]),
    "multiple_choice": metrics([r for r in rows if r["question_type"] == "multiple_choice"]),
}

# 纯文本 / 图文 / 合并池 对照分组
GROUP_CN = [("总体", "总体"), ("化学", "chemistry"), ("物理", "physics"),
            ("单选", "single_choice"), ("多选", "multiple_choice")]


def group_split(rs):
    return {
        "总体": rs,
        "chemistry": [r for r in rs if r["subject"] == "chemistry"],
        "physics": [r for r in rs if r["subject"] == "physics"],
        "single_choice": [r for r in rs if r["question_type"] == "single_choice"],
        "multiple_choice": [r for r in rs if r["question_type"] == "multiple_choice"],
    }


_t_split, _v_split, _p_split = group_split(text_rows), group_split(rows), group_split(text_rows + rows)
text_m = {k: metrics(v) for k, v in _t_split.items()}
visual_m = {k: metrics(v) for k, v in _v_split.items()}
pool_m = {k: metrics(v) for k, v in _p_split.items()}

# ---------- 预归因规则（与 fill_review.py / build_visual_final.py 一致） ----------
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


# ---------- 知识模块归并 ----------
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


mod = defaultdict(lambda: [0, 0])
for r in rows:
    m = coarse_module(r["subject"], r.get("knowledge_tags"))
    mod[(r["subject"], m)][0] += 1
    if r["is_correct"]:
        mod[(r["subject"], m)][1] += 1

review = [r for r in rows if not r["is_correct"]]
dist = defaultdict(lambda: {"chemistry": 0, "physics": 0})
for r in review:
    label, _conf = classify(r)
    dist[label][r["subject"]] += 1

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
    ("推理配置", "提示词版本", "v1-zero-shot-vision"),
    ("推理配置", "温度", "0"),
    ("推理配置", "输出格式", 'JSON {"answers":["A"]}（format=json）'),
    ("推理配置", "输出上限", "num_predict=64 token"),
    ("推理配置", "单题超时", "120 秒"),
    ("推理配置", "重试次数", "连接失败最多 2 次"),
    ("推理配置", "流式", "关闭（stream=False）"),
    ("推理配置", "图片输入", "题干图 + 选项位图同喂模型"),
    ("实验身份", "批次 / 日志", "第一批 run_visual_50_20261119_000818.jsonl；第二批 run_visual_50_b_20261119_083706.jsonl；第三批 run_visual_rest_20261122_191016.jsonl"),
    ("实验身份", "数据集版本", "visual_pool.json 题池全量 1486 题（化学 331 / 物理 1155；单选 1480 / 多选 6）；三批 id 零重叠"),
    ("实验身份", "抽样口径", "第一、二批各 100 为物理/化学抽样基线；第三批 1286 为题池剩余全量（物理 1055、化学 231）；三批合并覆盖题池全量 1486，非抽样"),
    ("实验身份", "剔除清单", "2 张伪 HTML 占位图：CHEM_000451、CHEM_000232 的 img_01.png"),
    ("实验身份", "评测日期", "2026-11-19 至 2026-11-23"),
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
ws1.column_dimensions["C"].width = 62
ws1.freeze_panes = "A2"

# ============ Sheet 2：主结果 ============
ws2 = wb.create_sheet("主结果")
ws2.merge_cells("A1:J1")
ws2["A1"] = "Gemma 3-4B 图文基线 · 主结果表（三批合并 1486 题，题池全量）"
ws2["A1"].font = TITLE_FONT
ws2["A1"].alignment = LEFT
main_header = ["模型", "纯文本 正确/题数（对照）", "图文 正确/题数", "物理准确率", "化学准确率", "格式无效率", "中位耗时"]
ws2.append(main_header)
for c in range(1, 8):
    cell = ws2.cell(2, c)
    cell.fill = HEADER_FILL; cell.font = HEADER_FONT; cell.alignment = CENTER; cell.border = BORDER
main_row = [
    "Gemma 3-4B",
    "106/501",
    f"{ov['correct']}/{ov['planned']}",
    f"{by_subj['physics']['correct']}/{by_subj['physics']['planned']}（{by_subj['physics']['acc_completed']*100:.2f}%）",
    f"{by_subj['chemistry']['correct']}/{by_subj['chemistry']['planned']}（{by_subj['chemistry']['acc_completed']*100:.2f}%）",
    f"{ov['format_invalid']}/{ov['planned']}（{ov['format_invalid']/ov['planned']*100:.2f}%）",
    f"{ov['latency_median']}s",
]
ws2.append(main_row)
for c in range(1, 8):
    cell = ws2.cell(3, c); cell.font = BODY; cell.alignment = CENTER; cell.border = BORDER

ws2.cell(5, 1, "分科 / 分题型明细")
ws2.cell(5, 1).font = Font(name="微软雅黑", bold=True, size=11, color="133C9A")
detail_header = ["分组", "计划题数", "完成数", "答对", "答错", "失败", "格式无效", "已完成准确率", "端到端正确比例", "中位耗时(s)"]
ws2.append(detail_header)
for c in range(1, 11):
    cell = ws2.cell(6, c)
    cell.fill = HEADER_FILL; cell.font = HEADER_FONT_S; cell.alignment = CENTER; cell.border = BORDER

detail_rows = [
    ("总体", ov["planned"], ov["returned"], ov["correct"], ov["wrong"], ov["failed"], ov["format_invalid"], ov["acc_completed"], ov["acc_end_to_end"], ov["latency_median"]),
    ("化学", by_subj["chemistry"]["planned"], by_subj["chemistry"]["returned"], by_subj["chemistry"]["correct"], by_subj["chemistry"]["wrong"], by_subj["chemistry"]["failed"], by_subj["chemistry"]["format_invalid"], by_subj["chemistry"]["acc_completed"], by_subj["chemistry"]["acc_end_to_end"], by_subj["chemistry"]["latency_median"]),
    ("物理", by_subj["physics"]["planned"], by_subj["physics"]["returned"], by_subj["physics"]["correct"], by_subj["physics"]["wrong"], by_subj["physics"]["failed"], by_subj["physics"]["format_invalid"], by_subj["physics"]["acc_completed"], by_subj["physics"]["acc_end_to_end"], by_subj["physics"]["latency_median"]),
    ("单选", by_type["single_choice"]["planned"], by_type["single_choice"]["returned"], by_type["single_choice"]["correct"], by_type["single_choice"]["wrong"], by_type["single_choice"]["failed"], by_type["single_choice"]["format_invalid"], by_type["single_choice"]["acc_completed"], by_type["single_choice"]["acc_end_to_end"], by_type["single_choice"]["latency_median"]),
    ("多选", by_type["multiple_choice"]["planned"], by_type["multiple_choice"]["returned"], by_type["multiple_choice"]["correct"], by_type["multiple_choice"]["wrong"], by_type["multiple_choice"]["failed"], by_type["multiple_choice"]["format_invalid"], by_type["multiple_choice"]["acc_completed"], by_type["multiple_choice"]["acc_end_to_end"], by_type["multiple_choice"]["latency_median"]),
]
for row in detail_rows:
    ws2.append(list(row))
for rr in range(7, 7 + len(detail_rows)):
    for c in range(1, 11):
        cell = ws2.cell(rr, c); cell.font = BODY; cell.alignment = CENTER; cell.border = BORDER
    ws2.cell(rr, 8).number_format = "0.00%"
    ws2.cell(rr, 9).number_format = "0.00%"
    ws2.cell(rr, 10).number_format = "0.000"

macro = (by_subj["chemistry"]["acc_completed"] + by_subj["physics"]["acc_completed"]) / 2
note_start = 7 + len(detail_rows) + 1
notes = [
    "补充口径",
    f"完成率 = 取得返回题数 / 计划题数 = {ov['returned']}/{ov['planned']} = 100%",
    f"学科宏平均 =（化学 {by_subj['chemistry']['acc_completed']*100:.2f}% + 物理 {by_subj['physics']['acc_completed']*100:.2f}%）/ 2 = {macro*100:.2f}%",
    f"待人工复核记录：{len(review)} 道（错题 {ov['wrong']} + 格式无效 {ov['format_invalid']}，清单见「错题复核清单」工作表）",
    "判分口径：单选 / 多选均按选项集合完全一致；已返回但格式无效计入分母并按错误处理（本轮格式无效 2）",
    "全量说明：三批合并覆盖图文题池全量 1486；第一、二批各 100 为抽样，第三批 1286 为题池剩余全量（物理 1055、化学 231），三批 id 零重叠、与已跑两批不重复",
    "成绩与逐题记录来源：results/run_visual_50_20261119_000818.jsonl、results/run_visual_50_b_20261119_083706.jsonl、results/run_visual_rest_20261122_191016.jsonl 及各自同名 .summary.json",
]
for i, text in enumerate(notes):
    ws2.merge_cells(start_row=note_start + i, start_column=1, end_row=note_start + i, end_column=10)
    cell = ws2.cell(note_start + i, 1, text)
    cell.alignment = LEFT
    cell.font = BOLD if i == 0 else BODY
for i, w in enumerate([12, 18, 14, 14, 14, 12, 16, 14, 16, 12], 1):
    ws2.column_dimensions[get_column_letter(i)].width = w
ws2.freeze_panes = "A3"

# ============ Sheet 3：纯文本对照与总览 ============
ws2b = wb.create_sheet("纯文本对照与总览", index=2)
ws2b.merge_cells("A1:J1")
ws2b["A1"] = "纯文本基线 vs 图文基线 · 对照与合并总览（gemma3:4b）"
ws2b["A1"].font = TITLE_FONT
ws2b["A1"].alignment = LEFT
ov_header = ["分组", "模态", "计划题数", "完成数", "答对", "答错", "失败", "格式无效", "准确率", "中位耗时(s)"]
ws2b.append(ov_header)
for c in range(1, 11):
    cell = ws2b.cell(2, c)
    cell.fill = HEADER_FILL; cell.font = HEADER_FONT; cell.alignment = CENTER; cell.border = BORDER

modes = [("纯文本", text_m), ("图文", visual_m), ("合并池", pool_m)]
rr = 3
for cn, key in GROUP_CN:
    start = rr
    for mode_name, m in modes:
        mm = m[key]
        med = "—" if mode_name == "合并池" else mm["latency_median"]
        ws2b.append([cn, mode_name, mm["planned"], mm["returned"], mm["correct"], mm["wrong"],
                     mm["failed"], mm["format_invalid"], mm["acc_completed"], med])
        for c in range(1, 11):
            cell = ws2b.cell(rr, c); cell.font = BODY; cell.alignment = CENTER; cell.border = BORDER
        ws2b.cell(rr, 9).number_format = "0.00%"
        if isinstance(med, (int, float)):
            ws2b.cell(rr, 10).number_format = "0.000"
        rr += 1
    if rr - start > 1:
        ws2b.merge_cells(start_row=start, start_column=1, end_row=rr - 1, end_column=1)
        ws2b.cell(start, 1).alignment = CENTER

note_start = rr + 1
ov_notes = [
    "口径说明",
    f"纯文本：run_full_20261118_145633.jsonl，501 题（化学 423 / 物理 78；单选 495 / 多选 6）；图文：三批 run_visual_*.jsonl，1486 题（化学 331 / 物理 1155；单选 1480 / 多选 6）；两套题集 id 零重叠。",
    f"合并池为两套题集的粗口径汇总：总体 {pool_m['总体']['correct']}/{pool_m['总体']['planned']}（{pool_m['总体']['acc_completed']*100:.2f}%）；两套题集构成不同，模态能力对比以分列准确率为准，合并池不作为同一题集的图文消融对照。",
    "中位耗时不跨模态合并：纯文本无图片输入，图文含题干图 + 选项位图，耗时量级不同，故分列展示、不做池化。",
    "判分口径一致：选项集合完全一致（统一大小写、去重、字母排序）；0-shot、temperature=0、num_predict=64。",
    f"待复核：纯文本错题 {text_m['总体']['wrong']} 道；图文待复核 {len(review)} 道（错题 {ov['wrong']} + 格式无效 {ov['format_invalid']}），图文明细见「错题复核清单」。",
]
for i, text in enumerate(ov_notes):
    ws2b.merge_cells(start_row=note_start + i, start_column=1, end_row=note_start + i, end_column=10)
    cell = ws2b.cell(note_start + i, 1, text)
    cell.alignment = LEFT
    cell.font = BOLD if i == 0 else BODY
for i, w in enumerate([10, 10, 10, 10, 8, 8, 8, 10, 10, 12], 1):
    ws2b.column_dimensions[get_column_letter(i)].width = w
ws2b.freeze_panes = "A3"

# ============ Sheet 4：知识模块分布 ============
ws3 = wb.create_sheet("知识模块分布")
ws3.merge_cells("A1:F1")
ws3["A1"] = "知识模块分布（题数 / 答对 / 准确率，按学科与模块）"
ws3["A1"].font = TITLE_FONT
for j, h in enumerate(["学科", "知识模块", "题数", "答对", "答错", "准确率"], 1):
    cell = ws3.cell(2, j, h)
    cell.fill = HEADER_FILL; cell.font = HEADER_FONT_S; cell.alignment = CENTER; cell.border = BORDER
r = 3
for subj_key in ("chemistry", "physics"):
    items = [(m, v) for (s, m), v in mod.items() if s == subj_key]
    items.sort(key=lambda x: -x[1][0])
    subj_n = subj_c = 0
    for module, (n, c) in items:
        ws3.cell(r, 1, SUBJ_CN[subj_key]); ws3.cell(r, 2, module); ws3.cell(r, 3, n)
        ws3.cell(r, 4, c); ws3.cell(r, 5, n - c); ws3.cell(r, 6, c / n if n else 0)
        for j in range(1, 7):
            cell = ws3.cell(r, j); cell.font = BODY; cell.border = BORDER
            cell.alignment = LEFT if j == 2 else CENTER
        ws3.cell(r, 6).number_format = "0.00%"
        subj_n += n; subj_c += c; r += 1
    ws3.cell(r, 1, SUBJ_CN[subj_key]); ws3.cell(r, 2, "小计"); ws3.cell(r, 3, subj_n)
    ws3.cell(r, 4, subj_c); ws3.cell(r, 5, subj_n - subj_c); ws3.cell(r, 6, subj_c / subj_n if subj_n else 0)
    for j in range(1, 7):
        cell = ws3.cell(r, j); cell.font = BOLD; cell.border = BORDER
        cell.alignment = LEFT if j == 2 else CENTER
    ws3.cell(r, 6).number_format = "0.00%"
    r += 1
note_r = r + 1
mod_notes = [
    "口径说明：",
    "1. 图文题知识模块按知识点标签关键词归并；物理归并为电磁学 / 能量与功 / 力学与运动，化学归并为电化学 / 化学平衡 / 化学反应与能量 / 物质结构与周期律 / 离子反应与溶液 / 元素化合物，其余归「其他」。",
    "2. 准确率 = 答对 / 题数；分母为该模块题数。",
]
for i, ntext in enumerate(mod_notes):
    ws3.merge_cells(start_row=note_r + i, start_column=1, end_row=note_r + i, end_column=6)
    ws3.cell(note_r + i, 1, ntext).font = BOLD if i == 0 else BODY
    ws3.cell(note_r + i, 1).alignment = LEFT
for i, w in enumerate([8, 26, 8, 8, 8, 10], 1):
    ws3.column_dimensions[get_column_letter(i)].width = w

# ============ Sheet 4：成绩对比图 ============
wc = wb.create_sheet("成绩对比图")
wc["A1"] = "分科准确率"; wc["A1"].font = BOLD
for j, h in enumerate(["学科", "题数", "答对", "准确率"], 1):
    cell = wc.cell(2, j, h); cell.fill = HEADER_FILL; cell.font = HEADER_FONT_S; cell.alignment = CENTER; cell.border = BORDER
subj_rows = [("化学", by_subj["chemistry"]["returned"], by_subj["chemistry"]["correct"]),
             ("物理", by_subj["physics"]["returned"], by_subj["physics"]["correct"])]
rr = 3
for name, n, c in subj_rows:
    wc.cell(rr, 1, name); wc.cell(rr, 2, n); wc.cell(rr, 3, c); wc.cell(rr, 4, c / n if n else 0)
    wc.cell(rr, 4).number_format = "0.00%"
    for j in range(1, 5):
        wc.cell(rr, j).font = BODY; wc.cell(rr, j).border = BORDER
        wc.cell(rr, j).alignment = CENTER if j > 1 else LEFT
    rr += 1
wc["A8"] = "题型准确率"; wc["A8"].font = BOLD
for j, h in enumerate(["题型", "题数", "答对", "准确率"], 1):
    cell = wc.cell(9, j, h); cell.fill = HEADER_FILL; cell.font = HEADER_FONT_S; cell.alignment = CENTER; cell.border = BORDER
typ_rows = [("单选", by_type["single_choice"]["returned"], by_type["single_choice"]["correct"]),
            ("多选", by_type["multiple_choice"]["returned"], by_type["multiple_choice"]["correct"])]
rr = 10
for name, n, c in typ_rows:
    wc.cell(rr, 1, name); wc.cell(rr, 2, n); wc.cell(rr, 3, c); wc.cell(rr, 4, c / n if n else 0)
    wc.cell(rr, 4).number_format = "0.00%"
    for j in range(1, 5):
        wc.cell(rr, j).font = BODY; wc.cell(rr, j).border = BORDER
        wc.cell(rr, j).alignment = CENTER if j > 1 else LEFT
    rr += 1
detail = []
for s in ("chemistry", "physics"):
    items = [(m, v) for (ss, m), v in mod.items() if ss == s]
    items.sort(key=lambda x: -(x[1][1] / x[1][0] if x[1][0] else 0))
    for m, (n, c) in items:
        detail.append((f"{SUBJ_CN[s]}·{m}", c / n if n else 0))
wc.cell(13, 1, "各模块准确率（绘图数据）").font = BOLD
wc.cell(14, 1, "模块"); wc.cell(14, 2, "准确率")
for j in (1, 2):
    wc.cell(14, j).fill = HEADER_FILL; wc.cell(14, j).font = HEADER_FONT_S; wc.cell(14, j).alignment = CENTER; wc.cell(14, j).border = BORDER
mr = 15
for label, acc in detail:
    wc.cell(mr, 1, label); wc.cell(mr, 2, acc); wc.cell(mr, 2).number_format = "0.00%"
    for j in (1, 2):
        wc.cell(mr, j).font = BODY; wc.cell(mr, j).border = BORDER
        wc.cell(mr, j).alignment = LEFT if j == 1 else CENTER
    mr += 1
mod_last = mr - 1
for i, w in enumerate([26, 10, 8, 10], 1):
    wc.column_dimensions[get_column_letter(i)].width = w

ch1 = BarChart(); ch1.type = "col"; ch1.title = "分科准确率（化学 / 物理）"; ch1.y_axis.title = "准确率"
ch1.add_data(Reference(wc, min_col=4, min_row=2, max_row=4), titles_from_data=True)
ch1.set_categories(Reference(wc, min_col=1, min_row=3, max_row=4))
ch1.height = 8; ch1.width = 14; ch1.legend = None
wc.add_chart(ch1, "F2")
ch2 = BarChart(); ch2.type = "col"; ch2.title = "题型准确率（单选 / 多选）"; ch2.y_axis.title = "准确率"
ch2.add_data(Reference(wc, min_col=4, min_row=9, max_row=11), titles_from_data=True)
ch2.set_categories(Reference(wc, min_col=1, min_row=10, max_row=11))
ch2.height = 8; ch2.width = 14; ch2.legend = None
wc.add_chart(ch2, "F18")
ch3 = BarChart(); ch3.type = "bar"; ch3.title = "各模块准确率"; ch3.x_axis.title = "准确率"
ch3.add_data(Reference(wc, min_col=2, min_row=14, max_row=mod_last), titles_from_data=True)
ch3.set_categories(Reference(wc, min_col=1, min_row=15, max_row=mod_last))
ch3.height = 12; ch3.width = 18; ch3.legend = None
wc.add_chart(ch3, "F34")

# ============ Sheet 5：错题复核清单 ============
ws5 = wb.create_sheet("错题复核清单")
headers = ["题号", "批次", "学科", "题型", "知识点标签", "题干", "选项", "标准答案",
           "模型答案", "模型原始返回", "耗时(s)", "规则预判形态",
           "错误类型(可多标)", "主要原因", "复核结论", "复核人", "备注"]
ws5.append(headers)
for c in range(1, len(headers) + 1):
    cell = ws5.cell(1, c); cell.fill = HEADER_FILL; cell.font = HEADER_FONT_S; cell.alignment = CENTER; cell.border = BORDER

for r in review:
    options_text = "\n".join(f"{k}. {v}" for k, v in (r.get("options") or {}).items())
    tags = r.get("knowledge_tags") or []
    tags_text = "、".join(str(t) for t in tags) if isinstance(tags, list) else str(tags)
    label, conf = classify(r)
    conclusion = "确认模型错误" if conf == "规则确定" else "AI 预归因·待人工复核"
    batch = r["_batch"]
    row = [
        r["id"], batch, SUBJ_CN.get(r["subject"], r["subject"]), TYPE_CN.get(r["question_type"], r["question_type"]),
        tags_text, r["stem"], options_text, "".join(r["gold_answer"]), "".join(r["model_answer"]),
        r.get("raw_output"), r.get("latency_sec"), rule_forecast(r), label, label, conclusion, "", CONF_NOTE[conf],
    ]
    ws5.append(row)

max_row = ws5.max_row
for row in ws5.iter_rows(min_row=2, max_row=max_row, min_col=1, max_col=len(headers)):
    for cell in row:
        cell.font = BODY; cell.border = BORDER
        cell.alignment = LEFT if cell.column in (6, 7, 10, 17) else CENTER

REVIEW_CONCLUSIONS = ["确认模型错误", "题目/答案存疑", "数据问题待清洗", "其他"]
dv_type = DataValidation(type="list", formula1='"' + ",".join(ALL_TYPES) + '"', allow_blank=True)
dv_main = DataValidation(type="list", formula1='"' + ",".join(ALL_TYPES) + '"', allow_blank=True)
dv_concl = DataValidation(type="list", formula1='"' + ",".join(REVIEW_CONCLUSIONS) + '"', allow_blank=True)
ws5.add_data_validation(dv_type); ws5.add_data_validation(dv_main); ws5.add_data_validation(dv_concl)
dv_type.add(f"M2:M{max_row}"); dv_main.add(f"N2:N{max_row}"); dv_concl.add(f"O2:O{max_row}")
widths = [14, 8, 7, 7, 16, 40, 30, 9, 9, 24, 8, 18, 16, 14, 14, 9, 18]
for i, w in enumerate(widths, 1):
    ws5.column_dimensions[get_column_letter(i)].width = w
ws5.freeze_panes = "C2"
ws5.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max_row}"

# ============ Sheet 6：填写说明 ============
ws6 = wb.create_sheet("填写说明")
notes6 = [
    "错题复核清单 · 填写说明",
    "",
    f"1. 本表共 {len(review)} 道待复核记录（错题 {ov['wrong']} + 格式无效 {ov['format_invalid']}），来自三份图文基线评测日志（run_visual_50_20261119_000818.jsonl、run_visual_50_b_20261119_083706.jsonl、run_visual_rest_20261122_191016.jsonl），判分口径为选项集合完全一致。",
    "2. 「批次」列标注该题来自第一批 / 第二批 / 第三批；「规则预判形态」由机器按答案集合关系自动标注，仅供参考，不替代人工归因。",
    "3. 「错误类型」可多标（多个用顿号分隔）；「主要原因」只填一个最主要的类型。",
    "4. 错误类型枚举：" + "、".join(ALL_TYPES),
    "5. 「复核结论」枚举：" + "、".join(REVIEW_CONCLUSIONS),
    "6. 本轮为图文题，「读图或OCR」用于题干图 / 选项位图识别偏差；题干符号 / 上下标异常归入「数据问题」；模型返回非选项字母的归入「格式」。",
    "7. 无法判断原因时，主要原因填「原因未明」，不要凭猜测硬归类。",
]
for ntext in notes6:
    ws6.append([ntext])
ws6.cell(1, 1).font = TITLE_FONT
for rr in range(3, len(notes6) + 1):
    ws6.cell(rr, 1).font = BODY; ws6.cell(rr, 1).alignment = LEFT
ws6.column_dimensions["A"].width = 100

# ============ Sheet 7：错误类型分布 ============
ws7 = wb.create_sheet("错误类型分布")
ws7.merge_cells("A1:E1")
ws7["A1"] = "错误类型分布（AI 预归因，待人工复核）"; ws7["A1"].font = TITLE_FONT
for j, h in enumerate(["错误类型", "化学待复核", "物理待复核", "合计", "占待复核比例"], 1):
    cell = ws7.cell(2, j, h); cell.fill = HEADER_FILL; cell.font = HEADER_FONT_S; cell.alignment = CENTER; cell.border = BORDER
total_review = len(review)
chem_review = by_subj["chemistry"]["wrong"] + by_subj["chemistry"]["format_invalid"]
phy_review = by_subj["physics"]["wrong"] + by_subj["physics"]["format_invalid"]
ordered = sorted(ALL_TYPES, key=lambda t: -(dist[t]["chemistry"] + dist[t]["physics"]))
r = 3
for t in ordered:
    cv = dist[t]["chemistry"]; pv = dist[t]["physics"]; cnt = cv + pv
    ws7.append([t, cv, pv, cnt, cnt / total_review if total_review else 0])
    for c in range(1, 6):
        cell = ws7.cell(r, c); cell.font = BODY; cell.border = BORDER
        cell.alignment = CENTER if c > 1 else LEFT
    ws7.cell(r, 5).number_format = "0.0%"
    r += 1
ws7.append(["合计", chem_review, phy_review, total_review, 1.0])
for c in range(1, 6):
    cell = ws7.cell(r, c); cell.font = BOLD; cell.border = BORDER
    cell.alignment = CENTER if c > 1 else LEFT
ws7.cell(r, 5).number_format = "0.0%"
note_row = r + 2
notes7 = [
    "口径说明：",
    "1. 本表为 AI 预归因，非人工终审；仅“多选漏选或多选”“格式”为规则确定，其余为关键词 / 信号预判，需人工复核。",
    "2. 本轮为图文题，「读图或OCR」计数以实际预判为准；格式无效 2 道已计入待复核清单，调用失败 0 道。",
    f"3. 占比分母为待复核记录总数 {total_review}；化学待复核 {chem_review}、物理待复核 {phy_review}（含 2 道格式无效）。",
]
for i, ntext in enumerate(notes7):
    ws7.merge_cells(start_row=note_row + i, start_column=1, end_row=note_row + i, end_column=5)
    ws7.cell(note_row + i, 1, ntext).font = BOLD if i == 0 else BODY
    ws7.cell(note_row + i, 1).alignment = LEFT
for i, w in enumerate([18, 12, 12, 10, 12], 1):
    ws7.column_dimensions[get_column_letter(i)].width = w

# ============ Sheet 8：错误分布图 ============
ws8 = wb.create_sheet("错误分布图")
chart = BarChart(); chart.type = "bar"; chart.title = "待复核记录错误类型分布（AI 预归因）"
chart.y_axis.title = "错误类型"; chart.x_axis.title = "记录数"
data = Reference(ws7, min_col=4, min_row=2, max_row=2 + len(ordered))
cats = Reference(ws7, min_col=1, min_row=3, max_row=2 + len(ordered))
chart.add_data(data, titles_from_data=True); chart.set_categories(cats)
chart.height = 10; chart.width = 20; chart.legend = None
ws8.add_chart(chart, "B2")

# ============ Sheet 9：数据处理总表 ============
ws9 = wb.create_sheet("数据处理总表")
ws9.merge_cells("A1:E1")
ws9["A1"] = "数据处理总表（gemma3:4b 基线 · 图文选择题题池全量，三批合并）"
ws9["A1"].font = TITLE_FONT; ws9["A1"].alignment = LEFT
for j, h in enumerate(["口径", "化学", "物理", "合计", "备注"], 1):
    cell = ws9.cell(2, j, h); cell.fill = HEADER_FILL; cell.font = HEADER_FONT_S; cell.alignment = CENTER; cell.border = BORDER

pool_chem = len(pool["chemistry"]); pool_phy = len(pool["physics"])
raw_chem = 1567; raw_phy = 1307
rows9 = [
    ("原始收集记录", raw_chem, raw_phy, raw_chem + raw_phy, "化学 / 物理解压包 questions.json 原始条数"),
    ("重复记录", 0, 0, 0, "本轮未检出题干 + 选项 + 答案完全一致的严格重复"),
    ("答案缺失或异常", 0, 0, 0, "答案缺失 0、答案越界 0"),
    ("图片缺失或引用错误", "—", "—", "—", "无有效位图的题在规整阶段剔除；伪 HTML 占位图 2 张（CHEM_000451、CHEM_000232 img_01.png）"),
    ("其他剔除记录（非选择 / 选项残缺 / 无有效位图）", raw_chem - pool_chem, raw_phy - pool_phy,
     (raw_chem - pool_chem) + (raw_phy - pool_phy), "按规整脚本过滤：非选择题、选项残缺、答案缺失、无有效位图"),
    ("最终复核通过（可纳入图文题池）", pool_chem, pool_phy, pool_chem + pool_phy, "与 visual_pool.json 一致"),
    ("纯文本题", 0, 0, 0, "本轮基线全部为图文选择题"),
    ("图文题", pool_chem, pool_phy, pool_chem + pool_phy, "题池内每题至少 1 张真实可打开的位图"),
    ("正式参与评测", pool_chem, pool_phy, pool_chem + pool_phy, "三批累计：前两批抽样 200 + 第三批剩余全量 1286；1486 题全部完成评测，失败 0、格式无效 2"),
]
r = 3
for name, cv, pv, tv, note in rows9:
    ws9.cell(r, 1, name); ws9.cell(r, 2, cv); ws9.cell(r, 3, pv); ws9.cell(r, 4, tv); ws9.cell(r, 5, note)
    for j in range(1, 6):
        cell = ws9.cell(r, j); cell.border = BORDER; cell.font = BODY
        cell.alignment = LEFT if j in (1, 5) else CENTER
    r += 1
ws9.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5)
ws9.cell(r, 1, f"勾稽：原始收集 {raw_chem + raw_phy} − 其他剔除 {(raw_chem - pool_chem) + (raw_phy - pool_phy)} = 可纳入题池 {pool_chem + pool_phy}；题池 {pool_chem + pool_phy} 题全部进入评测。")
ws9.cell(r, 1).font = BOLD; ws9.cell(r, 1).alignment = LEFT
r += 1
ws9.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5)
ws9.cell(r, 1, "口径：本轮为图文选择题题池全量基线；题干图与选项位图同喂模型。前两批 200 为抽样，第三批 1286 为剩余全量，三批零重叠。")
ws9.cell(r, 1).font = BODY; ws9.cell(r, 1).alignment = LEFT
for i, w in enumerate([24, 8, 8, 8, 52], 1):
    ws9.column_dimensions[get_column_letter(i)].width = w

# ---------- 保存 ----------
wb.save(OUT)
print("已保存:", OUT)
print("工作表:", wb.sheetnames)
print("总题数:", ov["planned"], "答对:", ov["correct"], "待复核:", len(review), "化学待复核:", chem_review, "物理待复核:", phy_review)
for t in ordered:
    print(t, dist[t]["chemistry"] + dist[t]["physics"])
