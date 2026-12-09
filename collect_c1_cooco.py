# -*- coding: utf-8 -*-
"""
化学 C1 题目收集脚本 —— 可圈可点（gzhx.cooco.net.cn）
==================================================
任务分工（童言分配）：
  C1：物质结构与周期律 100 题；无机性质及反应 140 题；化学计量 100 题
  主站：可圈可点；备用：二一组卷网
  范围：单选题（type=1）和多选题（type=12），要带答案和解析

原理（2026-10-19 实测）：
  列表页 URL: http://gzhx.cooco.net.cn/lesson_kn/gzhx/?zsdid=<知识点id>&type=<题型>&page=<页码>
  服务端直接渲染：题干 + 选项 + 【答案】 + 【详解】，免登录
  每块题目: <div class="subjectGroup ..." data-id="题目ID" data-tname="选择题">
  公式为 .wmf 图片（service.cooco.net.cn），脚本会一并下载到本地

输出（与 21 世纪爬虫的交付格式对齐）：
  data_cooco_chem/questions.json  —— UTF-8 JSON 数组，每题一个对象
  data_cooco_chem/images/<题号>/  —— 题干/选项/解析中的图片
  控制台每页打印进度，可直接截图发群里汇报"已收集 N 题"

用法：
  python collect_c1_cooco.py                # 正式跑，按三个模块配额收满
  python collect_c1_cooco.py --test         # 试跑：每个模块只收 3 题，验证脚本
  python collect_c1_cooco.py --workers 1 --interval 2.5   # 更慢更稳
"""

import argparse
import json
import random
import re
import time
from pathlib import Path

import urllib.request

BASE = 'http://gzhx.cooco.net.cn'
OUT_DIR = Path('data_cooco_chem')
IMG_DIR = OUT_DIR / 'images'

HEADERS = {
    'User-Agent': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                   'Chrome/122.0 Safari/537.36'),
    'Referer': 'http://gzhx.cooco.net.cn/lesson_kn/gzhx/',
}

# ---------------- C1 三个模块的知识点（zsdid 已实测） ----------------
# 每行: (知识点ID, 知识点名称)
MODULES = {
    '物质结构与周期律': {
        'quota': 165,
        'nodes': [
            (412, '原子结构'), (413, '元素周期律'), (414, '元素周期表'),
            (415, '化学键'), (416, '非极性分子和极性分子'),
            (20002, '元素周期律、元素周期表的推断'),
        ],
    },
    '无机性质及反应': {
        'quota': 240,
        'nodes': [
            (401, '氧化还原反应'), (402, '离子反应'),
            (21014, '化学物质的分类方法'), (21015, '分散系'),
            (409, '氯气'), (410, '卤族元素'), (20003, '溴、碘及其化合物'),
            (20004, '氯及其化合物'),
            (418, '二氧化硫'), (419, '硫酸'), (20020, '硫酸盐'),
            (20022, '硫'), (20023, '含硫化合物之间的转化'),
            (423, '氮和磷'), (424, '氨 铵盐'), (425, '硝酸'), (20031, '氮的氧化物'),
            (403, '钠'), (404, '钠的化合物'), (20029, '碳酸钠'), (20028, '碳酸氢钠'),
            (436, '镁和铝'), (437, '铁和铁的化合物'), (20005, '铜及其化合物'),
            (438, '金属的冶炼'), (21024, '金属与强氧化性酸反应'),
        ],
    },
    '化学计量': {
        'quota': 165,
        'nodes': [
            (406, '物质的量'), (407, '气体摩尔体积'), (408, '物质的量浓度'),
            (20016, '摩尔质量'), (20017, '阿伏加德罗常数'),
            (411, '物质的量应用于化学方程式的计算'), (21043, '一定物质的量浓度溶液的配制'),
        ],
    },
}

# 题型：1=单选（网站叫"选择题"），12=多选（网站叫"多项选择"）
QTYPE_URL = {1: '单选题', 12: '多选题'}

TAG_RE = re.compile(r'<[^>]+>')
IMG_RE = re.compile(r'<img[^>]+src="([^"]+)"[^>]*>')
WS_RE = re.compile(r'[ \t\r\f\v]+')


def fetch(url, timeout=30, retry=3):
    """带重试的 GET。连续失败时退避等待，避免被站点限流。"""
    last = None
    for i in range(retry):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode('utf-8', errors='ignore')
        except Exception as e:            # 网络抖动/限流：等待后重试
            last = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f'请求失败 {url}: {last}')


