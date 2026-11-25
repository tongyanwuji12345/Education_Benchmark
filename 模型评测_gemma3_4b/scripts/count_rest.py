import json, os, glob, collections
base = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测\results"
f = sorted(glob.glob(os.path.join(base, "run_visual_rest_*.jsonl")), key=os.path.getmtime)[-1]
rows=[json.loads(l) for l in open(f, encoding="utf-8") if l.strip()]
first_fail = next((r for r in rows if r.get("score_status")=="failed"), None)
print("首个failed: ts=", first_fail.get("timestamp"), "id=", first_fail.get("id"))
print("首个failed error=", str(first_fail.get("error"))[:160])
# 非failed 时间范围
ok=[r for r in rows if r.get("score_status")!="failed"]
print("非failed 数=", len(ok), "最早=", ok[0].get("timestamp"), "最晚=", ok[-1].get("timestamp"))
print("非failed 状态=", dict(collections.Counter(r.get("score_status") for r in ok)))
# 抽样一条 failed 的 error
print("failed error 样例=", str(rows[-1].get("error"))[:160])
