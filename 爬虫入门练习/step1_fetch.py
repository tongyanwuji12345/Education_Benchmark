from pathlib import Path
import requests

url = "http://127.0.0.1:8000/questions/1.html"
response = requests.get(url, timeout=10)
response.raise_for_status()
response.encoding = "utf-8"
output = Path(__file__).resolve().parent / "output"
output.mkdir(exist_ok=True)
(output / "raw_question.html").write_bytes(response.content)
print("状态码：", response.status_code)
print("网页前 300 个字符：")
print(response.text[:300])
print("原网页已保存到：", output / "raw_question.html")
