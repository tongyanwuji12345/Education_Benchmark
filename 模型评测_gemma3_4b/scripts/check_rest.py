import json, os, collections
base = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测"
ds = json.load(open(os.path.join(base, "dataset_visual_rest.json"), encoding="utf-8"))
print("题集总数=", len(ds))
print("学科=", dict(collections.Counter(x["subject"] for x in ds)))
print("题型=", dict(collections.Counter(x["question_type"] for x in ds)))
res = os.path.join(base, "results")
import glob
f = sorted(glob.glob(os.path.join(res, "run_visual_rest_2026*.jsonl")), key=os.path.getmtime)[-1]
rows=[json.loads(l) for l in open(f, encoding="utf-8") if l.strip()]
print("当前日志=", os.path.basename(f), "行数=", len(rows))
print("日志状态=", dict(collections.Counter(r["score_status"] for r in rows)))
last=rows[-1]
print("最后一条=", last["id"], last["score_status"], "lat=", last["latency_sec"], "ts=", last["timestamp"])
