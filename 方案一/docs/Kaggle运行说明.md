# 同学 B：Kaggle 两组消融实验

按《方案一_发给组员的统一配置(1).md》：`multi_only` 每轮 9634 / 645 / 236，`fill_only` 每轮 9634 / 129 / 1180。均固定 mT5-small revision `73fb5dbe4756edadc8fbe8c769b0a109493acf7a`、seed 66、Adafactor 0.001、batch 1、梯度累积 8、两轮、每轮完整 dev 1000 题；不使用 test。填空数学等价及 BLEU-1 官方口径尚待确认，本项目报告只标临时口径。

## 已提交的云端资源

- 私有 Dataset：`sxr112/mt5-b-ablation-inputs`，服务端 `isPrivate: true`，仅 `train.json`（9999）、`dev.json`（1000）、`dev_key.json`（1000）及脚本。评分键传输时用 ASCII 文件名，运行入口在工作目录复制到 `data/评分键/dev.json`。
- 私有 Notebook：`sxr112/mt5-b-multi-only-two-epochs` 和 `sxr112/mt5-b-fill-only-two-epochs`。每组结果在 `/kaggle/working/B_runs/<run_id>/result.json`，每轮逐题文件为 `epoch1_dev_predictions.json` 和 `epoch2_dev_predictions.json`。两组结束后下载到同一目录，用 `compare_b.py` 汇总。
- Notebook 启动时需可用 CUDA 和网络。它先安装固定的 transformers 5.27.1，再从 Hugging Face 下载固定 revision 的公开模型；下载结束设置离线环境变量后训练。模型未放进私有 Dataset。

## 最新运行状态（2026-12-16）

用户已在 Kaggle 网页完成账号验证并启用 T4 GPU 与 Internet。云端版本 4 验证 `torch 2.11.0+cu130`、`CUDA True`、`transformers 5.27.1`；模型按固定 revision 下载，训练数据长度检查完整通过。随后因 transformers 可选在线内核在离线模式找不到缓存而失败。版本 5 在启动前设置 `USE_HUB_KERNELS=0`，两个 Notebook 已重新提交，最近一次 API 状态都是 `RUNNING`。当前尚无版本 5 的终态和正式结果，不得填成绩。Kaggle 批处理日志可能在作业结束后才可见。

版本 4 的环境验证说明：脚本开始前可使用网络下载依赖和固定模型；模型下载后训练脚本使用离线环境变量，不依赖联网。每组的实际输出保存于各自的私有 Notebook 中。用 `kaggle kernels output sxr112/<slug> --file-pattern '(result\\.json|epoch[12]_dev_predictions\\.json|epoch[12]_sampling\\.json|train_length_report\\.json|config\\.json)$' -p <destination>` 可只下载 JSON，避免下载模型权重。

本项目未收到组员 A 的 `scheme1_resample.py`；现有 `run_b.py`、`prepare_ablation.py` 按配置文档实现。正式横向对比前应对照共用脚本以确认实现一致。
