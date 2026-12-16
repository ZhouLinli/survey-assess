<p align="center">
  <img src="docs/assets/banner.png" alt="survey-assess — 高校机构研究（IR）端到端问卷分析与留存预测工具包" width="100%">
</p>

<p align="center">
  <a href="https://github.com/ZhouLinli/survey-assess/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB.svg?logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/领域-高校机构研究%20(IR)-13294B.svg" alt="领域: 高校机构研究">
  <a href="https://github.com/ZhouLinli/survey-assess/issues"><img src="https://img.shields.io/badge/Issues-欢迎反馈-brightgreen.svg" alt="GitHub Issues"></a>
</p>

<p align="center">
  <a href="README.md">English</a> | <strong>中文文档</strong>
</p>

**`survey-assess`** 是一套面向高校机构研究（Institutional Research, IR）与问卷评估同行的端到端开源 Python 工具包——将 Alchemer / Qualtrics 原始问卷导出，一键流转至**带隐私掩码与统计稳健性诊断的 Tableau 宽表（含 95% Wilson 置信区间与 Fisher 精确检验自动回退）**、可出版图表与报告，以及可直接横向合并至校内官方 Enrollment/Retention 数据的**第 12 步学生级回归降维宽表与下游留存预测建模流程**。

---

## 为什么做 `survey-assess`？（解决哪些 IR 真实痛点）

每学年高校 IR 办公室都要在新生初印象、本科/研究生满意度、校园氛围、学生活动、录取生调研等十余个项目间重复繁琐流程，常见三大痛点：

- **脚本复制漂移**：每个问卷复制 50+ 个脚本，跨年复用极易出现重编码规则、选项排序、分母口径不一致。
- **小样本隐私与统计陷阱**：直接出百分比表容易暴露 `n < 5` 的小群体隐私；小专业/小亚组表面百分比波动剧烈却无置信区间提示；期望频数 `< 5` 时传统卡方检验会静默跳过。
- **描述报告与留存建模割裂**：为汇报把李克特量表折成 `Yes/No` 后会损失回归所需方差；而把 50 道高相关原题直接丢进逻辑回归又会引发严重多重共线性与系数符号反转。

**`survey-assess` 的核心解法：**
1. **薄壳项目 + 共享大脑（`helperfunction`）**：新项目只需配置 `src/0.setup/` 与 `step_options.py`，零冗余空壳脚本，同时支持任意单步本地覆写（`[local]`）。
2. **内置 IR 隐私与统计稳健性（第 7 步）**：自动执行小样本隐私掩码（默认 `MASK_N = 5`）、为每个未屏蔽比例计算 **95% Wilson 置信区间**（宽度 `> 20pp` 自动标不稳定），并在卡方观察/期望频数 `< 5` 时自动回退至 **Fisher 精确检验**（2×2 精确 / R×2 固定边际蒙特卡洛精确检验）。
3. **第 12 步学生级降维合成 → 下游留存预测（`examples/retention_modeling/`）**：优先保留未折叠的原始李克特量表，自动完成 Spearman/Pearson 相关性审计、KMO/Bartlett、Varimax 正交旋转 PCA、Cronbach's α 与 VIF 诊断，输出以 `ppid` 为唯一主键的多页签 Excel，无缝衔接下游 LASSO/逻辑回归留存建模。

---

## 系统架构（Architecture）

```mermaid
flowchart LR
    A["原始问卷导出<br/>(Alchemer / Qualtrics .xlsx / .csv)"] --> B["第 1–2 步<br/>拆洗、定性/定量分离、<br/>重编码与名册拼接"]
    B --> C["第 3–6 步<br/>单选/多选/数值统计、<br/>历年对齐、排序与格式化"]
    C --> D["第 7 步：Tableau 导出<br/>小样本掩码 (n&lt;5)、Wilson 95% 区间、<br/>卡方 / Fisher 精确检验回退"]
    D --> E["第 8–11 步<br/>Altair 图表、Word 图册、<br/>Quarto PDF / DOCX / PPTX 与定性补充"]
    B --> F["第 12 步：学生级回归准备<br/>原始李克特编码、Varimax PCA、<br/>Cronbach α 信度与 VIF 诊断"]
    F --> G["output/12_student_regression_ready.xlsx<br/>(严格每位学生一行)"]
    H["校内官方名册<br/>Enrollment / GPA / Retention"] --> I["下游留存预测模板<br/>examples/retention_modeling/<br/>左连接 → 无回答偏差 → LASSO 交叉验证 → OR/AME → 分学院标准化对比"]
    G --> I
```

