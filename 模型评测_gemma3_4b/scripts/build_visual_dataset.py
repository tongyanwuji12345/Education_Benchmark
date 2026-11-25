# -*- coding: utf-8 -*-
"""
图文题集规整脚本。
流程：读物理/化学解压包 -> 清洗选项与答案 -> 校验位图本地存在 -> 各学科随机抽 100 道。
口径：
- 只收选择题；答案字母必须落在选项键内；至少 1 张真实存在的位图才纳入。
- 公式 mathml 不喂图；答案解析里的“解析图”不喂。
- 固定随机种子，保证抽样可复现。
输出：
- dataset_visual.json  抽中的图文评测题集（对齐纯文本字段，另加 image_paths/image_positions）
- visual_pool.json     全部可纳入题池（备查）
"""
import json
import os
import re
import random

from PIL import Image

PHY_ROOT = r"D:\题库_图文\物理"
CHEM_ROOT = r"D:\题库_图文\化学\化学题库1567题"
OUT_DIR = r"C:\Users\武悦楷卉\Doubao\chats\2026-10-12\new-chat\题库\评测"
SEED = 20261118
PER_SUBJECT = 100

# 化学视为选择题的题型中文取值
CHOICE_TYPES = {"单选题", "多选题", "多项选择", "选择题"}
# 位图扩展名（只收这些，mathml/gif 等不作为视觉位图）
IMG_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


def load_questions(root):
    with open(os.path.join(root, "questions.json"), encoding="utf-8") as f:
        return json.load(f)


def norm_options(options):
    """规范化选项：键大写、去空白，返回 {字母: 文本}；选项少于 2 个视为无效。"""
    if not isinstance(options, dict):
        return {}
    out = {}
    for k, v in options.items():
        letter = str(k).strip().upper()
        text = str(v).strip()
        if letter and text:
            out[letter] = text
    return out


def clean_answer(raw, opt_keys):
    """从答案里抓 A-F 字母，只保留选项里存在的，排序去重；返回列表。"""
    letters = sorted(set(re.findall(r"[A-F]", str(raw).upper())))
    letters = [a for a in letters if a in opt_keys]
    return letters


def resolve(root, rel):
    """相对路径拼到解压根目录。"""
    return os.path.join(root, str(rel).replace("/", os.sep))


def split_multi(raw):
    """拆分用 | 拼接的多图路径。"""
    if not raw:
        return []
    return [p.strip() for p in str(raw).split("|") if p.strip()]


def is_image_file(path):
    return os.path.splitext(path)[1].lower() in IMG_EXTS


def valid_image(path):
    """用 PIL 真实打开校验，剔除扩展名是 png 但实为 HTML 错误页的伪图片。"""
    try:
        with Image.open(path) as im:
            im.verify()
        return True
    except Exception:
        return False


def build_physics():
    """物理：images 数组里 kind=figure 才是位图，position 区分题干图/选项图。"""
    pool = []
    drop = {"no_options": 0, "no_answer": 0, "no_image": 0}
    for q in load_questions(PHY_ROOT):
        options = norm_options(q.get("options", {}))
        if len(options) < 2:
            drop["no_options"] += 1
            continue
        answer = clean_answer(q.get("answer", []), set(options.keys()))
        if not answer:
            drop["no_answer"] += 1
            continue

        img_paths, img_positions = [], []
        for im in q.get("images", []):
            if im.get("kind") != "figure":
                continue  # formula 是 mathml 公式，不作为位图喂模型
            rel = im.get("path", "")
            abs_path = resolve(PHY_ROOT, rel)
            if os.path.exists(abs_path) and is_image_file(abs_path) and valid_image(abs_path):
                img_paths.append(abs_path)
                img_positions.append(im.get("position", "stem"))
        if not img_paths:
            drop["no_image"] += 1
            continue

        qtype = q.get("question_type", "single_choice")
        pool.append({
            "id": q.get("id"),
            "subject": "physics",
            "question_type": qtype,
            "knowledge_tags": q.get("knowledge_tags", []) or [],
            "stem": str(q.get("stem", "")).strip(),
            "options": options,
            "answer": answer,
            "image_paths": img_paths,
            "image_positions": img_positions,
            "origin_type_raw": qtype,
            "source": {"url": q.get("source_url"), "paper": q.get("paper_title")},
        })
    return pool, drop


