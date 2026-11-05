"""二一组卷网页面采集器：可见浏览器 + 人工确认范围 + 自动保存。
首次运行：python -m pip install playwright beautifulsoup4
         python -m playwright install chromium
只采选择题；选择器集中在下方，可在网页结构变化时调整。
"""
import argparse
import hashlib
import json
import re
import time
import html as html_lib
from datetime import datetime
import shutil
from collections import Counter
from answer21 import extract_detail_answer, apply_detail_answer, login_status
from pathlib import Path
from urllib.parse import urljoin, urlparse, parse_qs
from bs4 import BeautifulSoup, Comment

DEFAULT_URL = 'https://zujuan.21cnjy.com/question?tree_type=knowledge&xd=3&chid=6'
# 已按用户提供的2026-10-15题库列表HTML验证。
QUESTION = '.question-block'
STEM = '.q-mc .q-tit'
OPTION = '.q-mc .exam-s .op-item'
# 已登录答案结构尚待实页验证；兼容带【答案】标题的 q-analyize-item。
ANSWER = '.question-answer, .answer-content, .ques-answer, .answer'
TYPE = '.q-attribute .q-attr > span:first-child'


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()[:24]


def math_text(markup):
    """可读表达仅供浏览，精确MathML仍保存在images条目与HTML中。"""
    def walk(node):
        if not getattr(node, 'name', None):
            return str(node)
        children = [walk(x) for x in node.children if getattr(x, 'name', None) or str(x).strip()]
        if node.name == 'mfrac' and len(children) == 2:
            return f'({children[0]})/({children[1]})'
        if node.name == 'msqrt':
            return '√(' + ''.join(children) + ')'
        if node.name in ('msup', 'msub') and len(children) == 2:
            return children[0] + ('^' if node.name == 'msup' else '_') + '(' + children[1] + ')'
        if node.name == 'msubsup' and len(children) == 3:
            return children[0] + '_(' + children[1] + ')^(' + children[2] + ')'
        return ''.join(children)
    return walk(BeautifulSoup(markup, 'html.parser')).strip()


def clean_fragment(node, stem=False):
    clone = BeautifulSoup(str(node), 'html.parser')
    for unwanted in clone.select('.ques-origin, a.alnk-jump[href*="/paper/view/"], .q-attribute, .q-handle, .q-msg, .q-nologin-tips, script, style'):
        unwanted.decompose()
    for comment in clone.find_all(string=lambda x: isinstance(x, Comment)):
        comment.extract()
    if stem:
        first = next((x for x in clone.descendants if isinstance(x, str) and x.strip()), None)
        if first is not None:
            first.replace_with(re.sub(r'^\s*\d+[.．、]\s*', '', str(first)))
    return clone


def rich_text(node):
    clone = clean_fragment(node)
    for i, image in enumerate(clone.select('img')):
        src = image.get('data-src') or image.get('src') or ''
        mml = parse_qs(urlparse(src).query).get('mml', [''])[0]
        image.replace_with(' [公式' + str(i + 1) + ':' + math_text(mml) + '] ' if mml else f' [图片{i + 1}] ')
    return re.sub(r'\s+', ' ', clone.get_text(' ', strip=True)).strip()


