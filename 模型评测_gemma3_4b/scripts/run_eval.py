# -*- coding: utf-8 -*-
"""
纯文本题集评测主脚本（本地 Ollama + gemma3:4b）。
流程：读规整题集 -> 逐题发请求 -> 提取模型答案 -> 集合一致判分 -> 逐题写 JSONL 日志 -> 汇总指标。
口径：每题独立请求、0-shot、temperature=0、单选多选都按“选项集合完全一致”判分。
只跑纯文本，不碰图文大包。

用法（在 评测 目录或任意目录都可，路径写的是绝对路径）：
  py -3.12 run_eval.py --limit 10 --tag smoke      # 先小批跑 10 道试跑
  py -3.12 run_eval.py --subject chemistry --tag chem
  py -3.12 run_eval.py --tag full                   # 全量 501 道
"""
import argparse
import json
import os
import re
import time
import datetime

import ollama

# ============ 固定配置（一般不用改） ============
HOST = "http://127.0.0.1:11434"          # 本地 Ollama 服务地址（默认 11434）
MODEL = "gemma3:4b"                       # 本机负责的图文模型，纯文本也用它跑
TEMPERATURE = 0                           # 温度固定 0，减少随机性
NUM_PREDICT = 64                          # 输出上限（token），防止模型发散或截断
THINKING = "disabled"                     # 该 GGUF 模板无 think 标签，未启用显式思考
PROMPT_VERSION = "v1-zero-shot"           # 提示词版本，便于后续对照
RETRIES = 2                               # 连接失败时的重试次数
REQUEST_TIMEOUT = 120                     # 单题超时秒数
# 实际传给模型的推理参数快照（top_p/top_k 等沿用模型默认，这里只固定 temperature 与输出上限）
OPTIONS_USED = {"temperature": TEMPERATURE, "num_predict": NUM_PREDICT}

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库"
DATASET = os.path.join(BASE, "评测", "dataset_eval.json")
RESULTS_DIR = os.path.join(BASE, "评测", "results")
os.makedirs(RESULTS_DIR, exist_ok=True)

SUBJECT_CN = {"chemistry": "化学", "physics": "物理"}


def build_prompt(item):
    """把一道题拼成发给模型的提示词（0-shot，只要求回 JSON）。"""
    subject_cn = SUBJECT_CN.get(item["subject"], item["subject"])
    type_cn = "多选题" if item["question_type"] == "multiple_choice" else "单选题"
    options_text = "\n".join(f"{k}. {v}" for k, v in item["options"].items())
    return (
        f"请根据题干和选项解答高中{subject_cn}选择题。{type_cn}选出正确选项，"
        "多选题要选出全部正确选项。只输出JSON，格式 {\"answers\":[\"A\"]}，"
        "多选按字母顺序排列，不要输出解释或其他内容。\n"
        f"题型：{type_cn}\n题干：{item['stem']}\n{options_text}"
    )


def parse_answers(content):
    """从模型返回里提取答案字母列表。返回 (字母列表, 状态)。
    状态：ok 提取到答案；format_invalid 提取不到有效答案。"""
    if not content or not str(content).strip():
        return [], "format_invalid"
    text = str(content).strip()
    letters = []
    # 第一步：按 JSON 解析，兼容 answers / answer 两个键，值可能是字符串或列表
    try:
        obj = json.loads(text)
        raw = obj.get("answers", obj.get("answer", None))
        if isinstance(raw, str):
            letters = re.findall(r"[A-F]", raw.upper())
        elif isinstance(raw, list):
            letters = [str(x).strip().upper() for x in raw if str(x).strip()]
    except Exception:
        raw = None
    # 第二步：JSON 解析失败时，兜底抓文本里出现的 A-F 字母
    if not letters:
        letters = re.findall(r"[A-F]", text.upper())
    letters = sorted(set(x for x in letters if x in "ABCDEF"))
    if not letters:
        return [], "format_invalid"
    return letters, "ok"


def judge(gold, pred, status):
    """判分。返回 (score_status, is_correct)。"""
    if status == "failed":
        return "failed", False
    if status == "format_invalid" or not pred:
        return "format_invalid", False
    if set(gold) == set(pred):
        return "correct", True
    return "wrong", False


