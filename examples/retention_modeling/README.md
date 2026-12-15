# 学生留存预测建模配套模板（retention_modeling_template）

本模板与 `survey_analysis_template`（第 12 步产出的 `output/12_student_regression_ready.xlsx`）无缝衔接，
用于将**单年度或多年度问卷特征**横向/纵向合并至校内官方 **Enrollment / GPA / Retention** 表，
自动完成**无回答偏差检验 → 折内防泄漏缺失处理 → LASSO 特征筛选与嵌套 AUC 交叉验证 → 可解释逻辑回归（OR & 百分点边际效应）→ 分学院标准化留存对比 → 报告与图表导出**。

---

## 目录结构

```text
retention_modeling_template/
├── config.py              # 唯一需要编辑的项目配置（路径、多问卷列表、基线列、学院列、阈值）
├── run_retention.py       # 统一入口（--demo / --check / --merge-only / 全流程）
├── requirements.txt       # 依赖列表
├── data/                  # 放官方 Enrollment/GPA/Retention 数据（已被 .gitignore 忽略）
├── output/                # 自动产出报告 Excel、合并宽表 CSV、内部预警表与 charts/ 图表
└── src/
    ├── step1_merge.py           # 官方主表左连接多年度/多问卷特征（保留 ppid 前导零、1-to-1 校验）
    ├── step2_eda_missing.py     # Respondent vs Non-Respondent 偏差检验与缺失画像
    ├── step3_lasso_cv.py        # 折内填补 + 标准化 L1(LASSO) 筛选 + 分层 K 折 AUC/Brier 对比
    ├── step4_logit_interpret.py # 可解释逻辑回归（OR、95% CI、平均边际效应 AME、VIF）
    ├── step5_school_compare.py  # 分学院原始留存率 + 协变量标准化调整率 + 小样本隐私掩码
    └── step6_export_report.py   # 导出多页签 Excel、个体风险分层表与 4 张高分辨率诊断图
```

---

## 快速上手

### 1. 先跑内置 600 人 2 学年模拟 Demo（验证环境 & 看产出样式）
```bash
cd retention_modeling_template
python -m pip install -r requirements.txt
python run_retention.py --demo
```
约 2–3 秒即可在 `output/` 下看到完整产出。

### 2. 跑自己的真实留存分析
1. 将官方 Enrollment + 成绩 + Retention 表放入 `data/`（每位学生每学年一行，`ppid` 唯一）。
2. 编辑 **`config.py`**：
   - 填写 `ENROLLMENT_FILE`、`ID_COL`、`COHORT_YEAR_COL`、`TARGET_COL`；
   - 在 `SURVEY_SOURCES` 中列出待合并的一份或多份问卷 `12_student_regression_ready.xlsx`：
     - **合并多个年度同一份问卷**（如 2024/2025/2026 入学问卷）：设为**相同的 `prefix`**（如 `"entry_survey"`），脚本会自动纵向拼接后再按 `(ppid, cohort_year)` 匹配。
     - **合并同一学年的多份不同问卷**（如入学初调查 + 年末满意度调查）：设为**不同的 `prefix`**（如 `"entry_survey"`、`"end_of_year"`），脚本会自动横向合并并加前缀防重名。
   - 填写 `BASELINE_NUMERIC_COLS`、`BASELINE_CAT_COLS` 和 `SCHOOL_COL`。
3. 体检并运行：
   ```bash
   python run_retention.py --check
   python run_retention.py
   ```

---

## 核心产出解读

| 产出文件 | 用途与关键看点 |
| :--- | :--- |
| **`output/retention_model_report.xlsx`** | 10 页签综合报告：<br>• `Executive_Summary`：核心样本、AUC 增量与 LASSO 优选问卷维度一览<br>• `Respondent_Bias`：填写问卷者 vs 未填者在留存率与 GPA 上是否存在显著差异<br>• `CV_Model_Comparison`：嵌套对比 **M1（仅基线）→ M2（+是否填问卷）→ M3（+问卷维度 LASSO）** 的 Out-of-Fold ROC-AUC、PR-AUC 与 Brier Score<br>• `LASSO_Screening`：标准化系数排序与 Keep/Drop 建议<br>• `Logit_Full_Cohort` / `Logit_Respondents`：**Odds Ratio（95% CI）**、**AME（每增加 1 单位对应的留存率百分点变化）**、p 值与 **VIF**<br>• `School_Comparison`：各学院原始留存率（Wilson 95% 区间） vs **控制 GPA/背景后的标准化留存率**（小样本自动掩码）<br>• `Calibration_Deciles`：按预测风险十分位检验预测概率与实际留存率是否贴合 |
| **`output/charts/*.png`** | 4 张可直接贴进汇报 PPT/报告的高清图：ROC 对比图、校准曲线、Odds Ratio 森林图、分学院原始 vs 调整留存率对比图 |
| **`output/student_risk_scores_INTERNAL.xlsx`** | ⚠️ **仅限校内学业指导/保留团队内部使用**：每位学生的 Out-of-Fold 流失风险概率、风险等级（High/Medium/Low）及前 3 项风险驱动因子 |
| **`output/merged_student_panel.csv`** | 合并清洗后的完整学生级宽表，方便直接导入 R / Stata / Tableau |