def parse_html(html, url, subject, assumed_type=''):
    soup = BeautifulSoup(html, 'html.parser')
    records = []
    # 翻页后的简化模板没有逐题标签；只接受已验证的单选筛选参数或明确多选筛选。
    filters = parse_qs(urlparse(url).query)
    active_types = [x.get_text('', strip=True) for x in soup.select('.et-val.active')]
    selected_type = ''
    if filters.get('question_type_ids') == ['1'] and any(t in ('选择题', '单选题', '单项选择题') for t in active_types):
        selected_type = 'single_choice'
    elif any(t in ('多选题', '多项选择题') for t in active_types):
        selected_type = 'multiple_choice'
    for box in soup.select(QUESTION):
        stem = box.select_one(STEM)
        nodes = box.select(OPTION)
        if not stem or len(nodes) < 2:
            continue
        node_type = box.select_one(TYPE)
        type_text = node_type.get_text(' ', strip=True) if node_type else ''
        qtype = 'multiple_choice' if re.search('多选|多项选择', type_text) else 'single_choice' if re.search('单选|单项选择', type_text) else (selected_type if not type_text else '')
        # 逐题标签优先；简化模板使用页面明确的选择题筛选，不猜未知类型。
        if not qtype:
            continue
        answer_node = box.select_one(ANSWER)
        explanation = ''
        for item in box.select('.q-analyize-item'):
            title = item.select_one('.q-analyize-mt')
            body = item.select_one('.q-analyize-mc')
            if not title or not body:
                continue
            label = title.get_text('', strip=True)
            if label in ('【答案】', '答案'):
                answer_node = body
            elif '解析' in label:
                explanation += rich_text(body)
        raw = answer_node.get_text(' ', strip=True) if answer_node else ''
        answer_text = re.sub(r'^\s*(?:【答案】|参考答案|正确答案|答案)\s*[:：]?\s*', '', raw).strip().strip('【】[]（）()')
        answer = sorted(set(re.findall('[A-F]', answer_text.upper()))) if re.fullmatch(r'[A-Fa-f\s,，、;；]+', answer_text) else []
        options = {}
        display_stem = clean_fragment(stem, stem=True)
        fragments = [('stem', display_stem)]
        for i, node in enumerate(nodes):
            label_node = node.select_one('.op-item-nut')
            label_match = re.search('[A-F]', label_node.get_text() if label_node else '')
            label = label_match[0] if label_match else chr(65 + i)
            body = clean_fragment(node.select_one('.op-item-meat') or node)
            options[label] = rich_text(body)
            fragments.append(('option:' + label, body))
        issues = []
        if box.select_one('.q-nologin-tips'):
            issues.append('login_required_for_answer')
        if not answer or not set(answer).issubset(options):
            issues.append('missing_or_invalid_answer')
        if qtype == 'single_choice' and len(answer) > 1:
            issues.append('single_choice_answer_count')
        detail = box.select_one('a[href*="/question/detail/"]')
        detail_id = re.search(r'/question/detail/(\d+)', detail.get('href', '')) if detail else None
        qid = stem.get('data-qid') or (detail_id[1] if detail_id else None)
        origin = box.select_one('.cite-item') or stem.select_one('a[href*="/paper/view/"]')
        record = {'id': '21cnjy_' + qid if qid else sha(str(stem)), 'source_question_id': qid,
                  'subject': subject, 'stage': 'high_school', 'question_type': qtype,
                  'question_type_raw': type_text, 'stem': rich_text(display_stem),
                  'stem_html': str(display_stem), 'options': options,
                  'options_html': {k.split(':', 1)[1]: str(n) for k, n in fragments[1:]},
                  'answer_raw': raw, 'answer': answer, 'explanation': explanation,
                  'source_url': urljoin(url, detail['href']) if detail else url, 'list_url': url,
                  'paper_title': origin.get_text(' ', strip=True) if origin else '',
                  'paper_url': urljoin(url, origin['href']) if origin else '',
                  'knowledge_tags': [x.get_text(' ', strip=True) for x in box.select('.knowledge_link')],
                  'source_name': '二一组卷网', 'images': [], 'quality_issues': issues,
                  'review_status': 'needs_fix' if issues else 'pending_review'}
        for position, node in fragments:
            for index, img in enumerate(node.select('img'), 1):
                src = img.get('data-src') or img.get('data-original') or img.get('src')
                full_url = urljoin(url, src) if src else ''
                mml = parse_qs(urlparse(full_url).query).get('mml', [''])[0]
                record['images'].append({'image_id': f'{record["id"]}:{position}:{index}', 'position': position, 'index': index, 'url': full_url,
                                         'path': '', 'kind': 'formula' if mml else 'figure', 'mathml': mml})
        records.append(record)
    return records


def next_page_url(html, current_url):
    soup = BeautifulSoup(html, 'html.parser')
    for link in soup.select('.pagenum a[href]'):
        if link.get_text('', strip=True) != '下一页':
            continue
        target = urljoin(current_url, link['href'])
        if urlparse(target).scheme in ('http', 'https') and urlparse(target).netloc == urlparse(current_url).netloc:
            return target
    return None


