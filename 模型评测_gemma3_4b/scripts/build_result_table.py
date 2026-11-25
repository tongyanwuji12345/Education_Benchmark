# -*- coding: utf-8 -*-
"""
生成 Gemma 3-4B 纯文本基线结果表（模型配置 + 主结果）。
数据全部来自本机实读：ollama show、系统信息、评测日志与 summary.json，不手工编造。
"""
import os
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测"
OUT = os.path.join(BASE, "gemma3_4b_基线结果.xlsx")

# ---- 样式 ----
HEADER_FILL = PatternFill("solid", fgColor="3370FF")
GROUP_FILL = PatternFill("solid", fgColor="E1EAFF")
HEADER_FONT = Font(name="微软雅黑", bold=True, color="FFFFFF", size=11)
GROUP_FONT = Font(name="微软雅黑", bold=True, color="133C9A", size=10)
BODY_FONT = Font(name="微软雅黑", size=10)
THIN = Side(style="thin", color="B8C7D9")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)


def style_header(ws, row, ncols):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = CENTER
        cell.border = BORDER


def box(ws, r1, r2, c1, c2):
    for r in range(r1, r2 + 1):
        for c in range(c1, c2 + 1):
            ws.cell(row=r, column=c).border = BORDER


wb = Workbook()

# ============ Sheet 1：模型配置 ============
ws1 = wb.active
ws1.title = "模型配置"

config_rows = [
    ("模型身份", "模型名称", "gemma3:4b（Gemma 3 4B）"),
    ("模型身份", "模型 ID", "68ceab7e468a"),
    ("模型身份", "模型大小", "3.4 GB"),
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
    ("推理配置", "提示词版本", "v1-zero-shot"),
    ("推理配置", "温度", "0"),
    ("推理配置", "输出格式", 'JSON {"answers":["A"]}（format=json）'),
    ("推理配置", "输出上限", "num_predict=64 token"),
    ("推理配置", "单题超时", "120 秒"),
    ("推理配置", "重试次数", "连接失败最多 2 次"),
    ("推理配置", "流式", "关闭（stream=False）"),
    ("实验身份", "批次 / run_id", "full（20261118_145633）"),
    ("实验身份", "数据集版本", "dataset_eval.json，501 题（化学 423 / 物理 78；单选 495 / 多选 6）"),
    ("实验身份", "数据集 SHA256", "F5B97A9B2D90338359F951879BE621425739C8680E2A2829CC4232DF5DFB8D1F"),
    ("实验身份", "剔除清单", "excluded.json，2 道残缺题；SHA256 918C63DA76300756335DB461D1006F3E0843E67223DA1B9EB628610DBE1E9CDF"),
    ("实验身份", "评测日期", "2026-11-18"),
    ("实验身份", "执行人", "武悦楷卉（20241100127）"),
    ("实验身份", "判分口径", "选项集合完全一致；统一大小写、去重、字母排序"),
]

ws1.append(["字段组", "字段", "取值"])
style_header(ws1, 1, 3)

for group, field, value in config_rows:
    ws1.append([group, field, value])

# 合并相同字段组的单元格
r = 2
while r <= len(config_rows) + 1:
    g = ws1.cell(row=r, column=1).value
    end = r
    while end + 1 <= len(config_rows) + 1 and ws1.cell(row=end + 1, column=1).value == g:
        end += 1
    if end > r:
        ws1.merge_cells(start_row=r, start_column=1, end_row=end, end_column=1)
    ws1.cell(row=r, column=1).fill = GROUP_FILL
    ws1.cell(row=r, column=1).font = GROUP_FONT
    ws1.cell(row=r, column=1).alignment = CENTER
    r = end + 1

for row in ws1.iter_rows(min_row=2, max_row=len(config_rows) + 1, min_col=2, max_col=3):
    for cell in row:
        cell.font = BODY_FONT
        cell.alignment = LEFT

box(ws1, 1, len(config_rows) + 1, 1, 3)
ws1.column_dimensions["A"].width = 12
ws1.column_dimensions["B"].width = 18
ws1.column_dimensions["C"].width = 62
ws1.freeze_panes = "A2"

