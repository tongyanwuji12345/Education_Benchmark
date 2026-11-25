# -*- coding: utf-8 -*-
"""
把第三批剩余题集日志里的 failed 连接失败记录隔离出来。
- 原始 jsonl 原样复制到 archive 子目录备份，不改动原文件内容。
- 有效记录（correct/wrong/format_invalid）写入 clean 基线文件，供 --init-from 续跑。
- failed 记录写入 quarantine 隔离文件，留档备查，不参与续跑跳过。
"""
import json, os, glob, shutil, datetime

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测\results"
ARCHIVE = os.path.join(BASE, "archive")
os.makedirs(ARCHIVE, exist_ok=True)

# 取最新的 run_visual_rest_*.jsonl
src = sorted(glob.glob(os.path.join(BASE, "run_visual_rest_*.jsonl")), key=os.path.getmtime)[-1]

# 1) 原始文件原样备份到 archive
arch = os.path.join(ARCHIVE, os.path.basename(src) + ".with_failed.bak")
shutil.copy2(src, arch)

clean_rows, fail_rows = [], []
with open(src, encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        if rec.get("score_status") == "failed":
            fail_rows.append(rec)
        else:
            clean_rows.append(rec)

clean_path = os.path.join(BASE, "run_visual_rest_clean.jsonl")
fail_path = os.path.join(BASE, "run_visual_rest_failed_quarantine.jsonl")

def dump(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

dump(clean_path, clean_rows)
dump(fail_path, fail_rows)

print("原始文件:", os.path.basename(src))
print("备份:", os.path.basename(arch))
print("有效基线:", os.path.basename(clean_path), "行数=", len(clean_rows))
print("失败隔离:", os.path.basename(fail_path), "行数=", len(fail_rows))

# 校验有效记录状态分布
import collections
print("有效状态分布:", dict(collections.Counter(r.get("score_status") for r in clean_rows)))
# 校验无重复 id
ids = [r["id"] for r in clean_rows]
print("基线 id 去重后=", len(set(ids)))
