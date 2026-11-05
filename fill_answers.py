"""批量补答案：遍历candidates.json，访问每道题详情页提取答案（不保存HTML evidence）"""
import json, time, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'data_21_physics'
sys.path.insert(0, str(ROOT))
from answer21 import extract_detail_answer

data = json.loads((OUT / 'candidates.json').read_text(encoding='utf-8'))
print(f'共 {len(data)} 道题')
need = [q for q in data if not q.get('answer')]
print(f'需要补答案: {len(need)} 道')

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(str(OUT / 'browser_profile'), headless=False)
    page = ctx.new_page()
    page.goto('https://zujuan.21cnjy.com', wait_until='domcontentloaded', timeout=30000)
    input('请在浏览器里登录组卷网账号（确认右上角显示你的账号名），登录好后按回车开始：')
    done = 0
    ok = 0
    for i, q in enumerate(need):
        try:
            page.goto(q['source_url'], wait_until='domcontentloaded', timeout=45000)
            page.wait_for_timeout(800)
            html = page.content()
            result = extract_detail_answer(html, q.get('source_question_id'))
            if result['status'] == 'ok' and result['answer']:
                q['answer'] = result['answer']
                q['answer_raw'] = result['raw']
                ok += 1
            q['answer_fetch_status'] = result['status']
            done += 1
            if done % 20 == 0:
                save = {x['id']: x for x in data}
                (OUT / 'candidates.json').write_text(
                    json.dumps(list(save.values()), ensure_ascii=False, indent=2), encoding='utf-8')
                print(f'进度 {done}/{len(need)}，成功 {ok}')
            time.sleep(1)
        except Exception as e:
            print(f'  {q["id"]} 失败: {e}')
            done += 1
            time.sleep(2)
    save = {x['id']: x for x in data}
    (OUT / 'candidates.json').write_text(
        json.dumps(list(save.values()), ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'\n完成！补答案 {ok}/{len(need)}')
    ctx.close()