# ============ Sheet 2：主结果 ============
ws2 = wb.create_sheet("主结果")

# 第一区：组长第 9 节主结果表
ws2.append(["Gemma 3-4B 纯文本基线 · 主结果表"])
ws2.merge_cells("A1:G1")
ws2.cell(row=1, column=1).font = Font(name="微软雅黑", bold=True, size=12, color="133C9A")
ws2.cell(row=1, column=1).alignment = LEFT

main_header = ["模型", "纯文本 正确/题数", "图文 正确/题数", "物理准确率", "化学准确率", "格式无效率", "热运行中位耗时"]
ws2.append(main_header)
style_header(ws2, 2, 7)

main_row = ["Gemma 3-4B", "106/501", "—（本轮未做图文）", "23/78（29.49%）", "83/423（19.62%）", "0/501（0.00%）", "6.67s"]
ws2.append(main_row)
for c in range(1, 8):
    cell = ws2.cell(row=3, column=c)
    cell.font = BODY_FONT
    cell.alignment = CENTER
box(ws2, 2, 3, 1, 7)

# 第二区：分科 / 分题型明细
ws2.append([])
detail_title_row = 5
ws2.cell(row=detail_title_row, column=1, value="分科 / 分题型明细")
ws2.cell(row=detail_title_row, column=1).font = Font(name="微软雅黑", bold=True, size=11, color="133C9A")

detail_header = ["分组", "计划题数", "完成数", "答对", "答错", "失败", "格式无效", "已完成准确率", "端到端正确比例", "中位耗时(s)"]
ws2.append(detail_header)
style_header(ws2, 6, 10)

# 数值：准确率存小数，后续套百分比格式
detail_rows = [
    ("总体", 501, 501, 106, 395, 0, 0, 0.2116, 0.2116, 6.666),
    ("化学", 423, 423, 83, 340, 0, 0, 0.1962, 0.1962, 6.875),
    ("物理", 78, 78, 23, 55, 0, 0, 0.2949, 0.2949, 5.543),
    ("单选", 495, 495, 106, 389, 0, 0, 0.2141, 0.2141, 6.641),
    ("多选", 6, 6, 0, 6, 0, 0, 0.0, 0.0, 9.631),
]
for row in detail_rows:
    ws2.append(list(row))

for r in range(7, 7 + len(detail_rows)):
    for c in range(1, 11):
        cell = ws2.cell(row=r, column=c)
        cell.font = BODY_FONT
        cell.alignment = CENTER
    ws2.cell(row=r, column=8).number_format = "0.00%"
    ws2.cell(row=r, column=9).number_format = "0.00%"
    ws2.cell(row=r, column=10).number_format = "0.000"
box(ws2, 6, 6 + len(detail_rows), 1, 10)

# 第三区：补充口径
note_start = 7 + len(detail_rows) + 1
notes = [
    "补充口径",
    "完成率 = 取得返回题数 / 计划题数 = 501/501 = 100%",
    "学科宏平均 =（化学 19.62% + 物理 29.49%）/ 2 = 24.56%",
    "待人工复核错题：395 道（清单见 summary.json 的 review_list）",
    "判分口径：单选 / 多选均按选项集合完全一致；已返回但格式无效计入分母并按错误处理（本轮格式无效 0）",
    "成绩与逐题记录来源：results/run_full_20261118_145633.jsonl、run_full_20261118_145633.summary.json",
]
for i, text in enumerate(notes):
    ws2.cell(row=note_start + i, column=1, value=text)
    ws2.merge_cells(start_row=note_start + i, start_column=1, end_row=note_start + i, end_column=10)
    cell = ws2.cell(row=note_start + i, column=1)
    cell.alignment = LEFT
    if i == 0:
        cell.font = Font(name="微软雅黑", bold=True, size=11, color="133C9A")
    else:
        cell.font = BODY_FONT

widths2 = [12, 16, 16, 14, 14, 12, 14, 14, 16, 12]
for i, w in enumerate(widths2, 1):
    ws2.column_dimensions[get_column_letter(i)].width = w
ws2.freeze_panes = "A3"

wb.save(OUT)
print("已生成:", OUT)
