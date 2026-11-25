# -*- coding: utf-8 -*-
"""核对数据处理总表口径：从原始两个题库重算重复/答案异常/图片残留，与最终题集对账。只读不改。"""
import json
import os
import re
from collections import Counter

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库"
chem_path = os.path.join(BASE, "化学纯文本", "纯文本题目", "questions.json")
phy_dir = os.path.join(BASE, "物理纯文本")
phy_path = [os.path.join(phy_dir, f) for f in os.listdir(phy_dir)
            if f.endswith(".json") and os.path.getsize(os.path.join(phy_dir, f)) > 80 * 1024][0]
eval_path = os.path.join(BASE, "评测", "dataset_eval.json")
excl_path = os.path.join(BASE, "评测", "excluded.json")

IMG_PAT = re.compile(r"<img|\.jpg|\.jpeg|\.png|\[图\]|image|图片|http", re.I)


def norm_stem(s):
    return re.sub(r"\s+", "", str(s or ""))


def audit(name, raw, id_key, ans_key, opt_key, stem_key):
    print(f"\n===== {name} =====")
    print("原始收集记录:", len(raw))
    ids = [str(q.get(id_key) or "") for q in raw]
    stems = [norm_stem(q.get(stem_key)) for q in raw]
    # 重复：按 id
    id_dup = [k for k, v in Counter(ids).items() if v > 1 and k]
    stem_dup = [k for k, v in Counter(stems).items() if v > 1 and k]
    print(f"按题号重复: {len(id_dup)} 组; 按题干重复: {len(stem_dup)} 组")
    # 答案缺失/异常
    ans_missing, ans_outside = 0, 0
    img_ref = 0
    for q in raw:
        ans = q.get(ans_key)
        letters = []
        if isinstance(ans, list):
            letters = [str(x).strip().upper() for x in ans if str(x).strip()]
        elif ans is not None:
            letters = re.findall(r"[A-Za-z]", str(ans).upper())
        if not letters:
            ans_missing += 1
        opts = q.get(opt_key) or {}
        opt_keys = set(opts.keys()) if isinstance(opts, dict) else set()
        for a in letters:
            if opt_keys and a not in opt_keys:
                ans_outside += 1
                break
        blob = str(q.get(stem_key) or "") + " " + json.dumps(opts, ensure_ascii=False)
        if IMG_PAT.search(blob):
            img_ref += 1
    print(f"答案缺失: {ans_missing}; 答案越界: {ans_outside}; 含图片/链接引用: {img_ref}")
    return {"raw": len(raw), "id_dup_groups": len(id_dup), "stem_dup_groups": len(stem_dup),
            "ans_missing": ans_missing, "ans_outside": ans_outside, "img_ref": img_ref}


chem = json.load(open(chem_path, encoding="utf-8"))
phy = json.load(open(phy_path, encoding="utf-8"))
print("化学原始字段:", list(chem[0].keys()))
print("物理原始字段:", list(phy[0].keys()))

c = audit("化学", chem, "id", "answer", "options", "stem")
p = audit("物理", phy, "benchmark_id", "answer", "options", "stem")

kept = json.load(open(eval_path, encoding="utf-8"))
excl = json.load(open(excl_path, encoding="utf-8"))
kept_chem = sum(1 for x in kept if x["subject"] == "chemistry")
kept_phy = sum(1 for x in kept if x["subject"] == "physics")
print("\n===== 对账 =====")
print(f"最终复核通过: 化学 {kept_chem}, 物理 {kept_phy}, 合计 {len(kept)}")
print(f"剔除清单: {len(excl)}")
for e in excl:
    print("  剔除:", e["id"], e["subject"], "|", e.get("drop_reason"))
print(f"原始合计: {c['raw'] + p['raw']}; 纳入: {len(kept)}; 剔除: {len(excl)}; 差(原始-纳入-剔除): {c['raw']+p['raw']-len(kept)-len(excl)}")
