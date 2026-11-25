import json, os, glob
base = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测"
ds = {x["id"] for x in json.load(open(os.path.join(base, "dataset_visual_rest.json"), encoding="utf-8"))}
clean = [json.loads(l) for l in open(os.path.join(base, "results", "run_visual_rest_clean.jsonl"), encoding="utf-8") if l.strip()]
quar = [json.loads(l) for l in open(os.path.join(base, "results", "run_visual_rest_failed_quarantine.jsonl"), encoding="utf-8") if l.strip()]
print("题集总数=", len(ds))
print("基线在题集内=", sum(1 for r in clean if r["id"] in ds), "/", len(clean))
print("隔离状态集合=", set(r.get("score_status") for r in quar))
print("隔离 error 前缀=", set(str(r.get("error"))[:30] for r in quar))
print("基线+隔离 去重id=", len({r["id"] for r in clean+quar}))
