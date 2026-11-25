# -*- coding: utf-8 -*-
# 抽看 8 道通用选择题(答案双字母)的题干/答案/选项/是否入池，人工判定是否真多选
import json, os, re

BASE = os.path.dirname(os.path.abspath(__file__))
CHEM = r"D:\题库_图文\化学\化学题库1567题\questions.json"
with open(CHEM, encoding="utf-8") as f:
    chem = json.load(f)

pool = json.load(open(os.path.join(BASE, "visual_pool.json"), encoding="utf-8"))
pool_ids = {r.get("id") for r in pool.get("chemistry", [])}

def letters(raw):
    return sorted(set(re.findall(r"[A-F]", str(raw).upper())))

for q in chem:
    if str(q.get("type", "")).strip() != "选择题": continue
    ans = letters(q.get("answer"))
    if len(ans) < 2: continue
    opts = q.get("options", {})
    stem = str(q.get("stem", "")).replace("\n", " ")[:70]
    print("-" * 70)
    print(f"id={q.get('id')} 答案={q.get('answer')} 入池={'是' if q.get('id') in pool_ids else '否'}")
    print("题干:", stem)
    if isinstance(opts, dict):
        for k in sorted(opts):
            print(f"   {k}. {str(opts[k])[:38]}")
