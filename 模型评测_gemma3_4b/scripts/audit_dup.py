# -*- coding: utf-8 -*-
"""严格判重：题干+选项+答案一致才算重复；抽检物理题面 HTML 残留。只读。"""
import json
import os
import re
from collections import defaultdict

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库"
chem_path = os.path.join(BASE, "化学纯文本", "纯文本题目", "questions.json")
phy_dir = os.path.join(BASE, "物理纯文本")
phy_path = [os.path.join(phy_dir, f) for f in os.listdir(phy_dir)
            if f.endswith(".json") and os.path.getsize(os.path.join(phy_dir, f)) > 80 * 1024][0]


def norm(s):
    return re.sub(r"\s+", "", str(s or ""))


def strict_dup(name, raw, id_key, ans_key):
    groups = defaultdict(list)
    for q in raw:
        opts = q.get("options") or {}
        opt_text = norm(" ".join(f"{k}{v}" for k, v in sorted(opts.items())))
        ans = q.get(ans_key)
        ans_t = "".join(sorted(re.findall(r"[A-Za-z]", str(ans).upper())))
        key = norm(q.get("stem")) + "|" + opt_text + "|" + ans_t
        groups[key].append(q)
    print(f"\n{name} 严格重复组:")
    any_dup = False
    for key, items in groups.items():
        if len(items) > 1:
            any_dup = True
            print("  重复:", [q.get(id_key) for q in items], "答案:", [q.get(ans_key) for q in items])
    if not any_dup:
        print("  无完全重复题")


strict_dup("化学", json.load(open(chem_path, encoding="utf-8")), "id", "answer")
strict_dup("物理", json.load(open(phy_path, encoding="utf-8")), "benchmark_id", "answer")

# 抽检最终题集里 HTML 标签 / 图片链接残留
eval_path = os.path.join(BASE, "评测", "dataset_eval.json")
kept = json.load(open(eval_path, encoding="utf-8"))
html_tag = re.compile(r"<[^>]+>|&[a-z]+;|&#\d+;", re.I)
link = re.compile(r"https?://|\.jpg|\.png|\.jpeg", re.I)
tag_hit = [x["id"] for x in kept if html_tag.search(str(x["stem"]) + json.dumps(x["options"], ensure_ascii=False))]
link_hit = [x["id"] for x in kept if link.search(str(x["stem"]) + json.dumps(x["options"], ensure_ascii=False))]
print("\n最终题集 HTML 标签残留:", len(tag_hit), tag_hit[:5])
print("最终题集 链接/图片残留:", len(link_hit), link_hit[:5])
