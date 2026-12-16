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

> **我应该选哪种安装方式？**
> - **直接从 GitHub 安装（`pip install "git+..."`）**：适合直接使用默认流程的用户（若需配合 `local_overrides/`，请额外配置 `export SURVEY_ASSESS_LOCAL_DIR=/path/to/local_overrides`）。
> - **本地可编辑安装（`pip install -e ".[all,dev]"`）**：**强烈推荐**给需要在本仓库 `local_overrides/` 中存放机构 Logo/PPT 母版/专属重编码规则，或希望修改 `helperfunction/` 后立即对所有项目生效的维护者与团队使用。

### 核查当前安装版本与生效路径

如果你之前安装过旧版本，或在多个 Conda / venv 虚拟环境间切换，可用以下命令确认当前实际生效的版本与源码路径：

```bash
pip show survey-assess
which survey
python -c "import survey_assess as sa, helperfunction as hf; print('version:', sa.__version__); print('pkg:', sa.__file__); print('helper:', hf.__file__); print('overrides:', hf.describe_active_local_overrides())"
```

如发现仍指向旧目录或需要干净升级到最新版，先卸载再重装即可：

```bash
pip uninstall -y survey-assess
# 随后重新执行上面的 GitHub 安装命令，或在本地仓库根目录执行 pip install -e ".[all,dev]"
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

### 第 1 步：一键创建干净的新项目

在电脑上你想存放调研项目的**任意目录**执行：

```bash
# 方式 A：从内置极简空白模板创建全新问卷项目
survey new 2026_student_survey --raw path/to/raw_export.xlsx
cd 2026_student_survey

# 方式 B：复用去年同类项目配置 + 导入今年原始数据 + 锁定今年年份
survey new 2027_student_survey \
  --template path/to/2026_student_survey \
  --raw path/to/2027_raw.csv \
  --year 2027
