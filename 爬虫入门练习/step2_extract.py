import json
from pathlib import Path
import requests
from bs4 import BeautifulSoup

url = "http://127.0.0.1:8000/questions/1.html"
response = requests.get(url, timeout=10)
response.raise_for_status()
soup = BeautifulSoup(response.content, "html.parser")

# .question 表示 class="question" 的元素
question_node = soup.select_one(".question")
stem_node = question_node.select_one(".stem")
option_nodes = question_node.select(".options li")
answer_node = question_node.select_one(".answer")

options = {}
for node in option_nodes:
    label = node["data-label"]
    text = node.get_text(" ", strip=True)
    options[label] = text.removeprefix(label + ".").strip()

question = {
    "id": question_node["data-id"],
    "subject": question_node["data-subject"],
    "question_type": question_node["data-type"],
    "stem": stem_node.get_text(" ", strip=True),
    "options": options,
    "answer": answer_node["data-answer"].split(","),
    "source_url": url,
    "review_status": "pending",
}

output = Path(__file__).resolve().parent / "output"
output.mkdir(exist_ok=True)
path = output / "one_question.json"
path.write_text(json.dumps(question, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(question, ensure_ascii=False, indent=2))
print("保存位置：", path)
