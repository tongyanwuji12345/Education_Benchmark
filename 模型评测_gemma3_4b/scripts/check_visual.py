# -*- coding: utf-8 -*-
"""校验抽中图文题集：图片存在、答案合法、选项完整、题号不重复。"""
import json
import os

DS = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测\dataset_visual.json"

with open(DS, encoding="utf-8") as f:
    data = json.load(f)

ids = []
errors = []
by_subj = {"physics": 0, "chemistry": 0}
by_type = {"single_choice": 0, "multiple_choice": 0}
total_imgs = 0

for i, q in enumerate(data):
    ids.append(q["id"])
    by_subj[q["subject"]] = by_subj.get(q["subject"], 0) + 1
    by_type[q["question_type"]] = by_type.get(q["question_type"], 0) + 1

    # 选项完整
    if len(q["options"]) < 2:
        errors.append(f"#{i} {q['id']} 选项不足")
    # 答案落在选项内
    opt_keys = set(q["options"].keys())
    if not q["answer"] or any(a not in opt_keys for a in q["answer"]):
        errors.append(f"#{i} {q['id']} 答案 {q['answer']} 不在选项 {sorted(opt_keys)}")
    # 图片全部存在
    for p in q["image_paths"]:
        total_imgs += 1
        if not os.path.exists(p):
            errors.append(f"#{i} {q['id']} 图片缺失: {p}")

dup = {x for x in ids if ids.count(x) > 1}

print(f"总题数: {len(data)}")
print(f"分科: {by_subj}")
print(f"题型: {by_type}")
print(f"位图总数: {total_imgs}")
print(f"重复题号: {sorted(dup) if dup else '无'}")
print(f"问题数: {len(errors)}")
for e in errors[:20]:
    print("  " + e)
