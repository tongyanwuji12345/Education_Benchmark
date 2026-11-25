# -*- coding: utf-8 -*-
"""回读校验合并表：工作表、行数、关键指标。"""
import openpyxl, os
BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测"
p = os.path.join(BASE, "gemma3_4b_图文基线结果_合并.xlsx")
wb = openpyxl.load_workbook(p, data_only=True)
print("文件大小 KB:", round(os.path.getsize(p) / 1024, 1))
for ws in wb.worksheets:
    print(f"[{ws.title}] 行 {ws.max_row} 列 {ws.max_column}")
ws1 = wb["结果总览"]
for row in ws1.iter_rows(min_row=12, max_row=17, values_only=True):
    if row[0]:
        print(row[:9])
ws2 = wb["错题复核清单"]
print("错题数据行:", ws2.max_row - 1)
wb.close()
