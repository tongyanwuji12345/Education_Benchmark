import json
from pathlib import Path
from bs4 import BeautifulSoup
import warnings
warnings.filterwarnings('ignore')

def clean_html(h):
    if not h: return ''
    soup = BeautifulSoup(h, 'html.parser')
    for img in soup.find_all('img'):
        img.replace_with('[图片]')
    return soup.get_text(' ', strip=True)

topics = {
    'data_21_physics': '动量',
    'data_21_zhendong': '振动与波',
    'data_21_rexue': '热学',
    'data_21_guangxue': '光学',
    'data_21_jichu': '基础物理',
}

for folder, name in topics.items():
    p = Path(r'D:\physics_crawl') / folder / 'candidates.json'
    if not p.exists():
        print(f'{name}: 文件夹不存在，跳过')
        continue
    data = json.loads(p.read_text(encoding='utf-8'))
    has_ans = sum(1 for q in data if q.get('answer'))
    has_exp = sum(1 for q in data if q.get('explanation'))
    html = ['<html><meta charset="utf-8"><body style="max-width:900px;margin:30px auto;font:16px/1.8 sans-serif">']
    html.append(f'<h1>{name} {len(data)}题（{has_ans}题有答案，{has_exp}题有解析）</h1>')
    for q in data:
        ans = ''.join(q.get('answer', [])) or '未获取'
        exp = clean_html(q.get('explanation', '')) or '无'
        stem = clean_html(q.get('stem_html', q.get('stem','')))
        html.append(f'<div style="border:1px solid #ddd;padding:16px;margin:12px 0">')
        html.append(f'<b>第{q["question_no"]}题</b><br>')
        html.append(f'{stem}<br><br>')
        for k, v in q.get('options', {}).items():
            html.append(f'<div style="padding:4px">{k}. {v}</div>')
        html.append(f'<br><b style="color:green">答案: {ans}</b><br>')
        html.append(f'<details><summary>查看解析</summary><p style="color:#333;background:#f5f5f5;padding:10px">{exp}</p></details>')
        html.append('</div>')
    html.append('</body></html>')
    out = Path(r'D:\physics_crawl') / folder / 'preview_new.html'
    out.write_text('\n'.join(html), encoding='utf-8')
    print(f'{name}: {len(data)}题，{has_ans}有答案，{has_exp}有解析')