def html_to_text(html):
    """HTML -> 纯文本；图片替换为 [图N] 占位，公式图也能对上号。"""
    def sub_img(m):
        global _img_counter            # noqa: F824
        _img_counter += 1
        return f'[图{_img_counter}]'
    # 图片先占位，避免被去标签吞掉
    global _img_counter                # noqa: F824
    _img_counter = 0
    html = IMG_RE.sub(sub_img, html)
    html = re.sub(r'<(script|style).*?</\1>', ' ', html, flags=re.S)
    text = TAG_RE.sub(' ', html)
    text = text.replace('&nbsp;', ' ').replace('&amp;', '&')
    text = text.replace('&lt;', '<').replace('&gt;', '>').replace('&quot;', '"')
    # 压缩空白（保留换行前的结构感）
    lines = [WS_RE.sub(' ', ln).strip() for ln in text.split('\n')]
    text = ' '.join(ln for ln in lines if ln)
    return text


def parse_block(chunk, qtype):
    """解析一个 subjectGroup 题目块 -> dict（失败返回 None）"""
    # 一块里含多个【答案】 => 大题带多个小问的组合题，结构复杂，直接跳过
    if chunk.count('answerTit') > 1:
        return None
    head = chunk[:600]
    m_id = re.search(r'data-id="(\d+)"', head)
    m_tn = re.search(r'data-tname="([^"]*)"', head)
    if not m_id or not m_tn:
        return None
    qid = m_id.group(1)
    tname = m_tn.group(1)

    # 难度：数 "icon_star active" 个数（1~5 星）
    stars = len(re.findall(r'icon_star active', chunk[:2500]))

    # 使用次数 / 更新时间
    m_use = re.search(r'使用次数：\s*(?:<[^>]+>\s*)*(\d+)', chunk)
    m_time = re.search(r'更新时间：\s*([0-9\-]+)', chunk)

    # 题干+选项：.ct 块（<div 和 class 之间可能有换行，用 \s+ 兼容）
    m_ct = re.search(r'<div\s+class="ct[^"]*"[^>]*>(.*?)<div\s+class="subjectAction',
                     chunk, flags=re.S)
    ct_html = m_ct.group(1) if m_ct else ''
    # 答案+解析：.answer 块
    m_ans = re.search(r'<div\s+class="answerCt">(.*?)$', chunk, flags=re.S)
    ans_html = m_ans.group(1) if m_ans else ''

    stem_html = ct_html
    stem_text = html_to_text(ct_html)

    # 选项切分：按 "A．/A. /A、" 等标记（文本里标记一般是纯文字，公式是图）
    options = {}
    opt_positions = [(m.group(1), m.start()) for m in
                     re.finditer(r'(?<![A-Za-z])([A-D])\s*[．.、]\s*', stem_text)]
    if opt_positions:
        stem_main = stem_text[:opt_positions[0][1]].strip()
        for idx, (letter, start) in enumerate(opt_positions):
            end = opt_positions[idx + 1][1] if idx + 1 < len(opt_positions) else len(stem_text)
            options[letter] = stem_text[start:end].strip()
    else:
        stem_main = stem_text.strip()
    # 去掉题干开头的题号（如 "1." "12."）
    stem_main = re.sub(r'^\d{1,3}\s*[.、．]\s*', '', stem_main)

    # 答案与解析：answerCt 内容 = "答案字母...【详解】解析正文"
    # （【答案】四个字在 answerTit 里，不在 answerCt 内）
    ans_text = html_to_text(ans_html)
    answer, analysis = '', ''
    m_d = re.search(r'【详解】', ans_text)
    if m_d:
        head = ans_text[:m_d.start()]
        answer = ''.join(re.findall(r'[A-D]', head))   # 多选题会是 AD 这类
        analysis = ans_text[m_d.end():].strip()
    else:
        # 没有详解时，答案段就是全部文本
        letters = re.findall(r'[A-D]', ans_text[:40])
        answer = ''.join(letters)
    # 去掉页面尾部的会员广告等杂质
    for junk in ['单日会员可无限次解锁答案', 'VIP会员权益', '立即开通', '试题复制',
                 '试题下载', '试卷库', '知识点选题', '举一反三', '热门资讯',
                 '拍照搜答案', '微信扫码']:
        pos = analysis.find(junk)
        if pos != -1:
            analysis = analysis[:pos]
    analysis = analysis.strip(' =　 ')

    return {
        'cooco_id': qid,
        'tname': tname,
        'qtype': QTYPE_URL[qtype],
        'stars': stars,
        'use_count': int(m_use.group(1)) if m_use else None,
        'update_time': m_time.group(1) if m_time else '',
        'detail_url': f'{BASE}/testdetail/{qid}/',
        'stem': stem_main,
        'stem_html': stem_html,
        'options': options,
        'answer': answer,
        'analysis': analysis,
        'images': [],           # 稍后下载图片时填充
    }


