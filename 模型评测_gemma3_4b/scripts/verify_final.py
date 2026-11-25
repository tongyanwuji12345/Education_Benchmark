# -*- coding: utf-8 -*-
import openpyxl, os, json
BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测"
f = os.path.join(BASE, "gemma3_4b_图文基线结果_合并_v2.xlsx")
wb = openpyxl.load_workbook(f)
print("工作表:", wb.sheetnames)
for ws in wb.worksheets:
    print(f"  {ws.title}: 行{ws.max_row} 列{ws.max_column} 图表{len(ws._charts)}")

ws2 = wb["主结果"]
print("\n主结果明细:")
for r in range(6, 12):
    print(" ", [ws2.cell(r, c).value for c in range(1, 11)])

ws5 = wb["错题复核清单"]
print("\n错题清单行数(不含表头):", ws5.max_row - 1)
print("表头:", [ws5.cell(1, c).value for c in range(1, 17)])
print("首行:", [ws5.cell(2, c).value for c in range(1, 17)])

ws7 = wb["错误类型分布"]
print("\n错误分布:")
for r in range(2, 13):
    print(" ", [ws7.cell(r, c).value for c in range(1, 6)])

ws9 = wb["数据处理总表"]
print("\n数据处理:")
for r in range(2, 14):
    print(" ", [ws9.cell(r, c).value for c in range(1, 6)])

# 对账 summary
summ = json.load(open(os.path.join(BASE, "results", "run_visual_50_20261119_000818.summary.json"), encoding="utf-8"))
ov = summ["overall"]
print("\n对账 overall:", ov["correct"], "/", ov["planned"], "wrong", ov["wrong"])
assert ws5.max_row - 1 == ov["wrong"] == 86
print("校验通过：错题数与 summary 一致")
