# 输出目录说明

运行脚本后，汇总表与 JSON 摘要会写入本目录（由 `config.py` 的 `OUT_DIR` 指定）。

注意：脚本运行时会写出 `chnn_bpd_FINAL.csv` 等**含患者标识**的中间文件，
这些文件只应保留在本机，**不要提交到公开仓库（GitHub/Zenodo）**。
公开的只有代码本身（不含任何患者数据）。

主要输出：

| 文件 | 内容 |
|---|---|
| `respsupport_corrected.csv` | 日期修正后的呼吸支持事件表 |
| `chnn_bpd_analysis_dataset.csv` | 婴儿级分析数据集（含患者标识） |
| `chnn_bpd_analysis_final.csv` | 加 cost_ok 后的婴儿级表（含患者标识） |
| `chnn_bpd_FINAL.csv` | 分级结果表（含患者标识） |
| `results.json` | 核心数字汇总（无患者标识，可公开） |
| `A_grade_by_window.csv` / `B_registry_accuracy_by_window.csv` / `D_denominator_projection.csv` | 三窗口分级、诊断准确性、分母模拟（无患者标识） |
| `summary_window.json` | 窗口敏感性 κ 与 AUC/日（无患者标识） |
| `changed_grades.json` | 日期修正前后的改级（已匿名化） |