---

## 环境要求与安装（Prerequisites & Installation）

### 必装项
- **Python 3.10+**
- **Git**（用于直接从 GitHub 安装）
- 核心依赖将自动安装：`pandas>=2.0`、`numpy>=1.24`、`openpyxl>=3.1`、`scipy>=1.11`（即可跑通第 1–7 步统计/Wilson/Fisher 与第 12 步回归降维）。

### 可选扩展
| 扩展项 / 系统工具 | 启用功能 |
|---|---|
| `survey-assess[viz]` | 第 8–10 步 Altair PNG 出图（`altair`、`vl-convert-python`）、Word 图册（`python-docx`）、YAML/Jupyter 渲染依赖。 |
| `survey-assess[modeling]` | 下游留存预测建模（`statsmodels`、`scikit-learn`、`matplotlib`）。 |
| `survey-assess[all]` | 一次性安装 `[viz]` + `[modeling]` 全部扩展依赖。 |
| **Quarto**（+ **LaTeX / TinyTeX**） | 仅第 9 步渲染 PDF/DOCX 报告、第 10 步渲染 PPTX 幻灯片时需要；第 1–8 步、第 12 步及留存建模 100% 纯 Python 运行。 |

### 直接从 GitHub 安装

```bash
# 基础安装（第 1–7 步清洗/统计/Tableau/Wilson/Fisher + 第 12 步回归降维）
pip install "git+https://github.com/ZhouLinli/survey-assess.git"

# 完整安装（额外包含第 8–10 步图表报告 + 下游留存建模依赖）
pip install "survey-assess[all] @ git+https://github.com/ZhouLinli/survey-assess.git"
```

### 开发者本地可编辑安装

```bash
git clone https://github.com/ZhouLinli/survey-assess.git
cd survey-assess
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[all,dev]"
survey list
```

---

## 10 秒快速体验（纯合成数据，零真实数据依赖）

无需准备自己的问卷或学生数据，两行命令即可直观看到端到端全部产出：

```bash
# 1) 问卷分析端到端体验（60 名合成学生：李克特量表 + 多选 + 数值 + 开放题 + 合成名册）
survey demo --dest ./demo_survey_run

# 2) 下游多学年留存预测体验（2 学年 × 300 人合成数据 + 完整报告与 4 张高清诊断图）
python examples/retention_modeling/run_retention.py --demo
```

### 真实产出样例：`output/7.1tableau.xlsx`（第 7 步）

以下直接摘自 `survey demo` 实跑结果，展示 95% Wilson 区间、不稳定标记、Fisher 精确检验回退（`fisher_mc`）及小样本隐私掩码（`total_n < 5` 标为 `masked`）：

| question | answer | group_sec | group_detail | total_n | percent_txt | wilson_ci_txt | unstable_ci | test_method | p_value |
|---|---|---|---|---:|---|---|---|---|---:|
| Advising satisfaction | Satisfied | Overall | Overall | 50 | 56% | 42%–69% | Unstable (>20pp) | not_tested | — |
| Faculty support satisfaction | Satisfied | Overall | Overall | 48 | 62% | 48%–75% | Unstable (>20pp) | not_tested | — |
| Advising satisfaction | Satisfied | Class Level | Sophomore | 16 | 50% | 28%–72% | Unstable (>20pp) | fisher_mc | 0.161 |
| Advising satisfaction | Satisfied | Class Level | Junior | 12 | 75% | 47%–91% | Unstable (>20pp) | fisher_mc | 0.161 |
| Advising satisfaction | Satisfied | Class Level | Non-Matriculant | 4 | **masked** | — | — | not_tested | — |

