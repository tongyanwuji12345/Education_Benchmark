# -*- coding: utf-8 -*-
"""
方案一：题型重采样 —— mT5-small 微调与评测（对接正式三集数据）

正式数据（mT5微调数据/）：
  train.json / dev.json：记录含 id、question_type、prompt、target（填空另有 blank_count）
      target 是序列化 JSON 字符串，形如 {"prediction":["B"]}；填空为每空一个字符串的数组。
  test.json：盲测输入，只有 id、question_type、prompt，不含答案。
  评分键/test.json：canonical_prediction（标准答案数组）；填空另有 accepted_per_blank（每空备选写法）。

统一配置（对齐组长规范）：
  模型 google/mt5-small；种子 66；2 轮；Adafactor 学习率 0.001、不加调度；
  batch 1、梯度累积 8；输入最长 1024、目标最长 128；确定性生成、最大生成 128 token。

模式 mode:
  baseline     原始比例（对照；正式基线成绩以组长基线为准）
  both         多选 + 填空 同时上采样（改进主模型）
  multi_only   只上采样多选（消融）
  fill_only    只上采样填空（消融）
"""
import argparse, json, re, os, collections, random, time
import numpy as np
import torch
from torch.utils.data import Dataset
from transformers import (
    AutoTokenizer, MT5ForConditionalGeneration,
    Seq2SeqTrainingArguments, Seq2SeqTrainer, DataCollatorForSeq2Seq,
)

TYPE_KEYS = ["single_choice", "multiple_choice", "fill_blank"]
TYPE_CN = {"single_choice": "单选", "multiple_choice": "多选", "fill_blank": "填空"}


# ---------- 1. 读取与答案解析 ----------
def load_records(path):
    if not path or not os.path.exists(path):
        return []
    if path.endswith(".jsonl"):
        raw = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
    else:
        d = json.load(open(path, encoding="utf-8"))
        raw = d if isinstance(d, list) else d.get("questions", d.get("data", []))
    out = []
    for r in raw:
        out.append({
            "id": str(r.get("id", "")),
            "qtype": str(r.get("question_type", "")).strip(),
            "prompt": str(r.get("prompt", "")).strip(),
            "target": str(r.get("target", "")).strip(),
            "blank_count": r.get("blank_count"),
        })
    return out


def load_key(path):
    if not path or not os.path.exists(path):
        return {}
    d = json.load(open(path, encoding="utf-8"))
    return {str(r["id"]): r for r in d}


def get_prediction(obj):
    """从 {"prediction":[...]} 或裸数组取出字符串数组"""
    if isinstance(obj, str):
        try:
            obj = json.loads(obj)
        except Exception:
            return []
    if isinstance(obj, dict):
        p = obj.get("prediction", [])
    elif isinstance(obj, list):
        p = obj
    else:
        p = []
    return [str(x) for x in p] if isinstance(p, list) else []


def parse_output(text):
    """模型输出可能带代码块或多余文字，尽量抽出 prediction 数组"""
    t = (text or "").strip()
    t = re.sub(r"^```(?:json)?|```$", "", t).strip()
    for candidate in (t,):
        try:
            return get_prediction(json.loads(candidate))
        except Exception:
            pass
    m = re.search(r"\{.*\}", t, re.S)
    if m:
        try:
            return get_prediction(json.loads(m.group(0)))
        except Exception:
            pass
    m = re.search(r"\[.*\]", t, re.S)
    if m:
        try:
            v = json.loads(m.group(0))
            return [str(x) for x in v] if isinstance(v, list) else []
        except Exception:
            pass
    return []


def light(s):
    """轻归一化：去空白，保留数学符号与单位（填空不要全局删符号）"""
    return re.sub(r"\s+", "", str(s)).strip()


# ---------- 2. 数据集 ----------
class QADataset(Dataset):
    def __init__(self, records, tokenizer, max_src=1024, max_tgt=128):
        self.records, self.tok = records, tokenizer
        self.max_src, self.max_tgt = max_src, max_tgt

    def __len__(self):
        return len(self.records)

    def __getitem__(self, idx):
        rec = self.records[idx]
        enc = self.tok(rec["prompt"], truncation=True, max_length=self.max_src)
        dec = self.tok(rec["target"], truncation=True, max_length=self.max_tgt)
        labels = [t if t != self.tok.pad_token_id else -100 for t in dec["input_ids"]]
        return {"input_ids": enc["input_ids"], "attention_mask": enc["attention_mask"],
                "labels": labels}