cd 2027_student_survey
```

- **自动复制内置极简骨架**：仅 ~25 个文件、零冗余空壳脚本，所有步骤直接由共享引擎 `helperfunction` 驱动。
- **年度周期性问卷一键复用（`--template`）**：对于每年重复开展的同类调研（例如年度学生满意度、校园氛围、新生体验调查），无需从空白模板重新填写 `RECODE`、`COLUMN_RENAME`、`SECTIONS` 或 `step_options.py`，直接用 `--template` 指定去年项目目录即可。
- **自动导入原始表（`--raw`）**：传入 `--raw` 时自动将 `.xlsx` / `.csv` 原始文件拷入 `data/` 并写好 `RAW_FILE`（也支持建完项目后手动放进 `data/`）。
- **自动锁定年份（`--year`）**：自动从项目名识别并锁定整数 `YEAR`（防止跨年重跑发生年份漂移）；若项目名年份与实际分析年份不一致（例如文件夹含 `2027` 但分析的是 `2026` 年问卷），直接用 `--year 2026` 显式覆盖。
- **注意**：后续所有 `survey` 命令都必须先 `cd` 进入新建的项目文件夹后再执行。

#### `--template` 的运行逻辑与规则配置说明

使用 `survey new <新项目名> --template <往年项目路径>` 创建新项目时，程序采用**“最新包骨架 + 规则字典精准继承”**的两步机制，而不是整目录照搬旧项目：

1. **先用 `survey-assess` 内置最新模板搭建项目骨架**：确保 `0_0filepath.py`、`run.py`、`step_options.py` 参数结构与文档均为最新版本，绝不会因旧项目缺少新参数或遗留旧路径而报错。
2. **再对旧项目的 9 个白名单规则文件做 Python AST 静态解析**（`0_1.1`、`0_1.2`、`0_1.3`、`0_3.0`、`0_5.1`、`0_6.2`、`0_7`、`0_8` 与 `step_options.py`，不执行旧代码）：只提取与新版**变量名一致且非空**的大写配置变量写入新项目，完整保留新版模板的新增参数与注释，且绝不复制旧项目的 `data/` 与 `output/`。

**用了 `--template` 后，什么时候还需要手动改字典？在哪里改？**
往年不变的题目规则已经自动继承，你只需针对**今年的新变动**做增量修改：

- **原始文件与主键（`src/0.setup/0_0filepath.py`）**：若建项目时未传 `--raw`，填入今年 `data/` 下的 `RAW_FILE`；若主键不是 `'ppid'`，修改 `ID`。
- **年度人口名册与历史表（`src/0.setup/0_2population.py` / `0_4history.py`）**：按需填入今年的人口名册表（`POP_FILE`）和历史趋势表（`HISTORY_FILE`、`QA_MAP_FILE`）文件名（年度数据路径不会自动照搬去年）。
- **原始列筛选与主键改名（`src/0.setup/0_1.1kept_col.py`）**：编辑 `RENAME` / `KEEP` / `EXCLUDE`：
  ```python
  RENAME = {
      "Response ID": "ppid",
      # 在已继承的旧规则下方，继续追加今年新增的列名映射
  }
  ```
- **选项重编码与解决重名题干（`src/0.setup/0_1.3recode_options.py`）**：如第 1.4 步报错 `重名题干`（例如两道题清理后都叫 `"Other"`），编辑 `COLUMN_RENAME` / `RECODE` / `RECODE_BY_QUESTION`：
  ```python
  COLUMN_RENAME = {
      # 往年继承过来的规则会保留在这里，直接按需增删改即可
      "原始重名列1": "Other_Academic",
      "原始重名列2": "Other_Support",
  }
  ```
- **多选题组 / 数值题 / 分节顺序 / 分组标签**：分别在 `0_3.0setup_questions.py`（`MULTI`、`NUMERIC`）、`0_5.1nameOrder_sec.py`（`SECTIONS`）、`0_7tableau.py`（`TEST_GROUPS`、`GROUP_LABELS` 等）中直接增改对应字典条目。
- **派生变量、正向合并与回归维度**：在项目根目录 `step_options.py` 中直接编辑对应字典或列表。

---

### 第 2 步：只读扫描原始表头（生成配置草稿）

```bash
survey inspect
```

对照导出的 `output/0_raw_profile.csv`（全量列画像）与 `output/0_setup_draft.txt`（配置草稿），核对唯一 ID 列、元数据列、开放题、数值题与多选题组后再微调配置。

---

### 第 3 步：修改完成后务必先体检再预览执行计划

```bash
survey check
survey run --dry-run --through 7
```

---

### 第 4 步：分阶段运行与检查点复核

```bash
survey run --through 1    # 核对 data/1.2qual.csv、1.2quan.csv 与 3.0numeric_candidates.csv
survey run --through 7    # 产出 output/7.1tableau.xlsx（含小样本掩码 + Wilson 95% 区间 + Fisher 回退）
survey run --through 8    # 产出 Altair 图表 + Word 图册（需先在 0_0filepath.py 设 CHARTS = True）
survey reg-prep           # 第 12 步（第 1 轮看 PCA/α 草稿；第 2 轮确认 step_options.py 的 REG_COMPOSITES 导出定稿）
survey status             # 查看当前产出进度与下一步建议
```

#### 内置前置诊断核查表（`data/*_prep.xlsx`）

在所有容易因配置冲突中断的关键步骤之前，流水线都会自动生成一份带 **`flag`**（`ERROR` 自动置顶）和 **`suggestion`**（可直接复制的修复建议）的诊断核查表。即便紧接着的正式步骤因配置冲突中断，核查表也已保存在 `data/` 中，打开即可秒级定位并修复：

| 诊断核查表（位于 `data/`） | 执行位置（紧邻前一步） | 自动标出的 `flag` 与 `suggestion` |
|---|---|---|
> **隐私与剔除列 Best Practice**：多余系统 ID（`Response ID`）、直接标识符/个资列（`First Name`、`Last Name`，以及未配置名册 `POP_FILE` 时的 `Email`）和平台无价值元数据（`Time Started`、`IP Address`、`Country`、`Is Manager`、`Job Title`、`Source` 等）**建议直接剔除，不要写入 `1.2qual.csv`（开放题评论专用）也不要另建 Excel 留存个资副本**，以减少敏感数据扩散；列名级审计记录留在 `0_raw_profile.csv` 与 `1.1_0select_col_prep.xlsx` 中即可。

| **`1.1_0select_col_prep.xlsx`** | `1.1select_col.py` 之前 | 自动按 `PPID_VALUE_PATTERN`（默认 `^P0000`，其他机构可在 `0_1.1kept_col.py` 覆盖）识别 `ppid`、自动剔除平台稀疏元数据（`Time Started`/`IP Address`/`Is Manager`/`Job Title`/`Source` 等）及多余唯一 ID，并提示仍可加进 `EXCLUDE` 的候选列。 |
| **`1.2_0qualquan_prep.xlsx`** | `1.2qualquan.py` | 定性/定量分流核查表（`decision`、`reason`、`unique_n`、`unique_ratio`）；综合题干自述/填写语气（`Please specify`、`self-describe`、`Write In`、`::`）、超长文本与非数值自由文本（`>10` 个任意取值或小样本多词句）自动归入 `1.2qual.csv`，同时保护纯勾选列与数值题。 |
| **`1.4_0rename_col_prep.xlsx`** | `1.4rename_col.py` 之前 | 完整输出 `old_name` → `after_exact_rename` → `new_name` 与 `sample_values` 一览表；自动标出重名题干（如多个 `Other`）或空列名，直接给出 `QUAL_COLUMNS` / `COLUMN_RENAME` 修复代码。 |
| **`2.1_2_0merge_gp_prep.xlsx`** | `2.1_2merge_gp.py` 之前 | 名册与问卷字段重名、名册主键重复、缺失合并键、匹配率偏低及未匹配样例（配置 `POP_FILE` 时自动运行）。 |
| **`3.0_0setup_prep.xlsx`** | `3.0_1SETUP_Q.py` 与 `3.0_3dedupppid.py` 之前 | `MULTI`/`NUMERIC` 列名找不到（自动模糊推荐 `1.5clear_q.csv` 中最接近的真实列名）、数值列含非法文本、`ID` 缺失/空值及重复提交去重提示。 |
| **`4.1_2map_fullqa.xlsx`** | `4.2update_history.py` 之前 | 标出未匹配的历史题答，并自动模糊推荐本年最相近的 `current_qa` 供填入 `QA_MAP_FILE`（配置 `HISTORY_FILE` 时自动运行）。 |

<details>
<summary><strong>排查示例：遇到 <code>1.4 重名题干：['Other', 'Other']</code> 怎么办？</strong></summary>

1. 直接打开 **`data/1.4_0rename_col_prep.xlsx`**——所有冲突行已经按 `flag = ERROR: DUPLICATE_NEW_NAME` 自动排在最前面，并同时展示 `old_name`、`new_name` 和 `sample_values`（一眼看出是不是开放填空题）。
2. 直接按 **`suggestion`** 列修改：
   - 如果它们其实是开放填空题（如 `Other (please specify)`），把 `old_name` 加入 `src/0.setup/0_1.2name_qual.py` 的 `QUAL_COLUMNS`；
   - 如果需要保留为定量题，把建议的键值对复制进 `src/0.setup/0_1.3recode_options.py` 的 `COLUMN_RENAME`。
3. 保存后执行 `survey check && survey run --through 1` 验证通过。

</details>


#### 如何接入历年历史数据并匹配新旧题干（第 4 步）

1. **放哪里**：将往年历史数据表放到本项目的 **`data/`** 目录中（支持 `.csv` / `.xlsx`）。
   - **最快复用方式**：去年用 `survey-assess` 跑出的 **`data/4.3merged.csv`** 可直接复制到今年项目的 `data/` 目录作为历史表（它就是标准的 `"long"` 格式，包含 `question, answer, group, percent, total_n, count`）。
   - 也支持 `"item"` 格式（`item, year, prt`）、`"wide"` 格式（`item` + 多个四位年份列）或设 `HISTORY_LAYOUT = "auto"` 自动识别；比例支持 `0–1` 小数或 `"56%"` 字符串。
2. **改配置**：打开 **`src/0.setup/0_4history.py`** 填入文件名：
   ```python
   HISTORY_FILE = "lastyear_4.3merged.csv"   # 位于本项目 data/ 目录下
   HISTORY_LAYOUT = "long"                   # 或 "auto" / "item" / "wide"
   QA_MAP_FILE = None                        # 第一轮先留 None，跑一次看自动匹配结果
   ```
3. **运行并自动匹配**：执行 `survey run --through 4`：
   - 第 `4.1_2` 步会自动执行**精确匹配 + 大小写/空格/标点归一化唯一匹配**。
   - 若仍有少量往年改写或停用的题目未匹配，流水线会安全中断，并在 `data/` 中自动导出 3 个文件：
     - **`data/4.1_2map_fullqa.xlsx`**：带 `flag`、`suggested_current_qa`（模糊推荐）与 `similarity` 的诊断表；
     - **`data/4.1_2qa_map_template.xlsx`**：可直接编辑的映射模板表（未匹配行的 `current_qa` 已留空，直接把正确的 `current_qa` 填进去即可；确认已停用的往年题保持空白即表示显式排除）；
     - **`data/4.1_2ai_match_prompt.txt`**：若未匹配项较多，可直接全选复制粘贴给 AI，严格按原大小写生成两列 `history_qa` / `current_qa` 映射表。
4. **回填映射并重跑**：把填好的映射表保存为 `data/map_history_qa_current_qa.xlsx`，在 `src/0.setup/0_4history.py` 中设置 `QA_MAP_FILE = "map_history_qa_current_qa.xlsx"`，重新运行 `survey run --through 8` 即可生成多年趋势表与图表。

#### 如何生成分组图表与 Word 图册（第 8 步 `output/<group>/report_for_<group>.docx`）

- **为什么只跑 `--through 7` 时 `output/` 里没有 `.docx`**：图表与 Word `.docx` 图册都在 **第 8 步** 生成。请先安装可视化扩展（`pip install "survey-assess[viz]"`），确认 `src/0.setup/0_0filepath.py` 中 `CHARTS = True`，然后执行：
  ```bash
  survey run --through 8
  ```
- **分组输出目录结构**：默认在 `output/` 下同时生成：
  - `output/overall/`（含 PNG 图表 + `report_for_overall.docx`）
  - `output/year/`（含历年趋势 PNG 图表 + `report_for_year.docx`）
  - `output/<人口或交叉分组>/`（`AUTO_CHART_DEMO_GROUPS = True` 时自动为每个人口/交叉分组生成独立目录的对比图 + `report_for_<group>.docx`；可在 `src/0.setup/0_8viz.py` 自定义 `CHART_GROUPS` 或关闭自动分组）
- **旧图片自动清理（保留 `.docx`）**：默认 `CLEAR_OLD_CHART_IMAGES = True`，每次重跑第 8 步时**仅清除上一次残留的 `.png` / `.jpg` / `.jpeg` 图片**，绝不删除你已生成的 `.docx`、`.xlsx` 或 `.pdf` 文件。
---

### 第 5 步：衔接下游留存回归建模（`examples/retention_modeling/`）

- 将校内官方 Enrollment/GPA/Retention 主表放入 `examples/retention_modeling/data/`。
- 修改 `examples/retention_modeling/config.py` 中的 `SURVEY_SOURCES`，指向 `../2026_student_survey/output/12_student_regression_ready.xlsx`：
  - **多学年同一份问卷纵向叠加**：设为**相同的 `prefix`**（如 `"entry_survey"`），自动纵向拼接后按 `(ppid, cohort_year)` 左连接。
  - **同学年多份不同问卷横向合并**：设为**不同的 `prefix`**（如 `"entry_survey"` 与 `"end_of_year"`），自动加前缀防重名。
- 执行 `python examples/retention_modeling/run_retention.py --check`，通过后运行 `python examples/retention_modeling/run_retention.py`。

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

#### 日常私有文件使用方式与 `.gitignore` 维护说明

- **日常使用无需修改 `.gitignore`**：仓库根目录 `.gitignore` 已默认屏蔽 `local_overrides/*`（仅放行公开说明 `local_overrides/README.md` 与示例模板 `local_overrides/recode_rules.example.py`），同时也屏蔽了 `examples/**/data/*` 与 `examples/**/output/*`。
- **新增私有笔记/资产放哪里**：新写的任何机构内部笔记、备忘录、Prompt 直接存入 `local_overrides/notes/`；机构 Logo 与母版放入 `local_overrides/assets/`；机构专属重编码规则写入 `local_overrides/recode_rules.py`。本地可随时查阅并自动生效，且永远不会被 `git push` 或 `pip wheel` 打包。
- **推送前快速核查**：每次 `git commit` / `git push` 前顺手执行 `git status -uall`，确认 `local_overrides/` 下没有出现你的私有文件；**切勿**对私有目录执行 `git add -f`。
- **什么时候才需要更新 `.gitignore`、怎么改**：只有当你在 `local_overrides/` **之外**额外新建了私有文件或目录时，才需要打开仓库根目录 `.gitignore` 在末尾追加对应路径（例如追加一行 `my_private_folder/`）。如果某个文件在加入 `.gitignore` 之前已经被 Git 追踪过，需先执行 `git rm --cached <文件路径>`（只移出 Git 追踪，不删除本地文件）再提交，新的忽略规则才会生效。

---

## 常见问题与排错（FAQ & Troubleshooting）

1. **运行 `survey` 或留存 Demo 会不会不小心把真实学生数据提交到 GitHub？**
   不会。仓库根目录 `.gitignore` 与每个新建项目的 `.gitignore` 均已默认忽略 `data/*`、`output/*`、`examples/**/data/*`、`examples/**/output/*`（仅保留 `.gitkeep`），以及 `local_overrides/*`（仅保留 `README.md` 与 `recode_rules.example.py`）。**切勿使用 `git add -f` 强行提交真实学生 PII**；对外发布开放题总结（`1.2qual.csv`）前，务必复查是否含间接身份识别信息。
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
  version      = {1.3.0},
  url          = {https://github.com/ZhouLinli/survey-assess},
  license      = {MIT}
}
```

## 开源许可（License）

Copyright © 2026 Linli Zhou. 本项目采用 [MIT License](LICENSE) 开源发布。
