import json
from pathlib import Path

topics = {
    'data_21_physics': '动量',
    'data_21_zhendong': '振动与波',
    'data_21_rexue': '热学',
    'data_21_guangxue': '光学',
    'data_21_jindai': '近代物理',
}

for folder, name in topics.items():
    p = Path(r'D:\physics_crawl') / folder / 'candidates.json'
    if not p.exists():
        print(f'{name}: 不存在')
        continue
    data = json.loads(p.read_text(encoding='utf-8'))
    total = len(data)
    has_stem = sum(1 for q in data if q.get('stem'))
    has_options = sum(1 for q in data if q.get('options') and len(q['options']) >= 4)
    has_ans = sum(1 for q in data if q.get('answer') and len(q['answer']) > 0)
    has_exp = sum(1 for q in data if q.get('explanation') and len(q['explanation']) > 10)
    print(f'=== {name} ({total}题) ===')
    print(f'  有题干: {has_stem}/{total}')
    print(f'  有4个选项: {has_options}/{total}')
    print(f'  有答案: {has_ans}/{total}')
    print(f'  有解析: {has_exp}/{total}')
    # 抽查第一题
    q = data[0]
    print(f'  第1题答案: {"".join(q.get("answer",[]))}')
    print(f'  第1题解析前80字: {str(q.get("explanation",""))[:80]}')
    print()
