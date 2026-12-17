# Kaggle 免费 GPU 运行清单（方案一 · 题型重采样）

用 Kaggle 免费 T4/P100 跑你负责的 **baseline（组内参考）** 和 **both（主模型）**；B 同学的 multi_only / fill_only 改一行模式名即可。

## 0. 你需要上传的东西
`kaggle_package/` 目录里已经备好：
```
code/scheme1_resample.py    训练+评测主脚本
code/check_data.py          数据核查脚本
data/train.json             训练集（9999）
data/dev.json               开发集（1000）
data/test.json              测试集（9996，盲测，先不评分）
data/key_test.json          测试评分键（正式测试时才用）
data/key_dev.json           开发评分键（备用）
kaggle_scheme1.ipynb        照着跑的笔记本
```

## 1. 建账号并新建笔记本
1. 打开 kaggle.com，用邮箱/Google 注册登录。
2. 左侧 **Code → New Notebook**。
3. 右侧面板 **Settings**：
   - **Accelerator**：选 `GPU T4 x2`（没有就选 `GPU P100`）；
   - **Internet**：打开（模型要从 HuggingFace 下载）；
   - **Persistent output** 可开可不开。

## 2. 把代码和数据传上去
### 方式一（推荐）：传成 Kaggle Dataset
1. 把 `kaggle_package` 文件夹压成一个 zip（本目录已附 `kaggle_package.zip`）。
2. Kaggle → **Datasets → New Dataset**，上传这个 zip；等待解压完成。
3. 回到笔记本，右侧 **Add Input → Datasets**，选中刚上传的数据集。

### 方式二：直接在笔记本里粘贴代码
如果不想建 Dataset，把 `kaggle_scheme1.ipynb` 里每个代码格依次复制进笔记本即可；数据仍需按方式一上传后挂到 Add Input。

> 笔记本会自动在 `/kaggle/input/**/data/train.json` 和 `**/code/scheme1_resample.py` 定位文件，不用手填路径。

## 3. 运行
1. 从上到下逐格运行，或 **Run All**。
2. 格子顺序：检查 GPU → 定位路径 → 装依赖 → 数据核查 → 训练 baseline、both → 打印结果。
3. 第一次运行会下载 `google/mt5-small` 权重，耐心等几分钟。

## 4. 取结果回填
- 结果在 `/kaggle/working/run_scheme1/`：
  - `result_baseline.json` / `result_both.json`：汇总指标（单选 Accuracy、多选完全匹配、填空 EM、填空 BLEU-1、宏平均、覆盖率、异常数、训练耗时）；
  - `pred_dev_baseline.json` / `pred_dev_both.json`：开发集逐题预测。
- 右侧 **Output** 面板把这几个 json 下载到本机，按数字填进《实验记录模板.csv》对应行；没跑出的格子标“未完成”，不要估算。

## 5. 重要约定（别踩）
- **先只评开发集 dev**。测试集要等方案、配置、评分规则全部冻结后，再加 `--eval_test --key_test data/key_test.json` 统一正式评测，现在不要跑 test 评分。
- 不要根据 dev/test 成绩反过来改参数、提示词或评分规则。
- 填空的数学等价、数值容差、单位规则若组长没统一，报告里标“待确认”。
- Kaggle 会话有空闲时限，跑完及时下载结果；免费 GPU 每周约 30 小时额度，本任务两组够用。

## 6. B 同学跑两组消融
在训练格里把模式换成：
```python
run_mode("multi_only")   # 只上采样多选
run_mode("fill_only")    # 只上采样填空
```
其余配置、数据、评分口径完全一致。

## 7. 可能遇到的问题
- **找不到 train.json**：检查 Add Input 里数据集是否挂上；路径自动 glob 不到时，打印 `/kaggle/input` 下的目录确认数据集 slug。
- **装依赖报错**：笔记本已固定 `transformers==5.27.1`、`protobuf>=7.36.1`；不要自己升/降级 torch。
- **显存不够**：T4 16G 跑 mt5-small 够用；若报错，把 `per_device_train_batch_size` 保持 1、梯度累积 8 不变，不要私自改其他项，先记录并问组长。
