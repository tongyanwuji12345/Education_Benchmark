# -*- coding: utf-8 -*-
# 核验多选判定：交叉表(标注题型 x 答案字母个数) + 原始 answer 字段抽样 + 不一致清单
import json, os, re, collections

BASE = os.path.dirname(os.path.abspath(__file__))
CHEM = r"D:\题库_图文\化学\化学题库1567题\questions.json"
PHY = r"D:\题库_图文\物理\questions.json"

def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)

def parse_letters(raw):
    # 原样抓取 A-F，不区分列表/字符串
    if isinstance(raw, list):
        flat = []
        for x in raw:
            flat += re.findall(r"[A-F]", str(x).upper())
        return sorted(set(flat))
    return sorted(set(re.findall(r"[A-F]", str(raw).upper())))

def opt_keys(o):
    if isinstance(o, dict):
        return {str(k).strip().upper() for k in o.keys() if str(o[k]).strip()}
    return set()

def report(name, qs, type_field):
    print("=" * 60)
    print(name, "总数:", len(qs))
    cross = collections.defaultdict(collections.Counter)
    mismatches = []
    ans_form = collections.Counter()
    for q in qs:
        t = str(q.get(type_field, "?")).strip()
        raw = q.get("answer")
        ans_form[type(raw).__name__] += 1
        letters = parse_letters(raw)
        n = len(letters)
        cross[t][n] += 1
        declared_multi = ("多" in t)
        if declared_multi and n == 1:
            mismatches.append(("标注多选但答案仅1字母", q.get("id"), t, repr(raw)[:50], letters))
        if (not declared_multi) and n >= 2 and t in ("单选题", "多选题", "多项选择", "选择题", "single_choice", "multiple_choice"):
            mismatches.append(("标注单选/未标但答案>=2字母", q.get("id"), t, repr(raw)[:50], letters))
    print("answer 字段类型:", dict(ans_form))
    print("交叉表(标注题型 -> 答案字母个数: 条数):")
    for t, c in cross.items():
        print(f"  {t}: {dict(sorted(c.items()))}")
    print("不一致条目数:", len(mismatches))
    for m in mismatches[:25]:
        print("  ", m)
    return mismatches

chem = load(CHEM)
if isinstance(chem, dict):
    for k in ("items", "data", "questions", "list"):
        if k in chem and isinstance(chem[k], list):
            chem = chem[k]; break
phy = load(PHY)

report("化学", chem, "type")
report("物理", phy, "question_type")

# 化学未标注“选择题”里答案>=2 的原始 answer 样例（最可能是解析误判的一批）
print("=" * 60)
print("化学 type=选择题 且答案>=2 的原始 answer 抽样：")
cnt = 0
for q in chem:
    if str(q.get("type", "")).strip() != "选择题": continue
    letters = parse_letters(q.get("answer"))
    if len(letters) >= 2:
        keys = opt_keys(q.get("options"))
        print(f"  id={q.get('id')} 答案原文={repr(q.get('answer'))} 解析={letters} 选项键={sorted(keys)}")
        cnt += 1
        if cnt >= 12: break
