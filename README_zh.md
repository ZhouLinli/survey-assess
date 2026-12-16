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

**`survey-assess`** 是一套面向高校机构研究（Institutional Research, IR）与问卷评估同行的端到端开源 Python 工具包——将 Alchemer / Qualtrics 原始问卷导出，一键流转至**带隐私掩码与统计稳健性诊断的 Tableau 宽表（含 95% Wilson 置信区间与 Fisher 精确检验自动回退）**、分组图表与 Word 图册，以及可直接横向合并至校内官方 Enrollment/Retention 数据的**第 12 步学生级回归降维宽表与下游留存预测建模流程**。

---

## 为什么做 `survey-assess`？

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

### 环境要求
- **Python 3.10+** 与 **Git**。
- **可选系统工具（Quarto + LaTeX / TinyTeX）**：仅第 9 步渲染 PDF/DOCX 报告、第 10 步渲染 PPTX 幻灯片时需要；**第 1–8 步（含 PNG 图表与 Word 图册）、第 12 步及下游留存建模均 100% 纯 Python 运行**。

### 安装方式（推荐直接装完整版 `[all]`）

完整版一次性安装核心引擎、第 8 步出图/Word 图册（`[viz]`）以及留存预测建模（`[modeling]`）全部 Python 依赖，后续流程开箱即用，无需再补装任何包：

```bash
# 方式 1：直接从 GitHub 完整安装（推荐普通用户，一步到位）
pip install "survey-assess[all] @ git+https://github.com/ZhouLinli/survey-assess.git"

# 方式 2：本地可编辑安装（推荐机构维护者 / 需使用 local_overrides/ 私有配置）
git clone https://github.com/ZhouLinli/survey-assess.git
cd survey-assess
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[all,dev]"
survey list
```

<details>
<summary><strong>按需轻量安装（仅跑第 1–7 步与第 12 步，暂不出图或建模）</strong></summary>

如果只需要最小依赖（`pandas`、`numpy`、`openpyxl`、`scipy`）：

```bash
pip install "git+https://github.com/ZhouLinli/survey-assess.git"
```

| 可选扩展 | 包含功能 |
|---|---|
| `survey-assess[viz]` | 第 8–10 步 Altair PNG 出图（`altair`、`vl-convert-python`）、Word 图册（`python-docx`）、YAML/Jupyter 依赖。 |
| `survey-assess[modeling]` | 下游留存预测建模（`statsmodels`、`scikit-learn`、`matplotlib`）。 |
| `survey-assess[all]` | 一次性包含 `[viz]` + `[modeling]` 全部扩展。 |

</details>