### 真实产出样例：`output/12_student_regression_ready.xlsx`（第 12 步）

严格每位学生一行（`Student_Features` 页签），附带 `Dimension_Reliability`（`dim_academic_support` Cronbach's α = **0.94**，`dim_campus_belonging` α = **0.93**）与 `Variable_Dictionary`（含 VIF 共线性检查）：

| ppid | email | survey_year | survey_answered_n | survey_completion_rate | dim_academic_support | dim_campus_belonging | multi_cnt_campus_clubs | item_Weekly_study_hours |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `001001` | student1001@university.edu | 2026 | 10 | 1.00 | 3.6667 | 1.3333 | 3 | 13 |
| `001002` | student1002@university.edu | 2026 | 8 | 0.80 | 3.0000 | 2.6667 | 1 | 16 |
| `001003` | student1003@university.edu | 2026 | 7 | 0.70 | 3.6667 | 3.6667 | 0 | 11 |
| `001004` | student1004@university.edu | 2026 | 8 | 0.80 | 5.0000 | 3.0000 | 1 | 21 |

### 真实图表样例：下游留存预测建模（`examples/retention_modeling/`）

运行 `python examples/retention_modeling/run_retention.py --demo` 后，自动纵向拼接 2 学年共 600 名合成学生、检验无回答偏差、执行 5 折分层 LASSO 交叉验证（**全员 ROC-AUC 由 0.618 提升至 0.697**）、输出可解释逻辑回归（OR/AME/VIF）与分学院协变量标准化留存率对比：

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/assets/demo_roc_comparison.png" alt="交叉验证 ROC 对比图" width="100%"><br/>
      <sub><strong>嵌套交叉验证 ROC 对比</strong>（M1 基线 → M2 +是否填问卷 → M3 +问卷维度 LASSO）</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/assets/demo_odds_ratio_forest.png" alt="逻辑回归 Odds Ratio 森林图" width="100%"><br/>
      <sub><strong>可解释逻辑回归</strong>（Odds Ratio 与 95% 置信区间）</sub>
    </td>
  </tr>
  <tr>
    <td colspan="2" align="center">
      <img src="docs/assets/demo_school_retention.png" alt="分学院原始 vs 调整留存率对比图" width="76%"><br/>
      <sub><strong>分学院留存对比</strong>（原始留存率 vs. 协变量标准化调整留存率）</sub>
    </td>
  </tr>
</table>

---

## Step-by-Step 真实问卷使用指南

1. **初始化干净的新项目**（自动锁定年份 `YEAR`、复制原始数据到 `data/`、写入 `RAW_FILE`；跨年复用同类问卷时可加 `--template`：始终用最新包骨架建项目，仅通过 AST 静态解析按白名单继承往年规则字典，绝不覆写 `0_0filepath.py` 与年度路径）：
   ```bash
   survey new 2026_student_survey --raw path/to/raw_export.xlsx
   # 或直接复用往年同类问卷配置作为模板：
   # survey new 2027_student_survey --template ./2026_student_survey --raw path/to/2027_raw.xlsx
   cd 2026_student_survey
   ```
2. **只读扫描原始表头**（导出 `output/0_raw_profile.csv` 与 `output/0_setup_draft.txt`）：
   ```bash
   survey inspect
   ```
3. **对照草稿填写配置**：
   - 在 `src/0.setup/` 中按需填写 `0_0filepath.py`、`0_1.1kept_col.py`、`0_1.2name_qual.py`、`0_1.3recode_options.py`、`0_2population.py`、`0_3.0setup_questions.py`、`0_5.1nameOrder_sec.py`、`0_7tableau.py`。
   - 在根目录 `step_options.py` 中配置派生变量、正向合并、出图阈值、机构母版路径以及第 12 步合成维度（`REG_COMPOSITES`）。
4. **开跑前体检 & 执行计划预览**：
   ```bash
   survey check
   survey run --dry-run --through 7
   ```
