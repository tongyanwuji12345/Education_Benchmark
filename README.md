# 高中化学 C1 选择题数据集（物质结构与周期律 / 无机性质及反应 / 化学计量）

## 来源

可圈可点高中化学题库 <http://gzhx.cooco.net.cn/>，按知识点页面逐页采集，题目详情页链接保存在每道题的 `detail_url` 字段里。采集脚本见 `collect_c1_cooco.py`，用 `zsdid`（知识点 ID）轮询翻页，题型只取选择题。

## 题量

| 模块 | 目录 | 题数 | 知识点数 |
| --- | --- | --- | --- |
| 物质结构与周期律 | `data_chem_structure/` | 120 | 13 |
| 无机性质及反应 | `data_chem_inorganic/` | 300 | 15 |
| 化学计量 | `data_chem_stoichiometry/` | 150 | 6 |
| 合计 | | 570 | 34 |

全部题目都带标准答案和解析，选择题中单选 566 道、多选 4 道。

## 目录结构

每个模块目录下结构一致：

```
data_chem_structure/
├── questions.json    # 题目数组
├── preview.csv       # 题号、模块、知识点、题干、选项、答案、解析
├── summary.json      # 题量与知识点分布
└── images/
    └── CHEM_000001/  # 按 benchmark_id 分目录存图
        ├── img_01.png
        └── img_02.png
```

## questions.json 字段

| 字段 | 说明 |
| --- | --- |
| `benchmark_id` | 统一编号，形如 `CHEM_000001`，三个模块内不重复，可直接用于跨模块合并 |
| `question_no` | 模块内连续题号 |
| `cooco_id` | 原站题目 ID，用于去重和回查 |
| `module` / `knowledge` | 所属模块与知识点 |
| `qtype` | 单选题 / 多选题 |
| `stem` | 纯文本题干，图片位置用 `[图N]` 占位 |
| `stem_html` | 原始 HTML，`<img src="images/CHEM_xxxxxx/...">` 为相对路径 |
| `options` | 选项字典，键为 A/B/C/D |
| `answer` | 标准答案字母 |
| `analysis` | 解析原文 |
| `images` | 图片列表，含原图地址 `src` 与本地相对路径 `path` |
| `detail_url` | 原题详情页 |
| `review_status` | 复核状态，`正常` 表示题干、选项、答案、解析齐全 |

## 图片说明

站点上的公式图原始格式是 `.wmf`，实际返回的是 PNG，因此本地统一按 `.png` 保存，文件名按题目内出现顺序编号。题干 HTML 里的 `src` 是相对路径，复制数据时保持 `images/` 与 `questions.json` 同级即可正常显示。

## 已知问题

- 4 道多选题在原站就没给解析，保留但标了 `review_status`；
- 9 道题在 `quality_issues` 里记录了题干缺字、选项重复等小问题，未做删改，保留原样便于复核；
- 图片按 `benchmark_id` 存，重编号时需同步改目录名，否则 HTML 里的相对路径会失效。

## 采集脚本

```bash
python collect_c1_cooco.py --out data_cooco_chem
```

脚本支持断点续采，已采过的 `cooco_id` 会跳过；图片下载失败会记入日志，不影响其它题。速率别开太高，站点对频繁请求会返回 429。