# ---------- 3. 题型重采样 ----------
def type_counts(records):
    return collections.Counter(r["qtype"] for r in records)


def type_weights(records, mode):
    cnt = type_counts(records)
    base = max(cnt.values())
    w = {}
    for t, n in cnt.items():
        if t == "single_choice" or mode == "baseline":
            w[t] = 1.0
        elif t == "multiple_choice":
            w[t] = 1.0 if mode == "fill_only" else min(5.0, (base / n) ** 0.5)
        elif t == "fill_blank":
            w[t] = 1.0 if mode == "multi_only" else min(5.0, (base / n) ** 0.5)
        else:
            w[t] = 1.0
    return w


def expand_records(records, mode):
    w = type_weights(records, mode)
    expanded = []
    for r in records:
        k = 1 if w[r["qtype"]] <= 1 else int(round(w[r["qtype"]]))
        expanded.extend([r] * k)
    return expanded, type_counts(expanded), w


# ---------- 4. 评测 ----------
def gold_of(rec, key):
    """返回标准答案数组 + 每空备选列表"""
    if rec["id"] in key:
        kr = key[rec["id"]]
        canon = kr.get("canonical_prediction", [])
        accepted = kr.get("accepted_per_blank") or [[c] for c in canon]
        return [str(c) for c in canon], accepted
    canon = get_prediction(rec["target"])
    return canon, [[c] for c in canon]


def score_one(qtype, pred, canon, accepted):
    if qtype == "single_choice":
        return bool(pred) and light(pred[0]) == light(canon[0])
    if qtype == "multiple_choice":
        return bool(pred) and sorted(light(x) for x in pred) == sorted(light(x) for x in canon)
    # 填空：逐空比对备选；空位数不一致即判错
    if len(pred) != len(canon):
        return False
    for i, p in enumerate(pred):
        alts = accepted[i] if i < len(accepted) else [canon[i]]
        if not any(light(p) == light(a) for a in alts):
            return False
    return True


def bleu1(pred, canon):
    pg, gg = " ".join(pred).split(), " ".join(canon).split()
    if not gg:
        return 0.0
    return sum(1 for x in pg if x in gg) / len(gg)


def evaluate(records, preds, key):
    stat = {t: {"n": 0, "ok": 0, "b1": 0.0} for t in TYPE_KEYS}
    valid = anomaly = 0
    per_answer = []
    for rec, raw in zip(records, preds):
        t = rec["qtype"]
        canon, accepted = gold_of(rec, key)
        pred = parse_output(raw)
        is_valid = bool(pred)
        valid += int(is_valid)
        if not is_valid:
            anomaly += 1
        ok = False
        if t in stat:
            stat[t]["n"] += 1
            if is_valid:
                ok = score_one(t, pred, canon, accepted)
                stat[t]["ok"] += int(ok)
                if t == "fill_blank":
                    stat[t]["b1"] += bleu1(pred, canon)
        per_answer.append({"id": rec["id"], "qtype": t, "gold": canon,
                           "pred": pred, "valid": is_valid})

    def rate(t):
        s = stat[t]
        return round(s["ok"] / s["n"], 4) if s["n"] else None

    single, multi, fill = rate("single_choice"), rate("multiple_choice"), rate("fill_blank")
    fill_b1 = round(stat["fill_blank"]["b1"] / stat["fill_blank"]["n"], 4) if stat["fill_blank"]["n"] else None
    avail = [x for x in [single, multi, fill] if x is not None]
    macro = round(sum(avail) / len(avail), 4) if avail else None
    return {
        "单选Accuracy": single,
        "多选完全匹配": multi,
        "填空EM": fill,
        "填空BLEU1": fill_b1,
        "题型宏平均": macro,
        "有效覆盖率": round(valid / len(records), 4) if records else None,
        "异常数": anomaly,
        "样本数": {TYPE_CN[t]: stat[t]["n"] for t in TYPE_KEYS},
    }, per_answer