5. **分阶段运行与检查点复核**：
   ```bash
   survey run --through 1    # 核对 data/1.2qual.csv、1.2quan.csv 与 3.0numeric_candidates.csv
   survey run --through 7    # 产出 output/7.1tableau.xlsx（含掩码 + Wilson 95% 区间 + Fisher 回退）
   survey run --through 8    # 产出 Altair 图表 + Word 图册（需先在 0_0filepath.py 设 CHARTS = True）
   survey reg-prep           # 第 12 步（第 1 轮看 PCA/α 草稿；第 2 轮确认 REG_COMPOSITES 导出定稿）
   survey status             # 查看当前产出进度与下一步建议
   ```
6. **衔接下游留存回归建模（`examples/retention_modeling/`）**：
   - 将校内官方 Enrollment/GPA/Retention 主表放入 `examples/retention_modeling/data/`。
   - 修改 `examples/retention_modeling/config.py` 中的 `SURVEY_SOURCES`，指向 `../2026_student_survey/output/12_student_regression_ready.xlsx`：
     - **多学年同一份问卷纵向叠加**：设为**相同的 `prefix`**（如 `"entry_survey"`），自动纵向拼接后按 `(ppid, cohort_year)` 左连接。
     - **同学年多份不同问卷横向合并**：设为**不同的 `prefix`**（如 `"entry_survey"` 与 `"end_of_year"`），自动加前缀防重名。
   - 执行 `python examples/retention_modeling/run_retention.py --check` 与 `python examples/retention_modeling/run_retention.py`。

---

## Python API 调用示例（Jupyter Notebook / 脚本）

```python
import pandas as pd
import survey_assess as sa

# A. 直接以函数方式驱动整个项目
sa.inspect_raw("./2026_student_survey")
sa.check_project("./2026_student_survey")
sa.run_pipeline("./2026_student_survey", through=7)
sa.run_reg_prep("./2026_student_survey")

# B. 免建项目，直接调用底层统计检验与降维函数
lo, hi = sa.wilson_ci_bounds(8, 10)
print(f"8/10 Wilson 95% 区间: {lo:.1%}–{hi:.1%}")

df = pd.read_excel("raw.xlsx", dtype=object)
encoded, audit, meta = sa.encode_student_responses(df, id_col="ppid", year=2026)
res = sa.explore_dimension_reduction(encoded, meta["encoded_item_cols"])
print(res["pca_loadings"].head())
```

---

## 仓库目录导览与机构定制指南

```text
survey-assess/
├── survey_assess/                  # 可安装全局 CLI (`survey`) 与高阶 Python API
│   ├── cli.py                      # 统一命令行：new, inspect, check, run, reg-prep, status, demo, list
│   ├── project_ops.py              # 项目脚手架、原始列画像、开跑体检与纯合成 Demo 生成器
│   └── templates/
│       └── survey_analysis_template/  # `survey new` 复制的极简项目骨架
├── helperfunction/                 # 12 阶段共享分析引擎与跨项目默认值
│   ├── pipeline.py                 # 统一调度引擎（支持项目本地单步覆写 [local]）
│   ├── 0.setup/                    # 共享默认值（答案顺序、MASK_N、重编码规则、名册默认标签）
│   ├── 1.contact_Collect/ ... 7.tableau/  # 拆洗、名册拼接、比例引擎、掩码、Wilson 与 Fisher
│   ├── 8.pdf_viz/ 9pdf/ 10ppt/ 11qual/    # Altair 图表、Quarto PDF/PPTX 模板与 IR 操作笔记/Prompt
│   ├── 12.reg_prep/                # 学生级李克特编码、Varimax PCA、Cronbach's α 与 VIF 导出
│   └── add/                        # 独立贝叶斯层级与协变量调整问卷分析参考模板
├── local_overrides/                # 已入 .gitignore 的机构私有覆写区（Logo/PPT母版/专属重编码/内部笔记）
├── examples/
│   └── retention_modeling/         # 下游 6 步留存预测建模配套模板（仅存于 GitHub，不打进 wheel）
├── tests/                          # pytest 冒烟测试集（覆盖 CLI 与 Python API）
├── docs/assets/                    # 仓库海报与真实 Demo 图表
├── pyproject.toml                  # 标准 PEP 621 打包配置与可选依赖组
└── CONTRIBUTING.md                 # 本地开发、测试与发版说明
```

