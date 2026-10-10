import json
import time
from pathlib import Path
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

BASE_URL = "http://127.0.0.1:8000/index.html"
output = Path(__file__).resolve().parent / "output"
output.mkdir(exist_ok=True)


def fetch_soup(url):
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    return BeautifulSoup(response.content, "html.parser")


def collect_one(url):
    soup = fetch_soup(url)
    node = soup.select_one(".question")
    if node is None:
        raise ValueError("没有找到题目")
    stem = node.select_one(".stem")
    answer = node.select_one(".answer")
    if stem is None or answer is None:
        raise ValueError("题干或答案缺失")
    options = {}
    for option in node.select(".options li"):
        label = option["data-label"]
        if label in options:
            raise ValueError("选项编号重复")
        options[label] = option.get_text(" ", strip=True).removeprefix(label + ".").strip()
    answers = sorted(set(answer["data-answer"].split(",")))
    if len(options) < 2 or not all(options.values()):
        raise ValueError("选项不完整")
    if not answers or any(a not in options for a in answers):
        raise ValueError("答案与选项不匹配")
    kind = node["data-type"]
    if kind not in {"single_choice", "multiple_choice"}:
        raise ValueError("不属于本练习的客观题类型")
    if kind == "single_choice" and len(answers) != 1:
        raise ValueError("单选题答案数量异常")
    stem_text = stem.get_text(" ", strip=True)
    if not stem_text:
        raise ValueError("题干为空")
    return {
        "id": node["data-id"], "subject": node["data-subject"],
        "question_type": kind, "stem": stem_text, "options": options,
        "answer": answers, "source_url": url, "review_status": "pending",
    }


if __name__ == "__main__":
    index = fetch_soup(BASE_URL)
    links = list(dict.fromkeys(
        urljoin(BASE_URL, a["href"])
        for a in index.select("a.question-link[href]")
    ))
    print(f"发现 {len(links)} 个题目链接")
    count = 0
    seen = set()
    # 每次运行重新生成本次结果，避免重复追加
    with (output / "questions.jsonl").open("w", encoding="utf-8") as good, \
         (output / "errors.jsonl").open("w", encoding="utf-8") as bad:
        for url in links:
            try:
                question = collect_one(url)
                key = (question["stem"], tuple(sorted(question["options"].items())))
                if key in seen:
                    print("跳过重复题：", url)
                    continue
                seen.add(key)
                good.write(json.dumps(question, ensure_ascii=False) + "\n")
                good.flush()
                count += 1
                print(f"已保存 {count} 题：{question['id']}")
            except (requests.RequestException, ValueError, KeyError) as error:
                bad.write(json.dumps({"url": url, "error": str(error)}, ensure_ascii=False) + "\n")
                bad.flush()
                print("失败：", url, error)
            time.sleep(0.5)
    print(f"完成：{count} 道候选题；请人工复核。")
    print("保存位置：", output / "questions.jsonl")