def localize_html(record):
    """按题目、位置和DOM图片序号绑定，避免不同选项图片混用。"""
    for position, original in [('stem', record['stem_html'])] + [('option:' + k, v) for k, v in record['options_html'].items()]:
        fragment = BeautifulSoup(original, 'html.parser')
        mapping = {i['index']: i for i in record['images'] if i['position'] == position}
        for index, img in enumerate(fragment.select('img'), 1):
            item = mapping.get(index)
            if item:
                if item.get('mathml'):
                    math = BeautifulSoup(item['mathml'], 'html.parser').find('math')
                    if math:
                        math['data-image-id'] = item['image_id']
                        img.replace_with(math)
                        continue
                img['data-image-id'] = item['image_id']
                img['data-original-src'] = item['url']
                img['src'] = item['path'] or item['url']
                for attr in ('srcset', 'data-src', 'data-original', 'loading'):
                    img.attrs.pop(attr, None)
        if position == 'stem':
            record['stem_html_local'] = str(fragment)
        else:
            record.setdefault('options_html_local', {})[position.split(':', 1)[1]] = str(fragment)


def safe_fragment(markup):
    # 原站HTML只作为内容展示，去除脚本、事件和外部框架。
    soup = BeautifulSoup(markup, 'html.parser')
    for node in soup.select('script, iframe, object, embed, link, style'):
        node.decompose()
    for node in soup.find_all(True):
        for attr in list(node.attrs):
            if attr.lower().startswith('on'):
                del node[attr]
        for attr in ('href', 'src'):
            if str(node.get(attr, '')).lstrip().lower().startswith('javascript:'):
                del node[attr]
    return str(soup)


def write_preview(records, root, name='preview.html'):
    parts = ['<!doctype html><html lang="zh"><meta charset="utf-8"><title>选择题图文核对</title><style>body{max-width:1000px;margin:30px auto;font:17px/1.8 sans-serif;padding:16px}article{border:1px solid #ddd;padding:24px;margin:24px 0}img{max-width:100%;vertical-align:middle}.option{padding:8px}.status{color:#b44}.q-tit{display:inline}a.ques-origin{display:none}</style><h1>选择题图文核对</h1><p>每题及A/B/C/D选项分别绑定图片；缺失图片或答案仍需处理。</p>']
    for record in records:
        localize_html(record)
        parts.append('<article><h2>第' + str(record.get('question_no', '?')) + '题 · ' + html_lib.escape(record.get('benchmark_id', record['id'])) + '</h2>')
        if record.get('original_screenshot'):
            parts.append('<h3>原网页题目截图（核对基准）</h3><img style="display:block;width:100%;height:auto" src="' + html_lib.escape(record['original_screenshot'], quote=True) + '"><details><summary>查看结构化图文</summary>')
        parts.append(safe_fragment(record['stem_html_local']))
        for label, fragment in record['options_html_local'].items():
            parts.append('<div class="option"><b>' + html_lib.escape(label) + '.</b> ' + safe_fragment(fragment) + '</div>')
        if record.get('original_screenshot'):
            parts.append('</details>')
        parts.append('<p>答案：' + html_lib.escape(','.join(record['answer']) or '未获取') + '</p><p class="status">' + html_lib.escape('；'.join({'login_required_for_answer':'未登录，答案不可见','missing_or_invalid_answer':'答案未获取或格式待核对','missing_image':'图片下载失败','offline_images_not_downloaded':'离线预览，图片尚未下载','single_choice_answer_count':'单选答案数量异常','detail_answer_unavailable':'详情页未取得答案（权限或页面结构需检查）','original_image_load_not_confirmed':'截图时图片加载状态待核对','conflicting_source_answers':'来源答案冲突，需人工核验'}.get(x,x) for x in record['quality_issues'])) + '</p></article>')
    parts.append('</html>')
    (root / name).write_text(''.join(parts), encoding='utf-8')


def assign_question_numbers(existing):
    used = set()
    highest = max((r.get('question_no', 0) for r in existing.values() if isinstance(r.get('question_no'), int)), default=0)
    for record in existing.values():
        number = record.get('question_no')
        if not isinstance(number, int) or number < 1 or number in used:
            highest += 1
            number = highest
        record['question_no'] = number
        record['benchmark_id'] = ('PHY' if record['subject'] == 'physics' else 'CHE') + f'_{number:06d}'
        used.add(number)


def asset_filename(record, item, extension):
    number = record['question_no']
    position = item['position'].replace(':', '_')
    role = 'formula' if item.get('mathml') else 'image'
    return f'images/{number:06d}/{position}_{role}_{item["index"]:02d}{extension}'