### 如何快速定制为你自己机构的配置（单仓库 + `.gitignore` 隔离 `local_overrides/`）

不想同时维护“本地私有版”和“GitHub 公开版”两套代码？直接把你本机构的私有 Logo、PPT 母版、专属重编码规则和内部笔记放进仓库根目录的 **`local_overrides/`**——该目录默认已被 `.gitignore` 与 `MANIFEST.in` 严格忽略，**`git push` 永远不会泄露内部信息**，而本地运行时会自动优先加载（详见 [`local_overrides/README.md`](local_overrides/README.md)）：

| 定制需求 | 推荐本地私有覆写位置（自动生效、永不入 Git） | 单项目 / 共享备选方式 |
|---|---|---|
| **替换 PDF 报告机构 Logo / 模板** | 放入 `local_overrides/assets/IR.png`（及可选 `report.tex`），第 9 步自动优先加载 | 在 `step_options.py` 设 `PDF_TEMPLATE` |
| **替换 PPT 幻灯片母版** | 放入 `local_overrides/assets/reference.pptx`，第 10 步自动优先加载 | 在 `step_options.py` 设 `REFERENCE_PPTX` |
| **机构专属重编码规则 / 历史 Profile** | 复制 `local_overrides/recode_rules.example.py` 为 `local_overrides/recode_rules.py`，定义 `LOCAL_RULES` / `LOCAL_PROFILES`，第 1.3 步自动合并 | 单项目在 `src/0.setup/0_1.3recode_options.py` 设 `RECODE` / `RECODE_BY_QUESTION` |
| **内部操作笔记 / 机构专属 Prompt** | 放入 `local_overrides/notes/`，同仓库随时查阅且绝不会被 Git 追踪 | 通用脱敏笔记位于 `helperfunction/` |
| **扩展答案与分组显示顺序** | 在 `helperfunction/0.setup/0_5.1nameOrder_sec.py` 增补 `ANSWER_ORDER` / `GROUP_ORDER` / `SUBANSWER_ORDER` | 在项目同名文件中覆盖 |
| **调整隐私阈值与显著性开关** | 修改 `helperfunction/0.setup/0_7tableau.py` 中的 `MASK_N`、`WILSON_UNSTABLE_PP`、`USE_FISHER_FALLBACK` | 在项目 `src/0.setup/0_7tableau.py` 中覆盖 |
| **单步覆写算法** | 在项目内新建 `src/<对应步骤路径>.py` 并定义 `def run(p): ...` | 管线自动优先执行并标注 `[local]` |

> **提示**：运行 `survey check` 时会自动显示当前本机已生效的 `local_overrides/` 项；如采用非 `-e` 方式安装，也可通过环境变量 `export SURVEY_ASSESS_LOCAL_DIR=/path/to/local_overrides` 指定私有目录。

---

## 常见问题与排错（FAQ & Troubleshooting）

1. **运行 `survey` 或留存 Demo 会不会不小心把真实学生数据提交到 GitHub？**
   不会。仓库根目录 `.gitignore` 与每个新建项目的 `.gitignore` 均已默认忽略 `data/*`、`output/*`、`examples/**/data/*` 与 `examples/**/output/*`（仅保留 `.gitkeep`）。**切勿使用 `git add -f` 强行提交真实学生 PII**；对外发布开放题总结（`1.2qual.csv`）前，务必复查是否含间接身份识别信息。
2. **学生编号 `ppid` 带前导零（如 `001042`），会不会被 Excel 吞掉？**
   工具包在读取时强制使用文本类型，并在 `12_student_regression_ready.xlsx` 中对 `ppid` 显式写入文本单元格格式（`@`）；下游 `examples/retention_modeling/` 同样按字符串读取主键。若需手动用 Excel 打开 CSV，请通过“数据 → 从文本导入”将 ID 列设为文本格式。
