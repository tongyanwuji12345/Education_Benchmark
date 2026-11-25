# -*- coding: utf-8 -*-
"""
图文选择题评测脚本（本地 Ollama + gemma3:4b）。
在纯文本 run_eval.py 基础上增加图片通道：题干图 + 选项位图一起读成 base64 喂给模型。
口径与纯文本一致：每题独立请求、0-shot、temperature=0、单选多选都按“选项集合完全一致”判分；
公式 mathml 不喂图，答案解析图不喂。

用法：
  py -3.12 run_eval_visual.py --limit 10 --tag visual_smoke   # 10 道小批试跑
  py -3.12 run_eval_visual.py --tag visual_full               # 全量 200 道
"""
import argparse
import base64
import json
import os
import re
import time
import datetime

import ollama

# ============ 固定配置（与纯文本基线保持一致） ============
HOST = "http://127.0.0.1:11434"
MODEL = "gemma3:4b"
TEMPERATURE = 0
NUM_PREDICT = 64
THINKING = "disabled"
PROMPT_VERSION = "v1-zero-shot-vision"
RETRIES = 2
REQUEST_TIMEOUT = 120
OPTIONS_USED = {"temperature": TEMPERATURE, "num_predict": NUM_PREDICT}

BASE = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库"
DATASET = os.path.join(BASE, "评测", "dataset_visual.json")
RESULTS_DIR = os.path.join(BASE, "评测", "results")
os.makedirs(RESULTS_DIR, exist_ok=True)

SUBJECT_CN = {"chemistry": "化学", "physics": "物理"}


def build_prompt(item):
    """把题干、选项拼成提示词，并提示模型结合配图作答。"""
    subject_cn = SUBJECT_CN.get(item["subject"], item["subject"])
    type_cn = "多选题" if item["question_type"] == "multiple_choice" else "单选题"
    options_text = "\n".join(f"{k}. {v}" for k, v in item["options"].items())
    return (
        f"请根据题干、配图和选项解答高中{subject_cn}选择题。{type_cn}选出正确选项，"
        "多选题要选出全部正确选项。只输出JSON，格式 {\"answers\":[\"A\"]}，"
        "多选按字母顺序排列，不要输出解释或其他内容。\n"
        f"题型：{type_cn}\n题干：{item['stem']}\n{options_text}"
    )


def load_image_b64(paths):
    """把本地图片逐张读成 base64 字符串列表，供 Ollama images 通道使用。"""
    images = []
    for p in paths:
        with open(p, "rb") as f:
            images.append(base64.b64encode(f.read()).decode("utf-8"))
    return images


def parse_answers(content):
    """从模型返回里提取答案字母列表。返回 (字母列表, 状态)。"""
    if not content or not str(content).strip():
        return [], "format_invalid"
    text = str(content).strip()
    letters = []
    try:
        obj = json.loads(text)
        raw = obj.get("answers", obj.get("answer", None))
        if isinstance(raw, str):
            letters = re.findall(r"[A-F]", raw.upper())
        elif isinstance(raw, list):
            letters = [str(x).strip().upper() for x in raw if str(x).strip()]
    except Exception:
        raw = None
    if not letters:
        letters = re.findall(r"[A-F]", text.upper())
    letters = sorted(set(x for x in letters if x in "ABCDEF"))
    if not letters:
        return [], "format_invalid"
    return letters, "ok"


def judge(gold, pred, status):
    """判分：failed / format_invalid / wrong / correct。"""
    if status == "failed":
        return "failed", False
    if status == "format_invalid" or not pred:
        return "format_invalid", False
    if set(gold) == set(pred):
        return "correct", True
    return "wrong", False


def load_done_ids(jsonl_path):
    """读已有日志，拿到已跑题号，用于断点续跑。"""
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
    ap.add_argument("--tag", default="visual", help="结果文件标签")
    ap.add_argument("--dataset", default=DATASET, help="题集 JSON 路径")
    ap.add_argument("--init-from", default="", help="旧日志路径：启动时把其中本题集已完成记录复制过来续跑，避免重跑")
    args = ap.parse_args()

    with open(args.dataset, encoding="utf-8") as f:
        dataset = json.load(f)

    if args.subject != "all":
        dataset = [x for x in dataset if x["subject"] == args.subject]
    if args.limit and args.limit > 0:
        dataset = dataset[:args.limit]

    run_id = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    jsonl_path = os.path.join(RESULTS_DIR, f"run_{args.tag}_{run_id}.jsonl")

    # 断点初始化：把旧日志里属于本题集的已完成记录复制到新日志，续跑时跳过，不重跑
    if args.init_from and os.path.exists(args.init_from):
        keep_ids = {x["id"] for x in dataset}
        copied = 0
        with open(args.init_from, encoding="utf-8") as fsrc:
            for line in fsrc:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                if rec.get("id") in keep_ids:
                    with open(jsonl_path, "a", encoding="utf-8") as fdst:
                        fdst.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    copied += 1
        print(f"从旧日志续跑，复制已完成记录 {copied} 道")

    done = load_done_ids(jsonl_path)

    client = ollama.Client(host=HOST)
    total = len(dataset)
    print(f"本次计划图文评测 {total} 道；结果日志：{jsonl_path}")

    for idx, item in enumerate(dataset, 1):
        if item["id"] in done:
            print(f"[{idx}/{total}] {item['id']} 已存在，跳过")
            continue

        prompt = build_prompt(item)
        image_paths = item.get("image_paths", [])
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
            "image_count": len(image_paths),
            "image_paths": image_paths,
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

        # 读图转 base64；读图失败按该题失败处理，不中断整批
        try:
            images_b64 = load_image_b64(image_paths)
        except Exception as e:
            images_b64 = []
            record["error"] = f"image_read_error: {type(e).__name__}: {e}"

        last_err = None
        resp = None
        for attempt in range(RETRIES + 1):
            try:
                t0 = time.time()
                messages = [{"role": "user", "content": prompt, "images": images_b64}]
                resp = client.chat(
                    model=MODEL,
                    messages=messages,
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
            if record["error"] is None:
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

        with open(jsonl_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

        mark = "对" if record["is_correct"] else record["score_status"]
        print(f"[{idx}/{total}] {item['id']} {SUBJECT_CN.get(item['subject'], '')} "
              f"图{len(image_paths)}张 标准答案={''.join(item['answer'])} "
              f"模型={''.join(record['model_answer'])} -> {mark}")

    print(f"\n图文评测结束。日志：{jsonl_path}")
    print("接下来运行 summarize.py 汇总指标：")
    print(f'  py -3.12 summarize.py --jsonl "{jsonl_path}"')


if __name__ == "__main__":
    main()