def build_chemistry():
    """化学：stemImage 题图 + extraImage 附图；analysis 解析图不读。"""
    pool = []
    drop = {"not_choice": 0, "no_options": 0, "no_answer": 0, "no_image": 0}
    for q in load_questions(CHEM_ROOT):
        raw_type = str(q.get("type", "")).strip()
        if raw_type not in CHOICE_TYPES:
            drop["not_choice"] += 1
            continue
        options = norm_options(q.get("options", {}))
        if len(options) < 2:
            drop["no_options"] += 1
            continue
        answer = clean_answer(q.get("answer", ""), set(options.keys()))
        if not answer:
            drop["no_answer"] += 1
            continue

        rels = split_multi(q.get("stemImage", "")) + split_multi(q.get("extraImage", ""))
        img_paths, img_positions = [], []
        for rel in rels:
            if "解析图" in rel:
                continue  # 答案解析配图，不喂模型
            abs_path = resolve(CHEM_ROOT, rel)
            if os.path.exists(abs_path) and is_image_file(abs_path) and valid_image(abs_path):
                img_paths.append(abs_path)
                img_positions.append("stem")
        if not img_paths:
            drop["no_image"] += 1
            continue

        qtype = "multiple_choice" if "多" in raw_type else "single_choice"
        knowledge = [x.strip() for x in str(q.get("knowledge", "")).split("；") if x.strip()]
        pool.append({
            "id": q.get("id"),
            "subject": "chemistry",
            "question_type": qtype,
            "knowledge_tags": knowledge,
            "stem": str(q.get("stem", "")).strip(),
            "options": options,
            "answer": answer,
            "image_paths": img_paths,
            "image_positions": img_positions,
            "origin_type_raw": raw_type,
            "source": {"site": q.get("site"), "paper": q.get("paper"), "url": q.get("url")},
        })
    return pool, drop


def main():
    phy_pool, phy_drop = build_physics()
    chem_pool, chem_drop = build_chemistry()

    rng = random.Random(SEED)
    phy_sample = phy_pool[:]
    chem_sample = chem_pool[:]
    rng.shuffle(phy_sample)
    rng.shuffle(chem_sample)
    phy_sample = phy_sample[:PER_SUBJECT]
    chem_sample = chem_sample[:PER_SUBJECT]

    dataset = phy_sample + chem_sample

    with open(os.path.join(OUT_DIR, "visual_pool.json"), "w", encoding="utf-8") as f:
        json.dump({"physics": phy_pool, "chemistry": chem_pool}, f, ensure_ascii=False, indent=2)
    with open(os.path.join(OUT_DIR, "dataset_visual.json"), "w", encoding="utf-8") as f:
        json.dump(dataset, f, ensure_ascii=False, indent=2)

    def summarize(pool, sample, name):
        multi = sum(1 for x in sample if x["question_type"] == "multiple_choice")
        imgs = sum(len(x["image_paths"]) for x in sample)
        print(f"{name}: 可纳入 {len(pool)}，抽中 {len(sample)}，其中多选 {multi}，位图 {imgs} 张")

    print("===== 规整结果 =====")
    summarize(phy_pool, phy_sample, "物理")
    summarize(chem_pool, chem_sample, "化学")
    print(f"合计抽中: {len(dataset)} 道")
    print(f"物理剔除: {phy_drop}")
    print(f"化学剔除: {chem_drop}")
    print(f"题集: {os.path.join(OUT_DIR, 'dataset_visual.json')}")


if __name__ == "__main__":
    main()