3. **为什么我的 1–6 分李克特量表在第 1–7 步被折成了 `Yes`/`No`？**
   默认 `USE_DEFAULT_RECODE = True` 会将常见量表折叠以便管理层快速读图。如需保留原始级别或连续数值，把对应列名加入 `RECODE_EXCLUDE`（`0_1.3recode_options.py`）或 `NUMERIC`（`0_3.0setup_questions.py`）。第 12 步默认从重编码前的 `1.2quan.csv` 读取（`REG_USE_RAW_LIKERT = True`），自动保留完整李克特方差。
4. **为什么 `7.1tableau.xlsx` 里部分行显示 `masked`，部分检验显示 `fisher_mc`？**
   有效人数 `total_n < MASK_N`（默认 `5`）的亚组会自动隐藏比例以保护隐私，并在显著性检验中排除以免单个极小亚组阻断其余大组的比较。其余未屏蔽亚组中，只要出现任意观察或期望频数 `< 5`，即自动从卡方回退至 Fisher 精确检验（2×2 为 `fisher_exact`，R×2 为 `fisher_mc`）。
5. **第 12 步的 `Variable_Dictionary` 里为什么 `survey_completion_rate` 或 `multi_cnt_*` 提示 `High (VIF ≥ 5)`？**
   当所有学生都答完了单选题、缺失差异几乎全部来自多选题时，`survey_completion_rate` 与 `multi_cnt_*` 可能高度线性相关。建模前核查 `Variable_Dictionary` 的 VIF 列，剔除冗余特征或在 `REG_EXCLUDE_COLS` / `REG_COMPOSITES` 中调整即可。
6. **没有安装 Quarto 或 LaTeX 能用吗？**
   完全可以。第 1–7 步、第 12 步与 `examples/retention_modeling/` 只需纯 Python；第 8 步画图只需安装 `survey-assess[viz]`；仅第 9 步渲染 PDF/DOCX 报告和第 10 步渲染 PPTX 幻灯片时需要系统安装 Quarto（PDF 另需 LaTeX）。
7. **同时支持 Alchemer 和 Qualtrics 导出吗？**
   支持。`survey inspect` 同时识别 Alchemer（`选项:题干`）与 Qualtrics（`题干 - 选项` / `题干:选项`）多选题结构。若 Qualtrics 导出表包含第二行题目元信息行（ImportId），放到 `data/` 前先删掉多余表头行即可。
8. **下游留存模型能否同时合并多个学年、多份不同问卷？**
   可以。在 `examples/retention_modeling/config.py` 的 `SURVEY_SOURCES` 中：同份问卷跨学年用**相同 `prefix`**（自动纵向叠加后按 `(ppid, cohort_year)` 匹配），同学年多份不同问卷用**不同 `prefix`**（自动横向合并加前缀）。始终以官方 Enrollment/Retention 表为左表（`how="left"`），保留未作答学生以检验无回答偏差。
9. **如何改一次共享规则让所有本地问卷项目立刻生效？**
   使用可编辑模式安装（`pip install -e ".[all]"`）。之后修改 `helperfunction/0.setup/` 或任意步骤算法并保存，本机全部项目下次运行立即生效。

---

## 参与贡献、功能建议与问题反馈

- 遇到 Bug 或使用疑问？欢迎前往 [GitHub Issues](https://github.com/ZhouLinli/survey-assess/issues) 提交反馈。
- 欢迎提交 Feature Request 或 Pull Request，详情请见 [CONTRIBUTING.md](CONTRIBUTING.md)。

---

## 引用格式（Citation）

如果你在高校评估报告、行业会议（AIR、NEAIR 等）或学术研究中使用了 `survey-assess`，欢迎按如下格式引用：

```bibtex
@software{zhou2026surveyassess,
  author       = {Zhou, Linli},
  title        = {survey-assess: End-to-End Institutional Research Survey Pipeline and Retention Modeling Toolkit},
  year         = {2026},
  version      = {1.1.0},
  url          = {https://github.com/ZhouLinli/survey-assess},
  license      = {MIT}
}
```

## 开源许可（License）

Copyright © 2026 Linli Zhou. 本项目采用 [MIT License](LICENSE) 开源发布。
