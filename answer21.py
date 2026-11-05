"""读取二一组卷网正常授权详情页的标准答案，不执行网页脚本或推断答案。"""
import json
import re
from bs4 import BeautifulSoup


def normalize_answer(value):
    if not isinstance(value, str):
        return []
    value = re.sub(r'^\s*(?:【答案】|参考答案|正确答案|答案)\s*[:：]?\s*', '', value)
    value = value.strip().strip('【】[]（）()').strip()
    if not re.fullmatch(r'[A-Fa-f、，,;；\s]+', value):
        return []
    return sorted(set(re.findall('[A-F]', value.upper())))


def login_status(html):
    """仅返回登录布尔状态，不记录或输出账号/Cookie。None表示无法确认。"""
    soup = BeautifulSoup(html, 'html.parser')
    for script in soup.select('script:not([src])'):
        text = script.get_text()
        match = re.search(r'\b(?:var\s+)?User\s*=\s*(?=\{)', text)
        if match:
            try:
                user, _ = json.JSONDecoder().raw_decode(text[match.end():])
                if isinstance(user, dict) and 'uid' in user:
                    return bool(user['uid'])
            except (ValueError, TypeError):
                pass
    if soup.select_one('.q-nologin-tips'):
        return False
    return None


def detail_question(html):
    """仅解码详情页初始化的question JSON，忽略推荐题、注释和其他脚本。"""
    soup = BeautifulSoup(html, 'html.parser')
    for script in soup.select('script:not([src])'):
        text = script.get_text()
        start = re.search(r'new\s+Application\.QuestionDetailView\s*\(', text)
        if not start:
            continue
        # 不是正则匹配JSON大括号：raw_decode支持嵌套、转义和字符串中的括号。
        for match in re.finditer(r'\bquestion\s*:\s*(?=\{)', text[start.end():]):
            value = text[start.end() + match.end():]
            try:
                obj, _ = json.JSONDecoder().raw_decode(value)
            except (ValueError, TypeError):
                continue
            if isinstance(obj, dict) and 'question_id' in obj:
                return obj
    return None


def extract_detail_answer(html, expected_id=None):
    q = detail_question(html)
    if q is not None:
        qid = str(q.get('question_id', ''))
        result = {'answer': [], 'raw': '', 'status': 'missing_answer',
                  'method': 'detail_question.answer_text', 'question_id': qid}
        if expected_id is not None and qid != str(expected_id):
            result['status'] = 'question_id_mismatch'
            return result
        if q.get('access') is not True:
            result['status'] = 'login_required_for_answer' if login_status(html) is False else 'answer_access_unavailable'
            return result
        raw = q.get('answer_text')
        result['answer'] = normalize_answer(raw)
        result['raw'] = raw if isinstance(raw, str) else ''
        if result['answer']:
            result['status'] = 'ok'
        result['answer_image_url'] = q.get('answer') if isinstance(q.get('answer'), str) else ''
        return result
    # 兼容真正以文字呈现的答案，仅首道主题且已确认原题ID时使用。
    soup = BeautifulSoup(html, 'html.parser')
    scope = soup.select_one('.question-block')
    result = {'answer': [], 'raw': '', 'status': 'detail_template_unknown', 'method': 'visible_answer', 'question_id': None}
    if scope is None:
        return result
    title = scope.select_one('.q-tit[data-qid]')
    qid = title.get('data-qid') if title else None
    if expected_id is not None and str(qid) != str(expected_id):
        result['status'] = 'question_id_not_verified'
        return result
    if scope.select_one('.q-nologin-tips'):
        result['status'] = 'login_required_for_answer'
        return result
    result['question_id'] = qid
    for item in scope.select('.q-analyize-item'):
        label, body = item.select_one('.q-analyize-mt'), item.select_one('.q-analyize-mc')
        if label and body and label.get_text('', strip=True) in ('【答案】', '答案'):
            raw = body.get_text('', strip=True)
            result.update(answer=normalize_answer(raw), raw=raw, status='missing_answer')
            if result['answer']:
                result['status'] = 'ok'
            return result
    return result


def apply_detail_answer(record, html, evidence_path):
    info = extract_detail_answer(html, record.get('source_question_id'))
    q = detail_question(html)
    answer = info['answer']
    if q is not None and info['status'] == 'ok':
        expected_subject = {'physics': '6', 'chemistry': '7'}.get(record.get('subject'))
        if str(q.get('xd')) != '3' or str(q.get('chid')) != expected_subject:
            info['status'] = 'detail_subject_mismatch'
        if set(q.get('options', {})) != set(record['options']):
            info['status'] = 'detail_option_labels_mismatch'
    if info['status'] == 'ok' and (not set(answer).issubset(record['options']) or (record['question_type'] == 'single_choice' and len(answer) != 1)):
        info['status'] = 'detail_answer_invalid'
    record['answer_fetch_status'] = info['status']
    record['answer_evidence'] = {'path': evidence_path, 'question_id': info['question_id'],
                                 'method': info['method'], 'status': info['status']}
    if info['status'] == 'ok':
        if record.get('answer') and record['answer'] != answer:
            record['quality_issues'].append('conflicting_source_answers')
            record['answer_evidence']['status'] = 'answer_conflict'
            return False
        record['answer'], record['answer_raw'] = answer, info['raw']
        record['answer_image_url'] = info.get('answer_image_url', '')
        record['quality_issues'] = [x for x in record['quality_issues'] if x not in (
            'missing_or_invalid_answer', 'login_required_for_answer', 'detail_answer_unavailable')]
        record.pop('detail_error', None)
    elif not record.get('answer'):
        record['quality_issues'].append('detail_answer_unavailable')
    record['quality_issues'] = sorted(set(record['quality_issues']))
    record['review_status'] = 'needs_fix' if record['quality_issues'] else 'pending_review'
    return info['status'] == 'ok'
