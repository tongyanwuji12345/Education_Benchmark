# -*- coding: utf-8 -*-
"""严格检测真 HTML 标签 / 实体残留（排除不等式小于号）。只读。"""
import json
import os
import re

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库"
kept = json.load(open(os.path.join(BASE, "评测", "dataset_eval.json"), encoding="utf-8"))

# 真标签：sub/sup/img/br/span/div/p/b/i/u/font/table/tr/td/a 等；真实体：&lt; &amp; &#123;
TAG = re.compile(r"<(sub|sup|img|br|span|div|p|b|i|u|font|table|tr|td|a|ul|ol|li|h\d)\b[^>]*>", re.I)
ENT = re.compile(r"&(lt|gt|amp|nbsp|quot|#\d+|#x[0-9a-f]+);", re.I)

tag_hit, ent_hit = [], []
for x in kept:
    blob = str(x["stem"]) + " " + json.dumps(x["options"], ensure_ascii=False)
    if TAG.search(blob):
        tag_hit.append(x["id"])
    if ENT.search(blob):
        ent_hit.append(x["id"])

print("真 HTML 标签残留:", len(tag_hit), tag_hit)
print("HTML 实体残留:", len(ent_hit), ent_hit)
