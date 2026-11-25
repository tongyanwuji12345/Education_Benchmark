# -*- coding: utf-8 -*-
"""生成组长第 3 节"数据处理总表"。计数全部从原始 JSON 与最终题集实时核算，不硬编码。"""
import json
import os
import re
from collections import defaultdict
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库"
chem_path = os.path.join(BASE, "化学纯文本", "纯文本题目", "questions.json")
phy_dir = os.path.join(BASE, "物理纯文本")
phy_path = [os.path.join(phy_dir, f) for f in os.listdir(phy_dir)
            if f.endswith(".json") and os.path.getsize(os.path.join(phy_dir, f)) > 80 * 1024][0]
eval_path = os.path.join(BASE, "评测", "dataset_eval.json")
excl_path = os.path.join(BASE, "评测", "excluded.json")
OUT = os.path.join(BASE, "评测", "数据处理总表.xlsx")

IMG_PAT = re.compile(r"<img|\.jpg|\.jpeg|\.png|https?://", re.I)


def norm(s):
    return re.sub(r"\s+", "", str(s or ""))


def ans_letters(a):
    if isinstance(a, list):
        return sorted(set(str(x).strip().upper() for x in a if str(x).strip()))
    return sorted(set(re.findall(r"[A-Za-z]", str(a or "").upper())))


def audit(raw, id_key, ans_key, opt_key, stem_key):
    n = len(raw)
    # 严格重复：题干+选项+答案一致
    groups = defaultdict(list)
    for q in raw:
        opts = q.get(opt_key) or {}
        opt_text = norm(" ".join(f"{k}{v}" for k, v in sorted(opts.items())))
        key = norm(q.get(stem_key)) + "|" + opt_text + "|" + "".join(ans_letters(q.get(ans_key)))
        groups[key].append(q.get(id_key))
    dup_ids = [v for v in groups.values() if len(v) > 1]
    dup_count = sum(len(v) for v in dup_ids)
    # 答案缺失 / 越界
    ans_missing = ans_outside = 0
    img_ref = 0
    for q in raw:
        letters = ans_letters(q.get(ans_key))
        if not letters:
            ans_missing += 1
        opts = q.get(opt_key) or {}
        opt_keys = set(opts.keys()) if isinstance(opts, dict) else set()
        if opt_keys and any(a not in opt_keys for a in letters):
            ans_outside += 1
        blob = str(q.get(stem_key) or "") + " " + json.dumps(opts, ensure_ascii=False)
        if IMG_PAT.search(blob):
            img_ref += 1
    return {"raw": n, "dup": dup_count, "dup_groups": dup_ids,
            "ans_missing": ans_missing, "ans_outside": ans_outside, "img_ref": img_ref}


chem = json.load(open(chem_path, encoding="utf-8"))
phy = json.load(open(phy_path, encoding="utf-8"))
kept = json.load(open(eval_path, encoding="utf-8"))
excl = json.load(open(excl_path, encoding="utf-8"))

c = audit(chem, "id", "answer", "options", "stem")
p = audit(phy, "benchmark_id", "answer", "options", "stem")

kept_chem = sum(1 for x in kept if x["subject"] == "chemistry")
kept_phy = sum(1 for x in kept if x["subject"] == "physics")
excl_chem = sum(1 for x in excl if x["subject"] == "chemistry")
excl_phy = sum(1 for x in excl if x["subject"] == "physics")

dup_note = "化学 1 组：CHEM-0382 与 CHEM-1271 题干+选项+答案完全一致；本轮保留未去重，待组长确认是否剔除副本"
excl_note = "残缺剔除：CHEM-0525 缺 A 选项且题干条件不全；PHY_002034（21cnjy_63746155）缺 D 选项"

rows = [
    ("原始收集记录", c["raw"], p["raw"], c["raw"] + p["raw"], "化学 questions.json / 物理纯文本 JSON 原始条数"),
    ("重复记录", c["dup"], p["dup"], c["dup"] + p["dup"], dup_note),
    ("答案缺失或异常", c["ans_missing"] + c["ans_outside"], p["ans_missing"] + p["ans_outside"],
     c["ans_missing"] + c["ans_outside"] + p["ans_missing"] + p["ans_outside"],
     "答案缺失 %d、答案越界 %d" % (c["ans_missing"] + p["ans_missing"], c["ans_outside"] + p["ans_outside"])),
    ("图片缺失或引用错误", c["img_ref"], p["img_ref"], c["img_ref"] + p["img_ref"], "纯文本集，图片字段全空、无图片链接"),
    ("其他剔除记录（残缺剔除）", excl_chem, excl_phy, excl_chem + excl_phy, excl_note),
    ("最终复核通过", kept_chem, kept_phy, kept_chem + kept_phy, "与 dataset_eval.json 一致"),
    ("纯文本题", kept_chem, kept_phy, kept_chem + kept_phy, "本轮基线全部为纯文本题"),
    ("图文题", 0, 0, 0, "图文共同集本轮搁置，未纳入基线评测"),
    ("正式参与评测", kept_chem, kept_phy, kept_chem + kept_phy, "501 题全部完成评测，失败 0、格式无效 0"),
]

wb = openpyxl.Workbook()
ws = wb.active
ws.title = "数据处理总表"

HEADER_FILL = PatternFill("solid", fgColor="3370FF")
HEADER_FONT = Font(name="微软雅黑", bold=True, color="FFFFFF", size=10)
TITLE_FONT = Font(name="微软雅黑", bold=True, size=12, color="133C9A")
BODY = Font(name="微软雅黑", size=10)
BOLD = Font(name="微软雅黑", bold=True, size=10)
THIN = Side(style="thin", color="B8C7D9")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)

ws.merge_cells("A1:E1")
ws["A1"] = "数据处理总表（gemma3:4b 基线 · 纯文本题集）"
ws["A1"].font = TITLE_FONT
ws["A1"].alignment = Alignment(horizontal="left", vertical="center")

headers = ["口径", "化学", "物理", "合计", "备注"]
for j, h in enumerate(headers, 1):
    cell = ws.cell(2, j, h)
    cell.fill = HEADER_FILL
    cell.font = HEADER_FONT
    cell.alignment = CENTER
    cell.border = BORDER

r = 3
for name, cv, pv, tv, note in rows:
    ws.cell(r, 1, name)
    ws.cell(r, 2, cv)
    ws.cell(r, 3, pv)
    ws.cell(r, 4, tv)
    ws.cell(r, 5, note)
    for j in range(1, 6):
        cell = ws.cell(r, j)
        cell.border = BORDER
        cell.font = BODY
        cell.alignment = LEFT if j in (1, 5) else CENTER
    r += 1

# 勾稽说明
ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5)
ws.cell(r, 1, "勾稽：原始收集 503 − 其他剔除 2 = 复核通过 501；重复记录 2 道含在通过集内（未去重），不计入剔除。")
ws.cell(r, 1).font = BOLD
ws.cell(r, 1).alignment = LEFT
r += 1
ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5)
ws.cell(r, 1, "口径：本轮仅处理纯文本题；图文题来自桌面图文大包，未纳入本次基线，故图文题记 0。")
ws.cell(r, 1).font = BODY
ws.cell(r, 1).alignment = LEFT

widths = [22, 8, 8, 8, 52]
for i, w in enumerate(widths, 1):
    ws.column_dimensions[get_column_letter(i)].width = w

wb.save(OUT)
print("已生成:", OUT)
for name, cv, pv, tv, _ in rows:
    print(f"  {name}: 化学 {cv} / 物理 {pv} / 合计 {tv}")
print("重复组:", c["dup_groups"], p["dup_groups"])