def load_done_ids(jsonl_path):
    """读已有日志，拿到已跑过的题号，用于断点续跑。"""
    done = set()
    if os.path.exists(jsonl_path):
        with open(jsonl_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    done.add(json.loads(line)["id"])
                except Exception:
                    pass
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 道，0 表示不限制")
    ap.add_argument("--subject", default="all", choices=["all", "chemistry", "physics"])
    ap.add_argument("--tag", default="run", help="结果文件标签，便于区分批次")
    ap.add_argument("--dataset", default=DATASET, help="指定题集 JSON 路径，默认全量题集")
    args = ap.parse_args()

    # 读题集
    with open(args.dataset, encoding="utf-8") as f:
        dataset = json.load(f)

    # 按学科过滤
    if args.subject != "all":
        dataset = [x for x in dataset if x["subject"] == args.subject]
    # 按数量截断（小批试跑用）
    if args.limit and args.limit > 0:
        dataset = dataset[:args.limit]

    run_id = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    jsonl_path = os.path.join(RESULTS_DIR, f"run_{args.tag}_{run_id}.jsonl")
    done = load_done_ids(jsonl_path)

    client = ollama.Client(host=HOST)
    total = len(dataset)
    print(f"本次计划评测 {total} 道；结果日志：{jsonl_path}")

    for idx, item in enumerate(dataset, 1):
        if item["id"] in done:
            print(f"[{idx}/{total}] {item['id']} 已存在，跳过")
            continue

        prompt = build_prompt(item)
        record = {
            "run_id": run_id,
            "timestamp": datetime.datetime.now().isoformat(),
            "model": MODEL,
            "host": HOST,
            "temperature": TEMPERATURE,
            "thinking": THINKING,
            "options_used": OPTIONS_USED,
            "request_timeout": REQUEST_TIMEOUT,
            "prompt_version": PROMPT_VERSION,
            "id": item["id"],
            "subject": item["subject"],
            "question_type": item["question_type"],
            "knowledge_tags": item["knowledge_tags"],
            "stem": item["stem"],
            "options": item["options"],
            "gold_answer": item["answer"],
            "prompt": prompt,
            "raw_output": None,
            "model_answer": [],
            "score_status": None,
            "is_correct": False,
            "latency_sec": None,
            "load_duration_ns": None,
            "prompt_eval_ns": None,
            "eval_duration_ns": None,
            "prompt_eval_count": None,
            "eval_count": None,
            "retry_count": 0,
            "error": None,
        }

        # 带重试地调用模型
        last_err = None
        resp = None
        for attempt in range(RETRIES + 1):
            try:
                t0 = time.time()
                resp = client.chat(
                    model=MODEL,
                    messages=[{"role": "user", "content": prompt}],
                    format="json",
                    options=OPTIONS_USED,
                    stream=False,
                )
                record["latency_sec"] = round(time.time() - t0, 3)
                record["retry_count"] = attempt
                last_err = None
                break
            except Exception as e:
                last_err = f"{type(e).__name__}: {e}"
                record["retry_count"] = attempt + 1
                time.sleep(2)

        if last_err is not None:
            record["score_status"], record["is_correct"] = judge(item["answer"], [], "failed")
            record["error"] = last_err
        else:
            record["raw_output"] = resp.message.content
            record["load_duration_ns"] = getattr(resp, "load_duration", None)
            record["prompt_eval_ns"] = getattr(resp, "prompt_eval_duration", None)
            record["eval_duration_ns"] = getattr(resp, "eval_duration", None)
            record["prompt_eval_count"] = getattr(resp, "prompt_eval_count", None)
            record["eval_count"] = getattr(resp, "eval_count", None)
            pred, parse_status = parse_answers(resp.message.content)
            record["model_answer"] = pred
            record["score_status"], record["is_correct"] = judge(item["answer"], pred, parse_status)

        # 逐题追加写一行，避免中途丢失
        with open(jsonl_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

        mark = "对" if record["is_correct"] else record["score_status"]
        print(f"[{idx}/{total}] {item['id']} {SUBJECT_CN.get(item['subject'], '')} "
              f"标准答案={''.join(item['answer'])} 模型={''.join(record['model_answer'])} -> {mark}")

    print(f"\n评测结束。日志：{jsonl_path}")
    print("接下来运行 summarize.py 汇总指标：")
    print(f'  py -3.12 summarize.py --jsonl "{jsonl_path}"')


if __name__ == "__main__":
    main()