> **选哪种安装方式？**
> - **GitHub 直接安装**：适合直接套用默认流程（如同时使用 `local_overrides/`，配一条 `export SURVEY_ASSESS_LOCAL_DIR=/path/to/local_overrides` 即可）。
> - **本地可编辑安装（`-e ".[all,dev]"`）**：**强烈推荐**给需要在 `local_overrides/` 存放机构 Logo/PPT 母版/专属重编码规则，或希望修改 `helperfunction/` 后立即对本机所有项目生效的团队使用。
> - 需要核查生效版本或干净升级？请见 [FAQ #3](#常见问题与排错faq--troubleshooting)。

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

全流程按线性 6 步推进，每一步都有明确的输入、命令和检查点：

```text
Step 1 创建项目 → Step 2 扫描表头并配置 → Step 3 开跑前体检 → Step 4 清洗并跑通第 1–3 步
    → Step 5（可选）接入历年数据并匹配题干 → Step 6 输出 Tableau、Word 图册与回归宽表
```

---

### Step 1：创建新项目

在电脑上你想存放调研项目的**任意目录**执行：

```bash
# 方式 A：全新问卷（从内置极简空白模板创建）
survey new 2026_student_survey --raw path/to/raw_export.xlsx
cd 2026_student_survey

# 方式 B：年度复用（继承去年同类项目规则 + 导入今年原始表 + 锁定今年年份）
survey new 2027_student_survey \
  --template path/to/2026_student_survey \
  --raw path/to/2027_raw.csv \
  --year 2027
cd 2027_student_survey
```

- **极简骨架**：仅 ~25 个文件、零冗余空壳脚本，由共享引擎 `helperfunction` 驱动。
- **`--raw`**：自动将原始 `.xlsx` / `.csv` 拷入 `data/` 并写好 `RAW_FILE`（也可之后手动放入 `data/`）。
- **`--year`**：锁定整数 `YEAR` 防止跨年重跑漂移（默认从目录名推断，如目录名与分析年份不一致可显式指定 `--year 2026`）。
- **注意**：后续所有 `survey` 命令都需先 `cd` 进入新建的项目目录后执行。

<details>
<summary><strong>使用 <code>--template</code> 时继承了什么？今年新增变动在哪里改？</strong></summary>

`--template` 采用**“最新包骨架 + 规则字典精准继承”**机制，绝不照搬旧脚本或旧数据：
1. 先用当前安装的最新模板生成项目骨架（保证参数结构最新）。
2. 通过 Python AST 静态读取旧项目 9 个白名单规则文件（`0_1.1`、`0_1.2`、`0_1.3`、`0_3.0`、`0_5.1`、`0_6.2`、`0_7`、`0_8` 与 `step_options.py`），只继承与新版同名且非空的大写配置变量，绝不复制旧 `data/` 与 `output/`。

**增量修改速查表**（往年不变的规则无需重填，仅按今年变动补充）：

| 变动类型 | 修改文件 | 关键配置项 |
|---|---|---|
| 原始文件 / 主键列名 | `src/0.setup/0_0filepath.py` | `RAW_FILE`、`ID` |
| 今年人口名册 / 历史趋势表 | `src/0.setup/0_2population.py`、`0_4history.py` | `POP_FILE`、`HISTORY_FILE`、`QA_MAP_FILE` |
| 新增筛选列 / 列改名 | `src/0.setup/0_1.1kept_col.py` | `RENAME`、`KEEP`、`EXCLUDE` |
| 选项重编码 / 题干改名 | `src/0.setup/0_1.3recode_options.py` | `RECODE`、`RECODE_BY_QUESTION`、`COLUMN_RENAME` |
| 多选 / 数值 / 分节 / 显著性分组 | `0_3.0`、`0_5.1`、`0_7` | `MULTI`、`NUMERIC`、`SECTIONS`、`TEST_GROUPS` |
| 派生变量 / 正向合并 / 回归维度 | 项目根目录 `step_options.py` | `DERIVED_ITEMS`、`POSITIVE_ANSWERS`、`REG_COMPOSITES` |

</details>

---

### Step 2：扫描原始表头并微调配置

```bash
survey inspect
```

该命令只读扫描原始表，在 `output/` 生成两份辅助文件：
- **`output/0_raw_profile.csv`**：全量列的缺失率、唯一值个数与样例值。
- **`output/0_setup_draft.txt`**：自动推断的 `ID`、元数据剔除项、开放题、数值题与多选题组草稿。

对照这两份文件，按需微调 `src/0.setup/` 与 `step_options.py`（如有人口名册表，同时将名册放进 `data/` 并在 `0_2population.py` 填好 `POP_FILE`）。

---

### Step 3：开跑前体检与执行计划预览

每次改完配置，先跑一遍体检，零 `[FAIL]` 再正式执行：

```bash
survey check
survey run --dry-run --through 8
```

---

### Step 4：分阶段清洗并确认今年数据定型（第 1–3 步）

建议先跑完第 1 步确认拆洗与重编码无误，再跑通到第 3 步让今年的题目和选项完全定型：

```bash
survey run --through 1    # 拆洗与重编码：核对 data/1.2qual.csv、1.2quan.csv 与 3.0numeric_candidates.csv
survey run --through 3    # 名册拼接、衍生变量与今年全部百分比计算（不含历史数据）
```

#### 内置前置诊断核查表（`data/*_prep.xlsx`）

在所有容易因配置冲突中断的关键步骤之前，流水线会自动生成诊断核查表，把 **`ERROR` 行自动置顶**，并在 **`suggestion`** 列给出可直接复制粘贴的修复代码。哪怕紧接着的正式步骤因冲突暂停，打开对应的 `*_prep.xlsx` 即可秒级定位并修复：

| 诊断核查表（位于 `data/`） | 对应步骤 | 自动检查内容与修复提示（`flag` + `suggestion`） |
|---|---|---|
| **`1.1_0select_col_prep.xlsx`** | `1.1select_col` 之前 | 按 `PPID_VALUE_PATTERN`（默认 `^P0000`）识别主键 `ppid`、自动剔除平台元数据（`Time Started`/`IP Address`/`Country`/`Is Manager`/`Job Title`/`Source` 等）及多余 ID，提示可加入 `EXCLUDE` 的候选列。 |
| **`1.2_0qualquan_prep.xlsx`** | `1.2qualquan` | 完整记录定性/定量分流依据（`decision`、`reason`、`unique_n`、`unique_ratio`）；结合自述/填空语气（`Please specify`、`self-describe`、`Write In`、`::`）、超长文本与自由文本自动归入 `1.2qual.csv`，同时保护纯勾选列与数值题。 |
| **`1.4_0rename_col_prep.xlsx`** | `1.4rename_col` 之前 | 展示 `old_name` → `after_exact_rename` → `new_name` 与 `sample_values`；自动标出重名题干（如多个 `Other`）或空列名，直接给出 `QUAL_COLUMNS` 或 `COLUMN_RENAME` 修复代码。 |
| **`2.1_2_0merge_gp_prep.xlsx`** | `2.1_2merge_gp` 之前 | 检查名册重名字段、主键重复、缺失合并键、匹配率偏低及未匹配样例（配置 `POP_FILE` 时自动运行）。 |
| **`3.0_0setup_prep.xlsx`** | `3.0_1SETUP_Q` 之前 | 检查 `MULTI`/`NUMERIC` 拼写错误（模糊推荐 `1.5clear_q.csv` 中最相近的真实列名）、数值列非法文本、`ID` 空值及重复提交去重提示。 |
| **`4.1_2map_fullqa.xlsx`** | `4.2update_history` 之前 | 置顶标出未匹配历史题答（`UNMATCHED_HISTORY_QA`）、映射拼写错误（`INVALID_MAPPED_CURRENT_QA`）及**同年份多对一冲突（`DUPLICATE_TARGET_SAME_YEAR`）**并给出修复建议（配置 `HISTORY_FILE` 时自动运行）。 |

> **隐私与剔除列最佳实践**：多余系统 ID（`Response ID`）、直接个资列（`First Name`、`Last Name`，以及未配名册 `POP_FILE` 时的 `Email`）和平台元数据会在第 1.1 步直接剔除，**不会**写入 `1.2qual.csv`（仅存放开放题评论），也不会另存个资副本，最大限度避免 PII 扩散；列名级审计记录保留在 `0_raw_profile.csv` 与 `1.1_0select_col_prep.xlsx` 中。

---

### Step 5（可选）：接入历年历史数据并匹配新旧题干（第 4 步）

> **为什么放在「跑完第 1–3 步之后、第 4 步」最合适？**
> - **没有往年数据时**：直接跳过本步（`0_4history.py` 保持默认 `HISTORY_FILE = None`）。
> - **有往年数据时**：第 4 步才首次读取历史表，且匹配依赖第 1–3 步定型后的本年标准题答（`data/4.0current.xlsx`）。先让第 1–3 步稳定再接历史，程序会自动完成精确匹配与大小写/标点归一化匹配，**只把真正改写或停用的少数题交给你确认**，零返工。

按以下 **4 步** 直接照做：

1. **放入历史表到 `data/` 目录**（支持 `.csv` / `.xlsx`）：
   - **去年也用 `survey-assess`（最省事）**：直接把去年项目的 **`data/4.3merged.csv`** 复制到今年 `data/`（如改名 `history_2025.csv`），格式天生兼容。
   - **其他来源的历史表**：需为**仅含年度总体的汇总表**（切勿把含人口分组的 `4.4full_pct.xlsx` 或 `7.1tableau.xlsx` 当作历史表），支持三种表头（比例写 `0.56` 或 `"56%"` 均可）：
     - `long`：`question, answer, group, percent`（可选 `total_n, count`）
     - `item`：`item, year, prt`
     - `wide`：`item` + 多个四位年份列（如 `2024, 2025`）
2. **修改 `src/0.setup/0_4history.py`（先只填 3 行）**：
   ```python
   HISTORY_FILE = "history_2025.csv"   # 放进 data/ 的文件名
   HISTORY_LAYOUT = "auto"             # 自动识别 long / item / wide
   QA_MAP_FILE = None                  # 第 1 轮留 None，先跑自动匹配
   ```
3. **运行第 1 轮自动匹配，并按结果二选一处理未匹配项**：
   ```bash
   survey run --through 4
   ```
   - **终端直接跑通**：全部历史题已自动匹配完毕，直接跳到 **Step 6**。
   - **若提示存在未匹配项**：流水线在 `4.2` 安全暂停，并在 `data/` 自动生成干活文件（二选一）：
     - **少量未匹配（手工秒填）**：打开 **`data/4.1_2qa_map_template.xlsx`**，参考 `suggested_current_qa` 填入正确的 `current_qa`（今年已停用的旧题留空表示排除），另存为 `data/qa_map.xlsx`。
     - **大量未匹配（AI 直接生成可下载表格）**：把 **`data/4.1_2ai_match_prompt.txt`** 上传给 AI（或全选粘贴）——提示词已内置**“同年份 1 对 1 防冲突规则”**与本年已占用题单，AI 会**直接生成可下载的 `qa_map.xlsx`**（附带 `notes` 列方便扫一眼复核，停用题自动留空）；**下载 `qa_map.xlsx` 后直接拖进本项目 `data/` 文件夹即可**。
4. **回填映射配置并验收**：
   - 打开 **`src/0.setup/0_4history.py`**，把 `QA_MAP_FILE` 改为 `"qa_map.xlsx"`（若是 CSV 则填 `"qa_map.csv"`）。
   - 重新运行 `survey run --through 4`，确认零报错后即可进入 **Step 6** 生成多年趋势表与图表。

<details>
<summary><strong>第 4 步常见报错与一键排错（如同年多个历史行映射到相同题答、年份重复、百分比越界）</strong></summary>

| 报错 / 诊断标志 | 常见原因 | 一步到位处理方式 |
|---|---|---|
| **`4.2` 报错：`同年多个历史行映射到相同题答，须核对分子和分母再合并`**<br/>（`4.1_2map_fullqa.xlsx` 置顶标为 `ERROR: DUPLICATE_TARGET_SAME_YEAR`） | **同一历史年份**里有 2 条及以上 `history_qa` 指向了同一个 `current_qa`（常见于：① AI/手工把未匹配项映射到了一个**同年已被自动匹配占用**的 `current_qa`；② 往年拆成多级选项如 `Strongly Agree` + `Agree`，而今年折成了一个合并项）。<br/>*注：不同年份（如 2024 旧措辞与 2025 新措辞）映射到同一 `current_qa` 是完全合法的，不会冲突。* | 打开 **`data/4.1_2map_fullqa.xlsx`**（报错信息也会直接列出冲突年份与冲突项），按场景处理：<br/>1. **多余项/停用项/旧子项**：在 `data/qa_map.xlsx` 中**仅保留真正 1 对 1 对应的 1 行**，把其余冲突行的 `current_qa` **留空**（显式排除）后重跑。<br/>2. **往年未折叠李克特选项想合并**：不能直接把两行百分比硬映射成同一题；若确认它们来自**同一道单选题且分母 `total_n` 完全一致**，请先在源历史表中合并为一行（分子 `count` 相加、`total_n` 不变、重算 `percent`）后再运行；若分母不同或属多选题，请留空排除以免口径失真。 |
| **`4.1_1` 报错：`历史源文件自身存在重复的 (年份, history_qa) 行`** | 历史表本身在同一年度出现重复题答（最常见：误把含人口分组的 `4.4full_pct.xlsx` 或 `7.1tableau.xlsx` 当成 `HISTORY_FILE`）。 | 改用仅含年度总体的历史汇总表（如去年 `data/4.3merged.csv`），或先去重/筛除人口分组行。 |
| **`4.1_2` 标为 `ERROR: INVALID_MAPPED_CURRENT_QA`** 或 **`QA_MAP_FILE 含重复 history_qa`** | 映射表中填了不存在于本年 `data/4.0current.xlsx` 的字符串，或同一条 `history_qa` 写了多行。 | 查看 `data/4.1_2map_fullqa.xlsx` 的 `suggestion` 列，改为本年精确原文或留空排除，并删除映射表重复行。 |
| **`4.2` 报错：`历史百分比应为 0 到 1 的比例`** | 历史表中比例写成了裸数字 `56`（而非 `0.56` 或 `"56%"`）。 | 将比例列除以 100 转为 `0–1` 小数（或加上 `%` 号）后重跑。 |
| **`4.3` 报错：`题答与年份重复`** | 历史表里已经包含今年年份，或 `src/0.setup/0_0filepath.py` 里的 `YEAR` 忘改导致与去年重号。 | 核对 `0_0filepath.py` 中的 `YEAR` 是否为今年整数，或从历史表中删除本年行。 |

</details>
---

### Step 6：导出 Tableau 宽表、分组图表 / Word 图册与回归宽表

```bash
survey run --through 7    # 产出 output/7.1tableau.xlsx（小样本掩码 + Wilson 95% 区间 + Fisher 回退）
survey run --through 8    # 产出各分组 Altair PNG 图表 + Word 图册（report_for_<group>.docx）
survey reg-prep           # 可选（第 12 步）：产出 output/12_student_regression_ready.xlsx
survey status             # 随时查看已生成文件清单与下一步建议
```

- **第 8 步分组图册输出结构**（模板默认已开启 `CHARTS = True`、`AUTO_CHART_DEMO_GROUPS = True` 与 `CHART_DOC = True`）：
  - `output/overall/`：总体 PNG 图表 + `report_for_overall.docx`
  - `output/year/`：历年趋势 PNG 图表 + `report_for_year.docx`
  - `output/<人口或交叉分组>/`：为每个有效人口/交叉分组自动生成的对比图 + `report_for_<group>.docx`（可在 `src/0.setup/0_8viz.py` 自定义 `CHART_GROUPS` 或关闭自动分组）
- **第 12 步回归宽表两轮用法**：第 1 轮运行 `survey reg-prep` 后，打开 `output/12_student_regression_ready.xlsx` 查看 `PCA_Loadings` 与 `Encoding_Audit`；在 `step_options.py` 确认命名清晰的 `REG_COMPOSITES` 后重跑 `survey reg-prep` 导出定稿。
- **可选：衔接下游留存预测建模（`examples/retention_modeling/`）**：
  1. 将校内官方 Enrollment/GPA/Retention 主表放入 `examples/retention_modeling/data/`。
  2. 在 `examples/retention_modeling/config.py` 中配置 `SURVEY_SOURCES` 指向 `../2026_student_survey/output/12_student_regression_ready.xlsx`（同份问卷跨学年用**相同 `prefix`** 纵向叠加；同学年多份不同问卷用**不同 `prefix`** 横向合并）。
  3. 执行 `python examples/retention_modeling/run_retention.py --check`，通过后运行 `python examples/retention_modeling/run_retention.py`。

---

## Python API 调用示例（Jupyter Notebook / 脚本）

```python
import pandas as pd
import survey_assess as sa

# A. 直接以函数方式驱动整个项目
sa.inspect_raw("./2026_student_survey")
sa.check_project("./2026_student_survey")
sa.run_pipeline("./2026_student_survey", through=8)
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
├── survey_assess/                  # 全局 CLI (`survey`) 与高阶 Python API
│   ├── cli.py                      # 命令行入口：new, inspect, check, run, reg-prep, status, demo, list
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

### 机构私有配置定制（单仓库 + `.gitignore` 隔离 `local_overrides/`）

把本机构的私有 Logo、PPT 母版、专属重编码规则与内部笔记放进仓库根目录 **`local_overrides/`**，即可在单个仓库中同步开源更新，同时零泄露风险（详见 [`local_overrides/README.md`](local_overrides/README.md)）：

| 定制需求 | 推荐本地私有覆写位置（自动生效、永不入 Git） | 单项目 / 共享备选方式 |
|---|---|---|
| **PDF 报告机构 Logo / 模板** | `local_overrides/assets/IR.png`（及可选 `report.tex`），第 9 步自动优先加载 | 在 `step_options.py` 设 `PDF_TEMPLATE` |
| **PPT 幻灯片母版** | `local_overrides/assets/reference.pptx`，第 10 步自动优先加载 | 在 `step_options.py` 设 `REFERENCE_PPTX` |
| **机构专属重编码规则 / 历史 Profile** | 复制 `recode_rules.example.py` 为 `local_overrides/recode_rules.py`，定义 `LOCAL_RULES` / `LOCAL_PROFILES` | 在项目 `0_1.3recode_options.py` 设 `RECODE` |
| **内部操作笔记 / 机构专属 Prompt** | 放入 `local_overrides/notes/`，本地随时查阅且永不被 Git 追踪 | 通用脱敏笔记位于 `helperfunction/` |
| **扩展答案与分组显示顺序** | `helperfunction/0.setup/0_5.1nameOrder_sec.py` 的 `ANSWER_ORDER` / `GROUP_ORDER` | 在项目同名文件中覆盖 |
| **调整隐私阈值与显著性开关** | `helperfunction/0.setup/0_7tableau.py` 的 `MASK_N`、`WILSON_UNSTABLE_PP`、`USE_FISHER_FALLBACK` | 在项目同名文件中覆盖 |
| **单步覆写算法** | 在项目内新建 `src/<对应步骤路径>.py` 并定义 `def run(p): ...` | 管线自动优先执行并标注 `[local]` |

> **日常私有文件与 `.gitignore` 提示**：
> - `local_overrides/*`（除 `README.md` 与 `recode_rules.example.py`）和 `examples/**/data|output/*` 均已默认忽略，日常放入新私有文件无需改 `.gitignore`。
> - 仅在 `local_overrides/` **之外**新建私有目录时，才需在根目录 `.gitignore` 末尾追加路径（若文件此前已被 Git 追踪，先执行 `git rm --cached <文件路径>` 再提交）。
> - 运行 `survey check` 可查看当前生效的 `local_overrides/` 项；推送前顺手跑 `git status -uall` 核查，切勿对私有目录使用 `git add -f`。

---

## 常见问题与排错（FAQ & Troubleshooting）

1. **为什么只跑 `--through 7` 时 `output/` 里没有 `.docx` 图册？或第 8 步报错缺少 `vl-convert-python` / `python-docx`？**
   PNG 图表与 Word 图册（`output/<group>/report_for_<group>.docx`）都在 **第 8 步** 生成，请运行 `survey run --through 8`（新项目模板默认已设 `CHARTS = True`）。如果你安装时用的是推荐的完整安装（`[all]`），第 8 步开箱即用；仅在当初选择了轻量核心安装时，才需补装可视化扩展：`pip install "survey-assess[viz]"`（若旧项目里被手动改过，请一并确认 `src/0.setup/0_0filepath.py` 中 `CHARTS = True`）。
2. **重跑第 8 步时，旧图片会残留吗？会不会把我已有的 `.docx` 或 `.xlsx` 删掉？**
   不会。默认 `CLEAR_OLD_CHART_IMAGES = True`（见 `src/0.setup/0_8viz.py`），每次重跑第 8 步时**仅清除对应输出子目录里上一次残留的 `.png` / `.jpg` / `.jpeg` 图片**，绝不删除 `.docx`、`.xlsx` 或 `.pdf` 文件。
3. **如何核查当前生效的 `survey-assess` 版本与源码路径，或干净升级？**
   在多虚拟环境 / Conda 环境下，可用以下命令核实当前激活路径：
   ```bash
   pip show survey-assess
   which survey
   python -c "import survey_assess as sa, helperfunction as hf; print('version:', sa.__version__); print('pkg:', sa.__file__); print('helper:', hf.__file__); print('overrides:', hf.describe_active_local_overrides())"
   ```
   若指向旧路径或需要干净升级，先执行 `pip uninstall -y survey-assess`，再重新运行安装命令即可。
4. **运行 `survey` 或留存 Demo 会不会不小心把真实学生数据提交到 GitHub？**
   不会。仓库根目录及每个新建项目的 `.gitignore` 均已默认忽略 `data/*`、`output/*`、`examples/**/data/*`、`examples/**/output/*` 与 `local_overrides/*`。**切勿使用 `git add -f` 强行提交真实学生 PII**；对外发布开放题总结（`1.2qual.csv`）前，务必复查是否含间接身份识别信息。
5. **学生编号 `ppid` 带前导零（如 `001042`），会不会被 Excel 吞掉？**
   工具包在读取时强制使用文本类型，并在 `12_student_regression_ready.xlsx` 中对 `ppid` 显式写入文本单元格格式（`@`）；下游 `examples/retention_modeling/` 同样按字符串读取主键。若需手动用 Excel 打开 CSV，请通过“数据 → 从文本导入”将 ID 列设为文本格式。
6. **为什么我的 1–6 分李克特量表在第 1–7 步被折成了 `Yes`/`No`？第 12 步会受影响吗？**
   默认 `USE_DEFAULT_RECODE = True` 会将常见量表折叠以便管理层快速读图。如需保留原始级别或连续数值，把对应列名加入 `RECODE_EXCLUDE`（`0_1.3recode_options.py`）或 `NUMERIC`（`0_3.0setup_questions.py`）。第 12 步默认从重编码前的 `1.2quan.csv` 读取（`REG_USE_RAW_LIKERT = True`），不会受折叠影响，自动保留完整李克特方差。
7. **为什么 `7.1tableau.xlsx` 里部分行显示 `masked`，部分检验显示 `fisher_mc`？**
   有效人数 `total_n < MASK_N`（默认 `5`）的亚组会自动隐藏比例以保护隐私，并在显著性检验中排除以免单个极小亚组阻断其余大组的比较。其余未屏蔽亚组中，只要出现任意观察或期望频数 `< 5`，即自动从卡方回退至 Fisher 精确检验（2×2 为 `fisher_exact`，R×2 为 `fisher_mc`）。
8. **第 12 步的 `Variable_Dictionary` 里为什么 `survey_completion_rate` 或 `multi_cnt_*` 提示 `High (VIF ≥ 5)`？**
   当所有学生都答完了单选题、缺失差异几乎全部来自多选题时，`survey_completion_rate` 与 `multi_cnt_*` 可能高度线性相关。建模前核查 `Variable_Dictionary` 的 VIF 列，剔除冗余特征或在 `REG_EXCLUDE_COLS` / `REG_COMPOSITES` 中调整即可。
9. **没有安装 Quarto 或 LaTeX 能用吗？**
   完全可以。第 1–8 步（含 PNG 图表与 Word `.docx` 图册）、第 12 步与 `examples/retention_modeling/` 均 100% 纯 Python 运行；仅第 9 步渲染 PDF/DOCX 报告和第 10 步渲染 PPTX 幻灯片时需要系统安装 Quarto（PDF 另需 LaTeX）。
10. **同时支持 Alchemer 和 Qualtrics 导出吗？**
    支持。`survey inspect` 同时识别 Alchemer（`选项:题干`）与 Qualtrics（`题干 - 选项` / `题干:选项`）多选题结构。若 Qualtrics 导出表包含第二行题目元信息行（ImportId），放到 `data/` 前先删掉多余表头行即可。
11. **下游留存模型能否同时合并多个学年、多份不同问卷？**
    可以。在 `examples/retention_modeling/config.py` 的 `SURVEY_SOURCES` 中：同份问卷跨学年用**相同 `prefix`**（自动纵向叠加后按 `(ppid, cohort_year)` 匹配），同学年多份不同问卷用**不同 `prefix`**（自动横向合并加前缀）。始终以官方 Enrollment/Retention 表为左表（`how="left"`），保留未作答学生以检验无回答偏差。
12. **如何改一次共享规则让所有本地问卷项目立刻生效？**
    使用可编辑模式安装（`pip install -e ".[all,dev]"`）。之后修改 `helperfunction/0.setup/` 或任意步骤算法并保存，本机全部项目下次运行立即生效。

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