# ---------- 5. 主流程 ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--dev", required=True)
    ap.add_argument("--test", default="")
    ap.add_argument("--key_test", default="", help="评分键/test.json，正式盲测时提供")
    ap.add_argument("--key_dev", default="", help="可选：dev 评分键；缺省用 dev 记录里的 target")
    ap.add_argument("--mode", choices=["baseline", "both", "multi_only", "fill_only"], required=True)
    ap.add_argument("--output_dir", default="run_scheme1")
    ap.add_argument("--seed", type=int, default=66)
    ap.add_argument("--epochs", type=float, default=2.0)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--max_src", type=int, default=1024)
    ap.add_argument("--max_tgt", type=int, default=128)
    ap.add_argument("--eval_test", action="store_true", help="配置冻结后再开；默认只评开发集")
    ap.add_argument("--max_steps", type=int, default=0, help=">0 时只跑指定步数，仅用于本机冒烟测试，正式实验留 0")
    ap.add_argument("--limit_train", type=int, default=-1, help=">0 时训练集只取前 N 条，仅冒烟测试")
    ap.add_argument("--limit_eval", type=int, default=-1, help=">0 时开发集只取前 N 条，仅冒烟测试")
    args = ap.parse_args()

    random.seed(args.seed); np.random.seed(args.seed); torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)

    train = load_records(args.train)
    dev = load_records(args.dev)
    test = load_records(args.test)
    key_dev = load_key(args.key_dev)
    key_test = load_key(args.key_test)

    cnt0 = type_counts(train)
    train_exp, cnt_sampled, type_w = expand_records(train, args.mode)
    if args.limit_train > 0:
        train_exp = train_exp[:args.limit_train]
    if args.limit_eval > 0:
        dev = dev[:args.limit_eval]

    tok = AutoTokenizer.from_pretrained("google/mt5-small")
    model = MT5ForConditionalGeneration.from_pretrained("google/mt5-small")

    train_ds = QADataset(train_exp, tok, args.max_src, args.max_tgt)
    dev_ds = QADataset(dev, tok, args.max_src, args.max_tgt)
    collator = DataCollatorForSeq2Seq(tok, model=model, label_pad_token_id=-100)

    targs = Seq2SeqTrainingArguments(
        output_dir=os.path.join(args.output_dir, args.mode),
        seed=args.seed,
        num_train_epochs=args.epochs,
        max_steps=args.max_steps if args.max_steps > 0 else -1,
        optim="adafactor", learning_rate=args.lr, lr_scheduler_type="constant",
        per_device_train_batch_size=1, gradient_accumulation_steps=8,
        per_device_eval_batch_size=1,
        logging_steps=50, save_strategy="epoch", eval_strategy="epoch",
        predict_with_generate=True, report_to=[],
    )
    trainer = Seq2SeqTrainer(model=model, args=targs, train_dataset=train_ds,
                             eval_dataset=dev_ds, data_collator=collator,
                             processing_class=tok)

    t0 = time.time()
    trainer.train()
    train_seconds = round(time.time() - t0, 1)

    def gen(records):
        preds = []
        for rec in records:
            enc = tok(rec["prompt"], truncation=True, max_length=args.max_src,
                      return_tensors="pt").to(model.device)
            out = model.generate(**enc, do_sample=False, num_beams=1,
                                 max_new_tokens=args.max_tgt)
            preds.append(tok.decode(out[0], skip_special_tokens=True))
        return preds

    dev_metric, dev_preds = evaluate(dev, gen(dev), key_dev)
    record = {
        "mode": args.mode, "run_id": f"重采样_{args.mode}",
        "模型版本": "google/mt5-small", "随机种子": args.seed,
        "训练耗时秒": train_seconds,
        "训练集原始题型次数": dict(cnt0),
        "扩充后题型次数": dict(cnt_sampled),
        "题型采样权重": type_w,
        "开发集指标": dev_metric,
    }
    if args.eval_test and test:
        test_metric, test_preds = evaluate(test, gen(test), key_test)
        record["测试集指标"] = test_metric
        json.dump(test_preds, open(os.path.join(args.output_dir, f"pred_test_{args.mode}.json"),
                                   "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(dev_preds, open(os.path.join(args.output_dir, f"pred_dev_{args.mode}.json"),
                              "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(record, open(os.path.join(args.output_dir, f"result_{args.mode}.json"),
                            "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(record, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