def normalize_asset_names(record, root):
    """旧数据按已有题号迁移，复制资源后重建HTML引用，不改变原站ID。"""
    for item in record.get('images', []):
        item['image_id'] = f'{record["benchmark_id"]}:{item["position"]}:{item["index"]}'
        old = item.get('path')
        if old and (root / old).is_file():
            target = asset_filename(record, item, Path(old).suffix)
            (root / target).parent.mkdir(parents=True, exist_ok=True)
            if old != target:
                shutil.copy2(root / old, root / target)
            item['path'] = target
    old = record.get('original_screenshot')
    if old and (root / old).is_file():
        target = f'screenshots/{record["question_no"]:06d}.png'
        (root / target).parent.mkdir(parents=True, exist_ok=True)
        if old != target:
            shutil.copy2(root / old, root / target)
        record['original_screenshot'] = target
    record['image_paths'] = {}
    for item in record.get('images', []):
        if item.get('path'):
            record['image_paths'].setdefault(item['position'], []).append(item['path'])
    localize_html(record)


def pretty_questions(records):
    # 标准JSON数组，每题之间空一行，所有字段和嵌套数据按层级换行。
    blocks = [json.dumps(r, ensure_ascii=False, indent=2) for r in records]
    return '[\n' + ',\n\n'.join('\n'.join('  ' + line for line in block.splitlines()) for block in blocks) + '\n]\n' if blocks else '[]\n'


def download_images(record, context, root, referer):
    for item in record['images']:
        try:
            ext = '.svg' if item['mathml'] else ''
            if ext:
                # 原站公式URL内已含完整MathML，直接保存无需请求公式服务。
                mathml = item['mathml']
                # 使用MathML文件而非伪装SVG；下方改写为内联MathML。
                filename = asset_filename(record, item, '.mathml')
                (root / filename).parent.mkdir(parents=True, exist_ok=True)
                (root / filename).write_text(mathml, encoding='utf-8')
                item['path'] = filename
                continue
            response = context.request.get(item['url'], headers={'Referer': referer}, timeout=20000)
            mime = response.headers.get('content-type', '').split(';')[0]
            if not response.ok or not mime.startswith('image/'):
                raise ValueError('图片请求失败或返回非图片')
            ext = {'image/png': '.png', 'image/jpeg': '.jpg', 'image/svg+xml': '.svg', 'image/webp': '.webp', 'image/gif': '.gif'}.get(mime, '.img')
            filename = asset_filename(record, item, ext)
            (root / filename).parent.mkdir(parents=True, exist_ok=True)
            if not (root / filename).exists():
                (root / filename).write_bytes(response.body())
            item['path'] = filename
        except Exception as exc:
            item['error'] = str(exc)
            record['quality_issues'].append('missing_image')
    record['quality_issues'] = sorted(set(record['quality_issues']))
    record['review_status'] = 'needs_fix' if record['quality_issues'] else 'pending_review'
    localize_html(record)


def save_records(existing, output, root):
    assign_question_numbers(existing)
    for record in existing.values():
        normalize_asset_names(record, root)
    records = sorted(existing.values(), key=lambda r: r['question_no'])
    temporary = output.with_suffix('.tmp')
    temporary.write_text(pretty_questions(records), encoding='utf-8')
    temporary.replace(output)
    write_preview(records, root)
    # 简洁数据与调试记录分开，图文HTML仍保留必要的公式及图片位置。
    fields = ('question_no','benchmark_id','id','subject','question_type','stem','options','stem_html_local','options_html_local','answer','explanation','knowledge_tags','source_url','paper_title','review_status','quality_issues','original_screenshot','answer_evidence','image_paths','images')
    cleaned = [{k:r.get(k) for k in fields} for r in records]
    result = root / 'questions.json'
    staging = result.with_suffix('.tmp')
    staging.write_text(pretty_questions(cleaned), encoding='utf-8')
    staging.replace(result)
    summary = {'total':len(cleaned), 'with_answer':sum(bool(r['answer']) for r in cleaned), 'pending_review':sum(r['review_status']=='pending_review' for r in cleaned), 'needs_fix':sum(r['review_status']=='needs_fix' for r in cleaned), 'approved':sum(r['review_status']=='approved' for r in cleaned)}
    (root / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2),encoding='utf-8')
    (root / '本次尚未抓取.txt').unlink(missing_ok=True)


