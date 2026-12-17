# 方案一：题型重采样实验

这是方案一中同学 B 负责的训练代码、实验结果和复现实验说明。

## 目录

- `code/`：训练、采样、评分和 Kaggle 启动代码。
- `results/official/`：四组正式实验的原始结果 JSON。
- `results/实验记录_四组正式结果.csv`：按组内模板整理的四组正式结果。
- `results/实验结果与分析_B.md`：同学 B 两组正式消融的分析。
- `results/探索实验结果.md`：学习率和轮数改变后的额外探索结果。
- `docs/`：指标口径、Kaggle 运行说明和实验说明。

## 四组正式实验

| 实验 | 模式 | 单选 Accuracy | 多选 EM | 填空 EM | 宏平均 | 有效覆盖率 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 基线 | `baseline` | 26.89% | 0.00% | 0.00% | 8.96% | 100% |
| 改进主模型 | `both` | 22.53% | 23.08% | 4.35% | 16.65% | 100% |
| 消融：只上采样多选 | `multi_only` | 26.89% | 30.77% | 4.35% | 20.67% | 100% |
| 消融：只上采样填空 | `fill_only` | 26.57% | 18.18% | 4.35% | 16.37% | 99.8% |

四组都只评测开发集，没有评测测试集。训练集为 9999 条，开发集为 1000 条。模型是 `google/mt5-small`，随机种子为 66，正式配置为 Adafactor 学习率 0.001、训练 2 轮。

## 运行条件

代码需要以下外部资源：

- 训练集、开发集和开发集评分键。它们没有放入 GitHub，应从组内私有 Kaggle Dataset 挂载。
- `google/mt5-small` 模型权重。代码在 Kaggle 中下载指定 revision，模型权重没有放入 GitHub。
- Python 3.11 或更高版本。
- PyTorch、Transformers、Accelerate、SentencePiece、NumPy 和 Protobuf。
- CUDA GPU。正式实验使用 Kaggle GPU。

## 本地运行示例

假设数据目录为 `../m5微调数据`，模型目录为 `../models/google-mt5-small`：

```powershell
python code/run_b.py --mode multi_only --data-dir ../m5微调数据 --model-dir ../models/google-mt5-small --device cuda
python code/run_b.py --mode fill_only --data-dir ../m5微调数据 --model-dir ../models/google-mt5-small --device cuda
```

## Kaggle 运行

`code/kaggle_entry.py` 用于在 Kaggle GPU 环境中挂载私有数据集、下载指定模型 revision，并运行训练和开发集评测。Kaggle 需要开启 GPU 和网络，数据集应只包含授权的训练集、开发集、开发集评分键和代码压缩包。

## 结果说明

`results/official/` 中的四份 JSON 是正式结果，不能用额外探索实验替换。探索实验使用了不同的学习率和训练轮数，只作为额外诊断记录。

