"""补解析：访问详情页提取解析文字"""
import json, time, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'data_21_physics'
sys.path.insert(0, str(ROOT))
from answer21 import detail_question

data = json.loads((OUT / 'candidates.json').read_text(encoding='utf-8'))
need = [q for q in data if q.get('answer') and not q.get('explanation')]
print(f'共{len(data)}题，已有答案{sum(1 for q in data if q.get("answer"))}题')
print(f'需要补解析: {len(need)}题')

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(str(OUT / 'browser_profile'), headless=False)
    page = ctx.new_page()
    page.goto('https://zujuan.21cnjy.com', wait_until='domcontentloaded', timeout=30000)
    input('确认浏览器已登录，按回车开始：')
    done = 0
    ok = 0
    for q in need:
        try:
            page.goto(q['source_url'], wait_until='domcontentloaded', timeout=45000)
            page.wait_for_timeout(800)
            html = page.content()
            qobj = detail_question(html)
            if qobj and qobj.get('explanation'):
                q['explanation'] = qobj['explanation']
                ok += 1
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
    print(f'\n完成！补解析 {ok}/{len(need)}')
    ctx.close()