def wait_for_records(page, subject, seen_pages, timeout=25):
    """等待可解析的新题目列表，不把一次空结果立刻认定为末页。"""
    deadline = time.monotonic() + timeout
    while True:
        html = page.content()
        records = parse_html(html, page.url, subject)
        signature = tuple(r['id'] for r in records)
        if records and signature not in seen_pages:
            return html, records
        if time.monotonic() >= deadline:
            return html, records
        page.wait_for_timeout(1000)


def detail_answer(html):
    info = extract_detail_answer(html)
    return info['answer'], info['raw']


def repair_saved_answers(existing, root, details_dir):
    repaired = 0
    statuses = Counter()
    # 覆盖结果前保留恢复点；只备份数据文件，不复制登录信息。
    backup = root / 'backups' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    backup.mkdir(parents=True, exist_ok=True)
    for name in ('candidates.json', 'questions.json', 'summary.json', 'preview.html'):
        source = root / name
        if source.exists():
            shutil.copy2(source, backup / name)
    for record in existing.values():
        detail = details_dir / (record['id'] + '.html')
        if not detail.is_file():
            statuses['no_saved_detail'] += 1
            continue
        destination = root / 'raw_details' / detail.name
        if detail.resolve() != destination.resolve():
            shutil.copy2(detail, destination)
        had_answer = bool(record.get('answer'))
        ok = apply_detail_answer(record, destination.read_text(encoding='utf-8'), str(destination.relative_to(root)))
        repaired += int(ok and not had_answer)
        statuses[record['answer_evidence']['status']] += 1
    save_records(existing, root / 'candidates.json', root)
    report = {'total': len(existing), 'new_answers': repaired,
              'with_answer': sum(bool(r.get('answer')) for r in existing.values()),
              'statuses': dict(statuses)}
    (root / 'answer_repair_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'已从保存详情页补回{repaired}题答案；累计有答案{report["with_answer"]}/{len(existing)}题。')
    print(f'结果预览：{root / "preview.html"}；旧结果备份：{backup}')
    return report


def next_by_click(page, subject, signature, interval):
    """使用网站实际点击行为，避免goto链接落入不同的服务端模板/回到首页。"""
    target = next_page_url(page.content(), page.url)
    if not target:
        return False
    link = page.locator('.pagenum a').filter(has_text=re.compile(r'^下一页$')).first
    if not link.count():
        return False
    time.sleep(interval)
    link.scroll_into_view_if_needed()
    link.click(timeout=20000)
    html, records = wait_for_records(page, subject, {signature}, timeout=30)
    if records and tuple(r['id'] for r in records) != signature:
        return True
    # 保留可诊断状态，绝不把首页重置当成翻页成功。
    return False


def capture_original(page, record, root):
    for box in page.locator(QUESTION).all():
        title = box.locator('.q-tit').first
        qid = title.get_attribute('data-qid') if title.count() else None
        hrefs = box.locator('a[href*="/question/detail/"]')
        href = hrefs.first.get_attribute('href') if hrefs.count() else ''
        if qid == record['source_question_id'] or (href and re.search(r'/question/detail/' + re.escape(record['source_question_id']) + r'(?:[?/#]|$)', href)):
            fragment = box.locator('.q-mc').first
            fragment.scroll_into_view_if_needed()
            # 等待该题图片加载完成，截图保留原网页位置与选项顺序。
            try:
                fragment.locator('img').first.wait_for(state='visible', timeout=3000) if fragment.locator('img').count() else None
                page.wait_for_function("() => [...document.querySelectorAll('.question-block .q-mc img')].every(i => i.complete)", timeout=8000)
            except Exception:
                record['quality_issues'].append('original_image_load_not_confirmed')
            filename = f'screenshots/{record["question_no"]:06d}.png'
            fragment.screenshot(path=str(root / filename), timeout=20000)
            record['original_screenshot'] = filename
            return
    record['quality_issues'].append('original_screenshot_not_found')


def ensure_logged_in(page):
    """用户完成正常登录后重载当前页面，避免把按回车误当成登录成功。"""
    while login_status(page.content()) is False:
        page.bring_to_front()
        print('检测到当前程序浏览器尚未登录。请点击该浏览器网页右上角“登录”，完成正常登录。')
        choice = input('完成登录后按回车检查；输入 q 停止：').strip().lower()
        if choice == 'q':
            return False
        page.reload(wait_until='domcontentloaded', timeout=45000)
        page.wait_for_timeout(1000)
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', default=DEFAULT_URL)
    parser.add_argument('--html', help='离线解析已保存网页')
    parser.add_argument('--subject', choices=['physics', 'chemistry'], default='physics')
    parser.add_argument('--output', default='data_21_physics')
    parser.add_argument('--pages', type=int, default=1, help='连续采集页数，首次准备好页面后自动翻页')
    parser.add_argument('--repair-answers', action='store_true', help='用已保存的详情页补答案，不启动浏览器')
    parser.add_argument('--details-dir', help='已保存详情页目录，默认当前输出目录/raw_details')
    parser.add_argument('--skip-details', action='store_true', help='不尝试访问详情页补答案')
    parser.add_argument('--interval', type=float, default=3, help='翻页前间隔秒数')
    args = parser.parse_args()
    if args.pages < 1 or args.interval < 1:
        parser.error('pages至少1，interval至少1秒')
    root = Path(__file__).resolve().parent / args.output
    for folder in ('raw', 'images', 'screenshots', 'raw_details'):
        (root / folder).mkdir(parents=True, exist_ok=True)
    output = root / 'candidates.json'
    existing = {}
    if output.exists():
        existing = {r['id']: r for r in json.loads(output.read_text(encoding='utf-8'))}
    assign_question_numbers(existing)
    if args.repair_answers:
        if not existing:
            raise SystemExit('当前输出目录没有候选题，请检查--output。')
        details_dir = (Path(__file__).resolve().parent / args.details_dir).resolve() if args.details_dir else root / 'raw_details'
        repair_saved_answers(existing, root, details_dir)
        return
    if args.html:
        html_path = Path(args.html).resolve()
        records = parse_html(html_path.read_text(encoding='utf-8'), args.url, args.subject)
        assign_question_numbers({r['id']: r for r in records})
        for record in records:
            record['raw_path'] = str(html_path)
            if record['images']:
                record['quality_issues'].append('offline_images_not_downloaded')
                record['review_status'] = 'needs_fix'
        result = root / 'offline_candidates.json'
        write_preview(records, root, 'offline_preview.html')
        result.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'离线提取 {len(records)} 题。图片仅引用原地址；预览：{root / "offline_preview.html"}')
        return
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(str(root / 'browser_profile'), headless=False)
        page = context.pages[0] if context.pages else context.new_page()
        visited_urls, seen_pages = set(), set()
        detail_page = context.new_page() if not args.skip_details else None
        access_retry_offered = False
        try:
            page.goto(args.url, wait_until='domcontentloaded', timeout=60000)
            page.bring_to_front()
            print('请正常登录并选择高中单选/多选列表。程序会访问详情页，读取标准答案，无需逐题手动展开。')
            input('准备好后按回车开始连续采集；以后无需逐页确认：')
            if not args.skip_details and not ensure_logged_in(page):
                print('尚未开始新一轮采集。')
                return
            for number in range(1, args.pages + 1):
                try:
                    page.locator(QUESTION).first.wait_for(state='attached', timeout=30000)
                except Exception:
                    (root / 'raw' / 'unmatched.html').write_text(page.content(), encoding='utf-8')
                    print('当前不是可识别的题目列表，已保存unmatched.html，停止。')
                    break
                # 触发懒加载；等待正常页面内容更新。
                page.locator('.pagenum').first.scroll_into_view_if_needed(timeout=10000) if page.locator('.pagenum').count() else None
                page.wait_for_timeout(800)
                html, records = wait_for_records(page, args.subject, seen_pages)
                url = page.url
                raw_path = root / 'raw' / (sha(html) + '.html')
                raw_path.write_text(html, encoding='utf-8')
                signature = tuple(r['id'] for r in records)
                if not records or signature in seen_pages:
                    block_count = len(BeautifulSoup(html, 'html.parser').select(QUESTION))
                    print(f'等待25秒后仍未匹配新选择题，停止。本页题目容器{block_count}个，匹配选择题{len(records)}道；网页已保存：{raw_path}')
                    break
                seen_pages.add(signature)
                visited_urls.add(url)
                stop_for_access = False
                for record in records:
                    old = existing.get(record['id'])
                    if old and old.get('answer') and not record.get('answer'):
                        # 列表为空不能抹掉已核验详情答案；同步本页统计。
                        record.clear()
                        record.update(old)
                        continue
                    record['question_no'] = old['question_no'] if old and old.get('question_no') else max((r.get('question_no', 0) for r in existing.values()), default=0) + 1
                    record['benchmark_id'] = ('PHY' if record['subject'] == 'physics' else 'CHE') + f'_{record["question_no"]:06d}'
                    record['raw_path'] = str(raw_path.relative_to(root))
                    download_images(record, context, root, url)
                    try:
                        capture_original(page, record, root)
                    except Exception as exc:
                        record['quality_issues'].append('original_screenshot_failed')
                        record['screenshot_error'] = str(exc)
                    if not record['answer'] and detail_page is not None:
                        try:
                            time.sleep(args.interval)
                            detail_page.goto(record['source_url'], wait_until='domcontentloaded', timeout=45000)
                            detail_page.wait_for_timeout(1200)
                            detail_html = detail_page.content()
                            (root / 'raw_details' / (record['id'] + '.html')).write_text(detail_html, encoding='utf-8')
                            evidence_path = 'raw_details/' + record['id'] + '.html'
                            ok = apply_detail_answer(record, detail_html, evidence_path)
                            if not ok and record['answer_fetch_status'] in ('answer_access_unavailable','login_required_for_answer'):
                                if not access_retry_offered:
                                    access_retry_offered = True
                                    detail_page.bring_to_front()
                                    if record['answer_fetch_status'] == 'login_required_for_answer':
                                        print('详情页确认尚未登录。请在当前程序浏览器中完成正常登录。')
                                    else:
                                        print('网站没有授予该题答案访问；请检查网页权限提示，程序不会绕过权限。')
                                    choice = input('完成登录后按回车重试（r也可以）；输入 q 保存并停止：').strip().lower()
                                    if choice != 'q':
                                        detail_page.reload(wait_until='domcontentloaded', timeout=45000)
                                        detail_page.wait_for_timeout(1200)
                                        detail_html = detail_page.content()
                                        (root / evidence_path).write_text(detail_html, encoding='utf-8')
                                        ok = apply_detail_answer(record, detail_html, evidence_path)
                                        page.bring_to_front()
                                stop_for_access = not ok
                            if not ok:
                                print(f'  {record["id"]}答案未获取：{record["answer_fetch_status"]}')
                        except Exception as exc:
                            record['detail_error'] = str(exc)
                            record['quality_issues'].append('detail_answer_unavailable')
                    record['quality_issues'] = sorted(set(record['quality_issues']))
                    record['review_status'] = 'needs_fix' if record['quality_issues'] else 'pending_review'
                    existing[record['id']] = record
                    if stop_for_access:
                        break
                save_records(existing, output, root)
                print(f'第{number}页：{len(records)}题；累计{len(existing)}题；本页有答案{sum(bool(r["answer"]) for r in records)}题。预览：{root / "preview.html"}')
                if stop_for_access:
                    print('当前登录或权限尚不能获取答案，已保存本次记录，暂停批量采集。')
                    break
                # 答案为空也继续抓（先凑数量，答案后面再补）
                # if detail_page is not None and not any(r['answer'] for r in records):
                #     print('本页详情访问后答案仍为0，已保存证据，暂停扩大采集；检查登录、访问状态及raw_details。')
                #     break
                target = next_page_url(html, url)
                if number == args.pages or not target or target in visited_urls:
                    break
                print('点击网站下一页，等待新的题目编号……')
                if not next_by_click(page, args.subject, signature, args.interval):
                    (root / 'raw' / 'pagination_failed.html').write_text(page.content(), encoding='utf-8')
                    print('网站点击翻页后未返回新题，已保存pagination_failed.html；本次停止，不重复计数。')
                    break
        except KeyboardInterrupt:
            print('已停止，已完成页面的数据均已保存。')
        except Exception as exc:
            (root / 'raw' / 'error_page.html').write_text(page.content(), encoding='utf-8')
            print(f'连续采集停止：{exc}。已完成页面仍保留，当前页已保存error_page.html。')
        finally:
            context.close()


if __name__ == '__main__':
    main()