def download_images(record, benchmark_id):
    """下载题干/解析里的全部图片到 images/<benchmark_id>/，并把 HTML 里的
    src 改写为本地相对路径，交付时连同 images 一起拷走即可。"""
    folder = IMG_DIR / benchmark_id
    folder.mkdir(parents=True, exist_ok=True)
    seen = {}

    def grab(html):
        def repl(m):
            src = m.group(1)
            if src in seen:
                local = seen[src]
            else:
                try:
                    req = urllib.request.Request(src, headers=HEADERS)
                    with urllib.request.urlopen(req, timeout=30) as resp:
                        data = resp.read()
                    # 服务器对 .wmf 地址实际返回的多为 PNG/JPEG，按真实内容定扩展名
                    if data[:8] == b'\x89PNG\r\n\x1a\n':
                        ext = '.png'
                    elif data[:2] == b'\xff\xd8':
                        ext = '.jpg'
                    elif data[:3] == b'GIF':
                        ext = '.gif'
                    else:
                        ext = Path(src.split('?')[0]).suffix or '.img'
                    fname = f'img_{len(seen) + 1:02d}{ext}'
                    dest = folder / fname
                    with open(dest, 'wb') as f:
                        f.write(data)
                    local = f'images/{benchmark_id}/{fname}'
                    seen[src] = local
                    record['images'].append(
                        {'src': src, 'path': local})
                    time.sleep(random.uniform(0.4, 0.9))   # 图片请求也限速
                except Exception:
                    return m.group(0)          # 下载失败保留原地址
            return m.group(0).replace(src, local)
        return IMG_RE.sub(repl, html)

    record['stem_html'] = grab(record['stem_html'])
    # 解析部分不保留 HTML，文本里的 [图N] 已够定位


