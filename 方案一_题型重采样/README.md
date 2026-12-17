# 方案一 · 题型重采样（mT5-small 微调）

本目录为方案一「题型重采样」的代码、实验记录与开发集结果。

## 目录结构

- `code/scheme1_resample.py`：训练 + 评测主脚本（含 baseline / both / multi_only / fill_only 四种模式）。
- `code/check_data.py`：训练前数据核查脚本。
- `results/result_baseline.json`：基线（baseline）开发集指标。
- `results/result_both.json`：重采样（both，多选 + 填空同时上采样）开发集指标。
- `records/实验记录模板.csv`：回填后的实验记录（含题量、各题型指标、覆盖率与备注）。
- `records/数据核查报告.json`：三集条数、字段与超长 token 核查结论。
- `docs/方案一_操作步骤.md`：实验设计、分工与环境现状。
- `docs/方案一_发给组员的统一配置.md`：下发给组员的统一数据划分、超参与判分口径。
- `docs/方案一_后台运行状态.md`：后台运行状态与两组结果小结。
- `kaggle/kaggle_scheme1.ipynb`：Kaggle 免费 GPU 运行笔记本。
- `kaggle/Kaggle运行清单.md`：数据集上传、挂载与取回结果步骤。

## 统一配置

- 模型：google/mt5-small
- 随机种子：66；训练轮数：2
- 优化器：Adafactor，学习率 1e-3，constant 调度
- 批大小：1，梯度累积 8；解码：贪心（do_sample=False，num_beams=1，max_new_tokens=128）
- 评测划分：开发集（dev）

## 开发集结果概览

| 模式 | 单选 Accuracy | 多选完全匹配 EM | 填空 EM | 填空 BLEU1 | 题型宏平均 | 覆盖率 | 异常数 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | 0.2689 | 0.0 | 0.0 | 0.0 | 0.0896 | 1.0 | 0 |
| both | 0.2253 | 0.2308 | 0.0435 | 0.0507 | 0.1665 | 1.0 | 0 |

- 扩充后题量：baseline 单选 9634 / 多选 129 / 填空 236；both 单选 9634 / 多选 645 / 填空 1180。
- both 模式下多选、填空由 0 转为有分，题型宏平均由 0.0896 提升到 0.1665；单选 Accuracy 较基线略降。

## 说明

- 原始训练 / 开发 / 测试数据体量较大，未随本分支提交，存放于私有 Kaggle 数据集 `scheme1`；复现按 `kaggle/Kaggle运行清单.md` 挂载。
- 消融 `multi_only`（只上采样多选）、`fill_only`（只上采样填空）尚未完成，待消融组运行后回填。
- 测试集（test）待全组配置冻结后统一评测，本分支暂不包含 test 结果。
