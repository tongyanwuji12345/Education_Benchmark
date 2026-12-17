# -*- coding: utf-8 -*-
"""
方案一 · 数据核查（A 同学负责）：训练前核对三集字段、题型条数、超长题数量。
用法：
  python check_data.py --train train.json --dev dev.json --test test.json \
      --key_test 评分键/test.json
不依赖 torch 也能统计字段和条数；若已装 transformers，会用 mT5 分词器统计超长题。
"""
import argparse, json, os, collections, re

TYPE_KEYS = ["single_choice", "multiple_choice", "fill_blank"]
TYPE_CN = {"single_choice": "单选", "multiple_choice": "多选", "fill_blank": "填空"}


def load(path):
    if not path or not os.path.exists(path):
        return []
    d = json.load(open(path, encoding="utf-8"))
    raw = d if isinstance(d, list) else d.get("questions", d.get("data", []))
    out = []
    for r in raw:
        out.append({
            "id": str(r.get("id", "")),
            "qtype": str(r.get("question_type", "")).strip(),
            "prompt": str(r.get("prompt", "")).strip(),
            "target": str(r.get("target", "")).strip(),
        })
    return out


def summarize(records, tok, max_src, max_tgt):
    cnt = collections.Counter(r["qtype"] for r in records)
    miss_p = [r["id"] for r in records if not r["prompt"]]
    miss_t = [r["id"] for r in records if not r["target"]]
    unknown = [r["id"] for r in records if r["qtype"] not in TYPE_KEYS]
    rep = {
        "总条数": len(records),
        "题型条数": {TYPE_CN.get(k, k): v for k, v in cnt.items()},
        "缺prompt条数": len(miss_p),
        "缺target条数": len(miss_t),
        "未知题型条数": len(unknown),
    }
    if tok is not None:
        src_over, tgt_over = [], []
        for r in records:
            s = len(tok(r["prompt"], truncation=False)["input_ids"])
            t = len(tok(r["target"], truncation=False)["input_ids"])
            if s > max_src: src_over.append(r["id"])
            if t > max_tgt: tgt_over.append(r["id"])
        rep[f"输入超{max_src}_token条数"] = len(src_over)
        rep[f"目标超{max_tgt}_token条数"] = len(tgt_over)
        rep["输入超长ID示例"] = src_over[:20]
        rep["目标超长ID示例"] = tgt_over[:20]
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", default="")
    ap.add_argument("--dev", default="")
    ap.add_argument("--test", default="")
    ap.add_argument("--key_test", default="")
    ap.add_argument("--max_src", type=int, default=1024)
    ap.add_argument("--max_tgt", type=int, default=128)
    ap.add_argument("--out", default="数据核查报告.json")
    args = ap.parse_args()

    tok = None
    try:
        from transformers import AutoTokenizer
        tok = AutoTokenizer.from_pretrained("google/mt5-small")
    except Exception as e:
        print(f"[提示] 分词器不可用，跳过 token 长度统计：{e}")

    report = {
        "train": summarize(load(args.train), tok, args.max_src, args.max_tgt),
        "dev": summarize(load(args.dev), tok, args.max_src, args.max_tgt),
        "test": summarize(load(args.test), tok, args.max_src, args.max_tgt),
    }
    if args.key_test and os.path.exists(args.key_test):
        keys = json.load(open(args.key_test, encoding="utf-8"))
        report["评分键"] = {"条数": len(keys),
                          "含accepted_per_blank": sum(1 for k in keys if k.get("accepted_per_blank"))}
    json.dump(report, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