def collect(module_name, module, got_ids, questions, args, start_no):
    """按配额收集一个模块：知识点轮询 + 单选约80% / 多选约20%。

    轮询方式保证每个知识点都能被覆盖，而不是被第一个知识点吃满配额。
    返回本模块新收题数。
    """
    quota = module['quota'] if not args.test else 3
    n_multi_target = 0 if args.test else max(4, quota // 5)   # 多选配额（约20%）
    n_single_target = quota - n_multi_target
    count = 0

    def grab_page(zsdid, kname, qtype, page):
        """抓一页并入库，返回 (本页新收题数, 总页数)。"""
        nonlocal count
        url = (f'{BASE}/lesson_kn/gzhx/?zsdid={zsdid}'
               f'&type={qtype}&page={page}')
        try:
            html = fetch(url)
        except RuntimeError as e:
            print(f'  [跳过] {e}')
            return 0, 1
        m_tot = re.search(r'data-total="(\d+)"', html)
        total_pages = int(m_tot.group(1)) if m_tot else 1
        chunks = re.split(r'<div class="subjectGroup', html)[1:]
        if not chunks:
            return 0, total_pages
        new_in_page = 0
        for chunk in chunks:
            rec = parse_block(chunk, qtype)
            if not rec or rec['cooco_id'] in got_ids:
                continue
            if not rec['answer'] or not rec['analysis']:
                # 无答案或无【详解】解析的跳过（群里要求过滤无解析试题）
                continue
            got_ids.add(rec['cooco_id'])
            start_no[0] += 1
            no = start_no[0]
            rec['question_no'] = no
            rec['benchmark_id'] = f'CHEM_{no:06d}'
            rec['module'] = module_name
            rec['knowledge'] = kname
            rec['zsdid'] = zsdid
            rec['source'] = '可圈可点'
            rec['review_status'] = 'pending'
            if not args.no_img:
                download_images(rec, rec['benchmark_id'])
            questions.append(rec)
            count += 1
            new_in_page += 1
            if count >= quota:
                break
        print(f'  [{module_name}] {kname} '
              f'{"单选" if qtype == 1 else "多选"} 第{page}页 '
              f'+{new_in_page}题，模块累计 {count}/{quota}')
        save(questions)
        return new_in_page, total_pages

    # 阶段一：单选（知识点轮询，每轮每个知识点抓一页）
    single_count = 0
    pages = {z: 1 for z, _ in module['nodes']}
    exhausted = set()
    while single_count < n_single_target and len(exhausted) < len(module['nodes']):
        for zsdid, kname in module['nodes']:
            if single_count >= n_single_target or count >= quota:
                break
            if zsdid in exhausted:
                continue
            added, total_pages = grab_page(zsdid, kname, 1, pages[zsdid])
            single_count += added
            if pages[zsdid] >= total_pages or added == 0:
                exhausted.add(zsdid)
            else:
                pages[zsdid] += 1
            time.sleep(random.uniform(args.interval, args.interval * 1.6))

    # 阶段二：多选（同样轮询；部分知识点可能没有多选题，抓完自动跳过）
    multi_count = 0
    if n_multi_target > 0 and count < quota:
        pages = {z: 1 for z, _ in module['nodes']}
        exhausted = set()
        while multi_count < n_multi_target and count < quota \
                and len(exhausted) < len(module['nodes']):
            for zsdid, kname in module['nodes']:
                if multi_count >= n_multi_target or count >= quota:
                    break
                if zsdid in exhausted:
                    continue
                added, total_pages = grab_page(zsdid, kname, 12, pages[zsdid])
                multi_count += added
                if pages[zsdid] >= total_pages or added == 0:
                    exhausted.add(zsdid)
                else:
                    pages[zsdid] += 1
                time.sleep(random.uniform(args.interval, args.interval * 1.6))
        # 多选不够时，用单选补齐
        if count < quota:
            pages2 = pages
            exhausted2 = set()
            while count < quota and len(exhausted2) < len(module['nodes']):
                for zsdid, kname in module['nodes']:
                    if count >= quota:
                        break
                    if zsdid in exhausted2:
                        continue
                    added, total_pages = grab_page(zsdid, kname, 1, pages2[zsdid])
                    if pages2[zsdid] >= total_pages or added == 0:
                        exhausted2.add(zsdid)
                    else:
                        pages2[zsdid] += 1
                    time.sleep(random.uniform(args.interval, args.interval * 1.6))
    return count


def save(questions):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUT_DIR / 'questions.json', 'w', encoding='utf-8') as f:
        json.dump(questions, f, ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--test', action='store_true', help='试跑：每模块只收3题')
    ap.add_argument('--interval', type=float, default=2.0, help='页面请求间隔秒')
    ap.add_argument('--no-img', action='store_true', help='不下载图片（快速验证用）')
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # 续采：读取已有结果，按 cooco_id 去重，题号接着排
    questions, got_ids, start_no = [], set(), [0]
    qfile = OUT_DIR / 'questions.json'
    if qfile.exists():
        questions = json.loads(qfile.read_text(encoding='utf-8'))
        got_ids = {q['cooco_id'] for q in questions}
        start_no[0] = max((q['question_no'] for q in questions), default=0)
        print(f'续采：已有 {len(questions)} 题，从 CHEM_{start_no[0]+1:06d} 继续')

    for module_name, module in MODULES.items():
        already = sum(1 for q in questions if q['module'] == module_name)
        if already >= module['quota']:
            print(f'[{module_name}] 已达标 {already} 题，跳过')
            continue
        print(f'== 开始收集：{module_name}（目标 {module["quota"]} 题）==')
        collect(module_name, module, got_ids, questions, args, start_no)
        n = sum(1 for q in questions if q['module'] == module_name)
        print(f'[{module_name}] 完成，当前 {n} 题')

    save(questions)
    print(f'\n全部完成：共 {len(questions)} 题')
    print(f'结果目录：{OUT_DIR.resolve()}')
    print('汇报口径（发群里）：已收集 {} 题（其中单选 {}、多选 {}）'.format(
        len(questions),
        sum(1 for q in questions if q['qtype'] == '单选题'),
        sum(1 for q in questions if q['qtype'] == '多选题')))


if __name__ == '__main__':
    main()
