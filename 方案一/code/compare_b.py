"""Write an honest two-ablation development comparison after both runs complete."""
import json
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TYPES = ("single_choice", "multiple_choice", "fill_blank")
LABELS = {"single_choice": "单选 Accuracy", "multiple_choice": "多选 EM", "fill_blank": "填空 EM"}


def fmt(value):
    return "—" if value is None else f"{value:.4f}"


def load(mode, runs):
    matches = list(runs.glob(f"B_{mode}_seed66_x5_train9999_dev1000_input1024"))
    if len(matches) != 1:
        raise FileNotFoundError(f"Missing finished formal {mode} run")
    folder = matches[0]
    result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    if result["completed_epochs"] != result["planned_epochs"] or result["best_epoch"] is None:
        raise ValueError(f"{mode}: epochs incomplete or no valid three-type macro score")
    prediction = json.loads((folder / f"epoch{result['best_epoch']}_dev_predictions.json").read_text(encoding="utf-8"))
    if prediction["summary"]["expected"] != 1000 or len(prediction["predictions"]) != 1000:
        raise ValueError(f"{mode}: not all 1000 development items were scored")
    return result, prediction


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=ROOT / "runs")
    parser.add_argument("--data-dir", type=Path, default=ROOT.parent / "m5微调数据")
    parser.add_argument("--output", type=Path, default=ROOT / "B_开发集对比结果.md")
    args = parser.parse_args()
    multi_result, multi = load("multi_only", args.runs)
    fill_result, fill = load("fill_only", args.runs)
    rows = json.loads((args.data_dir / "dev.json").read_text(encoding="utf-8"))
    kinds = {r["id"]: r["question_type"] for r in rows}
    a = {r["id"]: r for r in multi["predictions"]}
    b = {r["id"]: r for r in fill["predictions"]}
    if set(a) != set(b) or set(a) != set(kinds):
        raise ValueError("Development IDs do not match across runs")
    common = {id_ for id_ in kinds if a[id_]["score"] is not None and b[id_]["score"] is not None}
    lines = ["# 同学 B：开发集两组消融对照", "",
             "两组均以原始 `google/mt5-small` 为起点，按统一配置独立训练 2 轮；按完整开发集的三题型宏平均选最佳轮。",
             "填空 EM 暂行 NFKC+首尾空白处理，数学等价规则尚待课程组统一；字符 BLEU-1 仅作探索性参考。",
             "正式测试没有运行；没有基线和 `both` 成绩，因此这里只比较 B 的两组。", "",
             "| 方案（最佳轮） | 单选 Accuracy | 多选 EM | 填空 EM | 填空字符 BLEU-1（暂行） | 宏平均 | 覆盖率 | 异常数 |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for label, result, prediction in (("multi_only", multi_result, multi), ("fill_only", fill_result, fill)):
        s = prediction["summary"]
        items = [s["by_type"][kind] for kind in TYPES]
        lines.append(f"| {label}（{result['best_epoch']}） | " + " | ".join(
            f"{fmt(item['accuracy'])}（{item['valid']}/{item['expected']} 有效）" for item in items) +
            f" | {fmt(s['fill_bleu1_char_provisional'])} | {fmt(s['macro_by_type'])} | {fmt(s['coverage'])} | {s['anomalies']} |")
    lines.extend(["", f"共同有效题目总数：{len(common)}。两组各自缺失：{1000 - multi['summary']['valid']} / {1000 - fill['summary']['valid']}。", "",
                  "| 共同有效样本 | 题数 | multi_only 得分 | fill_only 得分 | 差值（multi - fill） |",
                  "| --- | ---: | ---: | ---: | ---: |"])
    differences = {}
    for kind in TYPES:
        ids = [id_ for id_ in common if kinds[id_] == kind]
        m = sum(a[id_]["score"] for id_ in ids) / len(ids) if ids else None
        f = sum(b[id_]["score"] for id_ in ids) / len(ids) if ids else None
        differences[kind] = m - f if ids else None
        lines.append(f"| {LABELS[kind]} | {len(ids)} | {fmt(m)} | {fmt(f)} | {fmt(differences[kind])} |")
    if all(value is not None for value in differences.values()):
        delta = sum(differences.values()) / 3
        lines.extend(["", f"共同有效题目的题型宏平均差值（multi_only - fill_only）：{delta:+.4f}。"])
    lines.extend(["", "结论仅针对上述开发集和共同有效题目。多选开发题只有 13 道，少数题型估计波动较大；应结合异常率和逐题输出解释。", ""])
    output = args.output
    output.write_text("\n".join(lines), encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
