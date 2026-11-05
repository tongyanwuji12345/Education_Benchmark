# 二一组卷网选择题采集

## 使用

保留21世纪选择题爬虫.py、answer21.py和requirements_21.txt在同一目录。

```bash
python -m pip install -r requirements_21.txt
python -m playwright install chromium
python 21世纪选择题爬虫.py --pages 30 --interval 3
```

默认打开高中物理知识点选题页面：https://zujuan.21cnjy.com/question?tree_type=knowledge&xd=3&chid=6 。在程序打开的浏览器正常登录，选择需要的知识点，再筛选单选/多选，回终端按回车开始采集。程序以你筛选后的页面为起点，沿网站下一页链接继续采集。程序检查登录状态、访问正常详情页取标准答案并点击下一页。未登录时等待你完成登录，按回车重查；输入q退出。登录后仍无答案访问权限则停止，不猜测答案。

--url修改起始地址；--output修改输出目录；--subject chemistry表示化学，同时必须改用高中化学页面。

## 最终结果为JSON

正式查看和交付：data_21_physics/questions.json。

这是UTF-8标准JSON数组，保存题干、选项、答案、来源、状态、图文HTML、图片映射和答案证据。一道题对应一个对象。每页保存一次，更新原题ID而非重复追加。后续运行继续读取candidates.json，自动保留已取得答案。

- questions.json：简洁结果，供后续分析与交付。
- candidates.json：完整运行记录，供续采与修复；不要单独删除。
- summary.json：题量、答案数量、待修/待审/已审核数量。
- preview.html：图文核对页面，答案与原题截图分开显示。
- images/、screenshots/：必要图像、公式和原题截图。
- raw/、raw_details/：仍被当前题目引用的原始证据。
- browser_profile/：本机登录状态，不要分享。

交付时连同questions.json、images/、screenshots/和相关证据一起复制，保留相对路径；不要只复制JSON后丢掉图片。questions.json是保存结果，不代表全部题已经人工审核。review_status为approved才表示复核通过。

## 修复保存详情页中的答案

```bash
python 21世纪选择题爬虫.py --repair-answers
```

仅用已有raw_details补答案，不联网、不打开浏览器。操作前备份数据文件。答案来自网站正常授权详情页中的answer_text，检查原题ID、访问状态、学科及选项；图片答案也可从同页标准字段读取。

## 本次整理

2026年10月18日已将旧版本程序、重复测试目录、旧JSONL结果、测试样本、缓存、无引用资源等移到项目旁的“实训历史归档”。之前的抓取数据已按要求清除，当前题数为0；下次运行从空JSON数组开始。

后续所有题目结果均写.json，不再生成.jsonl。虚拟环境和PyCharm配置保留，避免影响正常运行。项目计划保留在项目计划目录；其中早期JSONL交付约定以本说明的标准JSON数组为准。

## 连续题号与按题号查图

questions.json仍为标准JSON数组，字段分行、每题之间空一行。新增question_no整数题号和benchmark_id（例如PHY_000001）。原站id保持不变用于去重；续采从已有最大题号加1，同题更新不改题号。清空结果后重新从1开始。题号仅在该输出目录内唯一，各组汇总时还应保留学科和成员编号。

图片按以下规则保存：

```text
images/000001/stem_image_01.png          第1题题干图
images/000001/option_A_image_01.png      第1题A选项图
images/000001/stem_formula_02.mathml     第1题公式源码
screenshots/000001.png                  第1题题干和选项原位截图
```

JSON的images数组记录position、index、kind和path；image_paths可直接按stem或option:A取资源路径。HTML引用同步更新。公式编号与原片段DOM图片顺序一致，可能与普通图编号不连续，这是保留原位置的结果。MathML需作为公式渲染，不是普通PNG；用于多模态模型时优先选择kind为figure的题图，或调用original_screenshot整题图。

读取示例（路径均相对于结果目录）：

```python
import json
from pathlib import Path
root = Path('data_21_physics')
questions = json.loads((root / 'questions.json').read_text(encoding='utf-8'))
for question in questions:
    number = question['question_no']
    figures = [root / image['path'] for image in question['images']
               if image['kind'] == 'figure' and image.get('path')]
    print(number, question['stem'], figures)
```

所有候选题都会分配题号，缺答案题也保留状态；benchmark正式评测前按review_status和quality_issues筛选。不能因有题号就视为已经审核合格。
