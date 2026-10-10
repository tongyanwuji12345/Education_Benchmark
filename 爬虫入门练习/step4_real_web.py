"""真实网站入门：只抓取 Quotes to Scrape 首页。"""
import json
from pathlib import Path

import requests
from bs4 import BeautifulSoup

url = "https://quotes.toscrape.com/page/2"
output_dir = Path(__file__).resolve().parent / "output"
output_dir.mkdir(exist_ok=True)


def main():
    response = requests.get(url, timeout=20)
    response.raise_for_status()
    print("状态码：", response.status_code)
    (output_dir / "real_page.html").write_bytes(response.content)
    soup = BeautifulSoup(response.content, "html.parser")
    cards = soup.select("div.quote")
    if not cards:
        raise ValueError("没有找到名言卡片，请检查保存的网页")
    records = []
    for card in cards:
        text_node = card.select_one("span.text")
        author_node = card.select_one("small.author")
        if text_node is None or author_node is None:
            raise ValueError("某张卡片缺少正文或作者")
        records.append({
            "text": text_node.get_text(" ", strip=True),
            "author": author_node.get_text(" ", strip=True),
            "tags": [tag.get_text(" ", strip=True) for tag in card.select("a.tag")],
            "source_url": url,
        })
    output_file = output_dir / "real_quotes.json"
    output_file.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"提取到 {len(records)} 条名言")
    print("第一条作者：", records[0]["author"])
    print("保存位置：", output_file)


if __name__ == "__main__":
    try:
        main()
    except requests.exceptions.SSLError:
        print("HTTPS 证书验证失败。请保留完整报错以便排查；不要关闭证书验证。")
    except (requests.RequestException, ValueError) as error:
        print("处理失败：", error)
