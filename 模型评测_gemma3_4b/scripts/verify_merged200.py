# -*- coding: utf-8 -*-
"""回读合并 200 道总表，核验行数、主结果与错题分布勾稽。"""
import os
import openpyxl

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测"
OUT = os.path.join(BASE, "gemma3_4b_图文基线结果_合并_200.xlsx")

wb = openpyxl.load_workbook(OUT, data_only=False)
print("sheets:", wb.sheetnames)

ws2 = wb["主结果"]
print("\n主结果第3行:", [ws2.cell(3, c).value for c in range(1, 8)])
print("明细:")
for rr in range(7, 12):
    print("  ", [ws2.cell(rr, c).value for c in range(1, 11)])

ws5 = wb["错题复核清单"]
print("\n复核清单数据行数:", ws5.max_row - 1)
batch_count = {}
for rr in range(2, ws5.max_row + 1):
    b = ws5.cell(rr, 2).value
    batch_count[b] = batch_count.get(b, 0) + 1
print("批次分布:", batch_count)

ws7 = wb["错误类型分布"]
tot = 0
print("\n错误类型分布:")
for rr in range(3, ws7.max_row + 1):
    name = ws7.cell(rr, 1).value
    if name is None:
        continue
    cv = ws7.cell(rr, 2).value
    pv = ws7.cell(rr, 3).value
    cnt = ws7.cell(rr, 4).value
    print("  ", name, cv, pv, cnt)
    if name != "合计" and isinstance(cnt, int):
        tot += cnt
print("分类合计(不含合计行):", tot)

ws9 = wb["数据处理总表"]
print("\n数据处理总表:")
for rr in range(3, ws9.max_row + 1):
    print("  ", [ws9.cell(rr, c).value for c in range(1, 5)])

ws3 = wb["知识模块分布"]
mod_n = mod_c = 0
for rr in range(3, ws3.max_row + 1):
    n = ws3.cell(rr, 3).value
    c = ws3.cell(rr, 4).value
    if isinstance(n, int) and ws3.cell(rr, 2).value != "小计":
        mod_n += n
        mod_c += c
print("\n模块题数合计:", mod_n, "答对合计:", mod_c)
