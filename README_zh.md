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
<summary><strong>点击展开：按需轻量安装（仅跑第 1–7 步与第 12 步，暂不出图或建模）</strong></summary>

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
> - 需要核查生效版本或干净升级？请见 [FAQ #7](#常见问题与排错faq--troubleshooting)。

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

## Step-by-Step 真实问卷操作手册（编号与 `src/`、`data/` 严格一致）

主流程编号与项目内的 **`src/0.setup/0_*`、`data/1.*–8.*`、`src/9pdf–11qual`、`output/12_*` 以及 `survey run --through N` 一一对应**，日常照着命令跑即可，细节与排错按需点击展开：

```text
Step 0     初始化、扫描配置与体检          → src/0.setup/ & output/0_*
Step 1–3   数据拆洗、名册拼接与本年统计    → data/1.*–3.*          (survey run --through 1 / --through 3)
Step 4     [可选] 历年数据接入与题干匹配   → 0_4history.py & data/4.* (survey run --through 4)
Step 5–8   Tableau 宽表与分组图册          → output/7.1* & output/<group>/ (survey run --through 7 / --through 8)
Step 9–11  [可选] 正式报告 / PPT / 质性    → src/9pdf–11qual       (survey run --through 9 / --through 10)
Step 12    [可选] 回归宽表与留存预测       → output/12_*           (survey reg-prep)
```

---

### Step 0：项目初始化、扫描配置与开跑体检（`src/0.setup/`、`output/0_*`）

#### 0.1 创建项目
在电脑上你想存放调研项目的**任意目录**执行（新建后先 `cd` 进入项目目录）：

```bash
# 方式 A：全新问卷（从内置极简模板创建）
survey new 2026_student_survey --raw path/to/raw_export.xlsx
cd 2026_student_survey

# 方式 B：年度复用（继承去年同类项目规则 + 导入今年原始表 + 锁定今年年份）
survey new 2027_student_survey \
  --template path/to/2026_student_survey \
  --raw path/to/2027_raw.csv \
  --year 2027
cd 2027_student_survey
```

> 自动生成约 25 个文件的极简骨架（零空壳脚本；若目标目录已存在会自动中止不覆盖）。建项目时忘了传 `--raw` / `--year` / `--template`，后续随时可按下方折叠指引补上。

<details>
<summary><strong>点击展开：忘了加 <code>--raw</code> / <code>--year</code> / <code>--template</code> 怎么补？以及 <code>--template</code> 继承机制</strong></summary>

**建项目时漏传参数怎么补？**
- **忘了 `--raw`（或后续替换更新版原始表）**：把 `.xlsx` / `.csv` 放入 **`data/`**，在 **`src/0.setup/0_0filepath.py`** 改 `RAW_FILE = "你的文件名.xlsx"`（多 Sheet 同步改 `SHEET = "工作表名"`），再跑 `survey inspect && survey check`。
- **忘了 `--year`（或目录名与调研年份不同）**：在 **`src/0.setup/0_0filepath.py`** 把 `YEAR` 改为固定整数（如 `YEAR = 2026`，防止跨年重跑漂移）。
- **忘了 `--template`**：
  - *还没改新目录*：删掉刚建的空目录，补上 `--template` 重跑一次 `survey new` 最快。
  - *已放入数据或已开始修改*：新建一个带 `--template` 的新目录（如 `2027_student_survey_v2`）并把 `data/` 拷过去；或直接从去年 `src/0.setup/` 复制所需规则字典（`RECODE`、`MULTI`、`SECTIONS`、`TEST_GROUPS` 及 `step_options.py`），**切勿覆盖今年的 `0_0filepath.py`**。

**`--template` 的“最新骨架 + 白名单继承”机制：**
1. 始终基于当前安装的最新版模板搭建骨架（绝不带入旧脚本或旧 `data/`、`output/`）。
2. 通过 Python AST 静态解析旧项目 9 个白名单规则文件（`0_1.1`、`0_1.2`、`0_1.3`、`0_3.0`、`0_5.1`、`0_6.2`、`0_7`、`0_8`、`step_options.py`），仅继承同名且非空的大写规则变量；年度文件（`0_0filepath.py`、`0_2population.py`、`0_4history.py`）需按今年数据填写。

</details>

#### 0.2 扫描原始表并按需配置

```bash
survey inspect
```

该命令只读扫描原始表并在 `output/` 导出列画像与配置草稿（`0_raw_profile.csv`、`0_setup_draft.txt`）；对照微调本项目需改的 `src/0.setup/` 文件（未改项全部自动使用 `helperfunction` 共享默认值），完成后直接进入 **0.3 体检**。

<details>
<summary><strong>点击展开：<code>output/0_*</code> 草稿说明 &amp; 新建项目逐文件操作手册一览表</strong></summary>

- **`output/0_raw_profile.csv`**：全量原始列的缺失率、唯一值个数与样例值。
- **`output/0_setup_draft.txt`**：自动推断的 `ID`、元数据剔除项、开放题、数值题与多选题组配置草稿。

| 项目内文件路径 | 对应 Step | 文件作用 | 你需要做什么（Action） |
|---|---|---|---|
| `src/0.setup/0_0filepath.py` | 全局总控 | 原始文件名、年份、主键名与各阶段开关 | **必查**：确认 `RAW_FILE`、`YEAR`（锁定整数）、`ID`；按需开启 `CHARTS`（默认 `True`）、`REPORT_FORMATS`、`SLIDES`、`REG_PREP`。 |
| `src/0.setup/0_1contact.py` | Step 1（催填） | *可选*：发放期间生成未作答催填名单 | 仅在催填阶段填写 `CONTACT_ROSTER` / `CONTACT_RESPONSES`；平时分析留 `None` 跳过。 |
| `src/0.setup/0_1.1kept_col.py` | Step 1.1 | 控制保留/剔除原始列与主键改名 | 对照 `0_setup_draft.txt` 填 `RENAME`（如把主键改为 `ppid`）、`EXCLUDE` 或 `FIRST_QUESTION`；其他机构可覆写 `PPID_VALUE_PATTERN`。 |
| `src/0.setup/0_1.2name_qual.py` | Step 1.2 | 强制指定开放题 / 定量题边界 | 一般留空走自动识别；仅当分流有误时加入 `QUAL_COLUMNS` 或 `QUANT_COLUMNS`。 |
| `src/0.setup/0_1.3recode_options.py` | Step 1.3–1.5 | 选项重编码、补丁表、重名题干改名与跳转题 | 按需填 `RECODE` / `RECODE_BY_QUESTION`、`RECODE_MAP_FILE`、`RECODE_EXCLUDE`（保留原量表）、`COLUMN_RENAME`、`LOGIC_PATTERNS`。 |
| `src/0.setup/0_2population.py` | Step 2 | *可选*：横向拼接校内人口名册与分组变量 | 将名册放入 `data/`，填 `POP_FILE`、`POP_KEY`、`SURVEY_KEY`、`POP_COLUMNS`（及可选 `GROUP_COLUMNS`、`LOOKUP_FILE`）。 |
| `src/0.setup/0_3.0setup_questions.py` | Step 3 | 指定多选题组与连续数值题（其余自动作单选） | 对照草稿与 `data/3.0numeric_candidates.csv` 填写 `MULTI` 与 `NUMERIC`。 |
| `src/0.setup/0_4history.py` | Step 4 | *可选*：接入往年历史数据、年份筛选与题干映射 | 跑完 Step 1–3 后再配：填 `HISTORY_FILE`、`HISTORY_LAYOUT = "auto"`、`QA_MAP_FILE` 及可选年份筛选。 |
| `src/0.setup/0_5.1nameOrder_sec.py` | Step 5 | 划分报告章节 `SECTIONS` 与自定义选项顺序 | 填 `SECTIONS` 关键词归类；答案/分组顺序默认继承共享配置。 |
| `src/0.setup/0_6.2renameRegp_Q.py` | Step 6 | 缩短过长题干/选项标签、正则替换显示名 | 图表或 Tableau 标签过长时填 `QUESTION_PATTERNS`、`ANSWER_PATTERNS`。 |
| `src/0.setup/0_7tableau.py` | Step 7 | 小样本隐私掩码、显著性检验与展示分组 | 填 `TEST_GROUPS`（仅放互斥独立人群）、`PRACTICAL_GROUPS`、`GROUP_LABELS`；`MASK_N` 默认 `5`。 |
| `src/0.setup/0_8viz.py` | Step 8 | 分组 PNG 图表、旧图清理与 Word 图册开关 | 默认已开 `AUTO_CHART_DEMO_GROUPS = True`、`CHART_DOC = True`；按需调整 `CHART_GROUPS` 或 `SIG_CHARTS_ONLY`。 |
| `step_options.py` | 2/3/6–10/12 | 进阶参数（派生变量、正向合并、母版、PCA 维度） | 常规问卷保持默认；需要 `DERIVED_ITEMS`、`POSITIVE_ANSWERS` 或 `REG_COMPOSITES` 时编辑。 |
| `src/9pdf/9.1_1rawtxt.txt` & `9.1_2dynamic.ipynb` | Step 9 | *可选*：正式报告草稿 & Quarto 报告源稿 | Step 8 核对图表后编辑，开 `REPORT_FORMATS` 跑 `--through 9` 导出 PDF/DOCX。 |
| `src/10ppt/10.1_1rawtxt.txt` & `10.1dynamic.ipynb` | Step 10 | *可选*：PPT 逐页草稿 & `slides` 字典 | 填标题、要点与相对 `output/` 的图路径，开 `SLIDES = True` 跑 `--through 10` 导出 PPTX。 |
| `src/11qual/11.1_1rawtx.txt` | Step 11 | *可选*：开放题主题卡片与匿名原话底稿 | 从 `data/1.2qual.csv` 提炼质性解释，回填至 Step 9/10 笔记本再重渲染。 |
| `CHECKLIST.md` / `REG_PREP_GUIDE.md` | 验收 / Step 12 | 质量与隐私验收清单 / 回归降维指南 | 交付前打勾验收；做留存建模时按 `REG_PREP_GUIDE.md` 跑两轮 `survey reg-prep`。 |

</details>

#### 0.3 开跑前体检与预览

```bash
survey check
survey run --dry-run --through 8
```

每次修改配置后运行体检，确认零 `[FAIL]` 再正式执行。

---

### Step 1–3：原始数据拆洗、名册拼接与本年统计（`data/1.*`–`3.*`）

```bash
survey run --through 1    # Step 1：拆洗、定性/定量分流与重编码（核对 data/1.2*、1.3_0*、3.0numeric_candidates.csv）
survey run --through 3    # Step 2–3：名册拼接、衍生变量与本年全部百分比计算（不含历史数据）
```

> **内置诊断兜底**：在所有易因配置冲突中断的关键步骤之前，流水线都会自动在 `data/` 生成 **`*_prep.xlsx` 前置诊断核查表**（`ERROR` 行自动置顶 + `suggestion` 可复制修复建议）；即便紧接着的正式步骤暂停，打开对应核查表即可秒级定位修复。

<details>
<summary><strong>点击展开：内置前置诊断核查表一览（<code>data/*_prep.xlsx</code>）与隐私剔除最佳实践</strong></summary>

| 诊断核查表（位于 `data/`） | 执行位置 | 自动检查内容与修复提示（`flag` + `suggestion`） |
|---|---|---|
| **`1.1_0select_col_prep.xlsx`** | `1.1select_col` 之前 | 按 `PPID_VALUE_PATTERN`（默认 `^P0000`）识别主键 `ppid`、自动剔除平台元数据（`Time Started`/`IP Address`/`Country`/`Is Manager`/`Job Title`/`Source` 等）及多余 ID，提示可加入 `EXCLUDE` 的候选列。 |
| **`1.2_0qualquan_prep.xlsx`** | `1.2qualquan` | 记录定性/定量分流依据（`decision`、`reason`、`unique_n`、`unique_ratio`）；结合自述/填空语气（`Please specify`、`self-describe`、`Write In`、`::`）、超长文本与自由文本自动归入 `1.2qual.csv`，同时保护纯勾选列与数值题。 |
| **`1.3_0recode_prep.xlsx`** | `1.3recode_value` | 三页签重编码全透明审计（`Column_Recode_Audit` + `Active_Rule_Sources` + `Active_Rules_Detail`）；自动置顶**半残二元重编码**（`ERROR: PARTIAL_BINARY_RECODE`）与**疑似未合并量表**（`WARN: UNCOLLAPSED_SCALE`），并导出 `data/1.3_0ai_recode_prompt.txt`。 |
| **`1.4_0rename_col_prep.xlsx`** | `1.4rename_col` 之前 | 展示 `old_name` → `after_exact_rename` → `new_name` 与 `sample_values`；标出重名题干（如多个 `Other`）或空列名，直接给出 `QUAL_COLUMNS` / `COLUMN_RENAME` 修复代码。 |
| **`2.1_2_0merge_gp_prep.xlsx`** | `2.1_2merge_gp` 之前 | 检查名册重名字段、主键重复、缺失合并键、匹配率偏低及未匹配样例（配置 `POP_FILE` 时自动运行）。 |
| **`3.0_0setup_prep.xlsx`** | `3.0_1SETUP_Q` 之前 | 检查 `MULTI`/`NUMERIC` 拼写错误（模糊推荐 `1.5clear_q.csv` 中最相近列名）、数值列非法文本、`ID` 空值及重复提交去重提示。 |
| **`4.1_2map_fullqa.xlsx`** | `4.2update_history` 之前 | 置顶标出本年漏重编码（`RECODE_MISMATCH_WITH_HISTORY`）、未匹配历史题答（`UNMATCHED_HISTORY_QA`）、映射拼写错误（`INVALID_MAPPED_CURRENT_QA`）及同年份多对一冲突（`DUPLICATE_TARGET_SAME_YEAR`）。 |

> **隐私与剔除列最佳实践**：多余系统 ID（`Response ID`）、直接个资列（`First Name`、`Last Name`，以及未配名册 `POP_FILE` 时的 `Email`）和平台元数据会在 Step 1.1 直接剔除，**不会**写入 `1.2qual.csv`（仅存放开放题评论），也不会另存个资副本，列名级审计记录保留在 `0_raw_profile.csv` 与 `1.1_0select_col_prep.xlsx` 中。

</details>

<details>
<summary><strong>点击展开：Recode 规则在哪里看？发现漏 Recode（如 <code>Acceptable</code> / <code>Definitely</code>）如何用 AI 一键补齐并永久生效？</strong></summary>

1. **查看全部生效规则（4 层优先级，高优先级命中后自动锁定不被覆盖）**：打开 **`data/1.3_0recode_prep.xlsx`**：
   - **`Column_Recode_Audit`**：逐列展示重编码前后对照，自动置顶 **`ERROR: PARTIAL_BINARY_RECODE`**（已含二元标签却残留未转换选项）与 **`WARN: UNCOLLAPSED_SCALE`**（未折叠序数量表，自动放过人数/频次/单一分类题与勾选框）。
   - **`Active_Rule_Sources` & `Active_Rules_Detail`**：列出本轮 4 层全部规则来源（① 项目 `RECODE_BY_QUESTION` → ② 项目 `RECODE_MAP_FILE` → ③ 机构持久化 `local_overrides/recode_map.xlsx` → ④ 项目 `RECODE` + 共享 `FIS_RULES` + `local_overrides/recode_rules.py` + `RECODE_PROFILE`）。
2. **用 AI 一键生成可下载的 `recode_patch.xlsx`**：直接把自动生成的 **`data/1.3_0ai_recode_prompt.txt`** 上传给 AI（或全选粘贴），下载 AI 生成的 **`recode_patch.xlsx`**（`question` 留空=全局生效，`new_value` 留空=剔除该选项）。
3. **选择作用范围**：
   - **仅对本项目生效**：将 `recode_patch.xlsx` 放入 **`data/`**，在 `src/0.setup/0_1.3recode_options.py` 设 `RECODE_MAP_FILE = "recode_patch.xlsx"`，重跑 `survey run --through 1`。
   - **让以后所有本机项目自动 Pickup（推荐）**：将通用规则行放入仓库根目录 **`local_overrides/recode_map.xlsx`**（已被 `.gitignore` 忽略、免写代码、全机所有新旧项目自动加载），或把 AI 附带的 2 行字典粘贴进 `local_overrides/recode_rules.py` 的 `LOCAL_RULES`。

</details>

---

### Step 4（可选）：接入历年历史数据并匹配新旧题干（`0_4history.py`、`data/4.*`）

> 无往年数据请直接跳到 **Step 5–8**（保持默认 `HISTORY_FILE = None`）。有往年数据时，等 **Step 1–3** 清洗定型后再接历史表最省事——程序会自动完成精确与归一化匹配，只把真正改写、停用或漏重编码的少数项交给你确认。

1. **放入历史表到 `data/`**：去年也用 `survey-assess` 可直接复制去年的 **`data/4.3merged.csv`**（如改名 `history_2025.csv`）；其他来源需为**仅含年度总体的汇总表**（切勿传入含人口分组的 `4.4full_pct.xlsx` / `7.1tableau.xlsx`），自动兼容 `long` / `item` / `wide` 三种格式及 `0.56` / `"56%"` 比例。
2. **编辑 `src/0.setup/0_4history.py`（含控制展示最近几年）**：
   ```python
   HISTORY_FILE = "history_2025.csv"   # 放进 data/ 的文件名
   HISTORY_LAYOUT = "auto"             # 自动识别 long / item / wide
   QA_MAP_FILE = None                  # 第 1 轮留 None，先跑自动匹配
   HISTORY_RECENT_YEARS = None         # 默认 None = 显示全部历史年份；填整数如 3 = 仅留最近 3 年（含本年）
   HISTORY_EXCLUDE_YEARS = []          # 可选：显式剔除指定年份，例如 [2022]
   ```
3. **运行第 1 轮自动匹配**：执行 `survey run --through 4`：
   - **直接跑通**：全部历史题已自动对齐，跳去 **Step 5–8**。
   - **提示未匹配（流水线在 `4.2` 安全暂停）**：少量未匹配改 **`data/4.1_2qa_map_template.xlsx`**（停用题留空）另存为 `data/qa_map.xlsx`；大量未匹配直接把 **`data/4.1_2ai_match_prompt.txt`** 上传给 AI，AI 会按内置“同年份 1 对 1 防冲突规则”**直接生成可下载的 `qa_map.xlsx`**，下载拖进 `data/` 即可。
4. **回填并验收**：在 `src/0.setup/0_4history.py` 设 `QA_MAP_FILE = "qa_map.xlsx"`，重跑 `survey run --through 4` 通过后进入 **Step 5–8**。

<details>
<summary><strong>点击展开：Step 4 常见报错与一键排错（漏 Recode、同年多对一冲突、源表重复、百分比越界等）</strong></summary>

| 报错 / 诊断标志 | 常见原因 | 一步到位处理方式 |
|---|---|---|
| **`4.1_2` 标为 `ERROR: RECODE_MISMATCH_WITH_HISTORY`**<br/>（自动生成 `data/4.1_2ai_recode_prompt.txt`） | **往年该题已合并为二元标签**（如 `... would you enroll here Yes`），但**本年同题漏了重编码**仍保留多级选项（如 `Definitely` + `Probably`）。 | **切勿在 `qa_map.xlsx` 硬映射多行！**把 **`data/4.1_2ai_recode_prompt.txt`** 上传给 AI 下载 **`recode_patch.xlsx`**，放入 `data/`（或 `local_overrides/recode_map.xlsx` 永久生效），在 `0_1.3recode_options.py` 设 `RECODE_MAP_FILE = "recode_patch.xlsx"` 后重跑 `survey run --through 4`。 |
| **`4.2` 报错：`同年多个历史行映射到相同题答`**<br/>（`4.1_2map_fullqa.xlsx` 置顶标为 `ERROR: DUPLICATE_TARGET_SAME_YEAR`） | **同一历史年份**里有 2+ 条 `history_qa` 指向了同一 `current_qa`（常见于撞上了同年已自动占用的题，或往年拆分了多级量表而今年合并）。*注：不同年份映射到同一 `current_qa` 完全合法。* | 打开 **`data/4.1_2map_fullqa.xlsx`** 查看具体冲突年份与项：<br/>1. **多余/停用旧子项**：在 `data/qa_map.xlsx` 仅保留 1 条 1 对 1 匹配，其余冲突行 `current_qa` **留空**排除后重跑。<br/>2. **往年未折叠单选题想合并**：确认同题且分母 `total_n` 完全一致后，先在源历史表中合并为一行（`count` 相加、重算 `percent`）再跑；分母不同或多选题请留空排除。 |
| **`4.1_1` 报错：`历史源文件自身存在重复的 (年份, history_qa) 行`** | 历史源表自身同年度重复（最常见：误传入含人口分组的 `4.4full_pct.xlsx` / `7.1tableau.xlsx`）。 | 换用仅含年度总体的汇总表（如去年 `data/4.3merged.csv`）或先去重/筛除人口分组行。 |
| **`4.1_2` 标为 `ERROR: INVALID_MAPPED_CURRENT_QA`** 或 **映射表重复 `history_qa`** | 填了不存在于本年 `data/4.0current.xlsx` 的字符串，或同一 `history_qa` 写了多行。 | 对照 `4.1_2map_fullqa.xlsx` 的 `suggestion` 改为本年精确原文（或留空排除）并删去重复行。 |
| **`4.2` 报错：`历史百分比应为 0 到 1 的比例`** | 比例写成了裸数字 `56` 而非 `0.56` 或 `"56%"`。 | 除以 100 转为 `0–1` 小数（或加上 `%`）后重跑。 |
| **`4.3` 报错：`题答与年份重复`** | 历史表混入了本年年份，或 `0_0filepath.py` 的 `YEAR` 忘改与去年重号。 | 核对 `0_0filepath.py` 的 `YEAR` 或删去历史表中的本年行。 |

</details>

---

### Step 5–8：导出 Tableau 宽表与分组 PNG / Word 图册（`5.*`–`8.*`、`output/7.1*`、`output/<group>/`）

```bash
survey run --through 7    # Step 5–7：排序、格式化并产出 output/7.1tableau.xlsx（掩码 + Wilson 95% CI + Fisher 回退）
survey run --through 8    # Step 8：产出各分组 Altair PNG 图表 + Word 图册（report_for_<group>.docx）
survey status             # 随时查看已完成阶段、产出文件与下一步建议
```

- **默认分组图册产出**（新项目模板默认开启 `CHARTS = True`、`AUTO_CHART_DEMO_GROUPS = True`、`CHART_DOC = True`）：自动生成 `output/overall/`、`output/year/`（默认展示全部可用年份；想只看最近几年如最近 3 年，在 `src/0.setup/0_4history.py` 设 `HISTORY_RECENT_YEARS = 3` 或用 `HISTORY_EXCLUDE_YEARS = [2022]` 剔除指定年份）及每个有效人口/交叉分组的 `output/<group>/`（各含 PNG 与 `report_for_<group>.docx`；可在 `src/0.setup/0_8viz.py` 自定义）。
- **下一步**：对照 `output/7.1tableau.xlsx` 与 Word 图册抽查核心数字（分子、分母、掩码与历年趋势）。若只需 Tableau 与图册，至此即可交付；如需正式排版报告、管理层 PPT 或质性解读，继续 **Step 9–11**。

---

### Step 9–11（可选）：正式报告、管理层 PPT 与开放题质性整合（`src/9pdf/`、`src/10ppt/`、`src/11qual/`）

推荐按 **Step 9（定量报告）→ Step 10（管理层 PPT）→ Step 11（开放题原话补充并回填重渲染）** 推进（Step 9/10 渲染需本机安装 **Quarto**，PDF 另需 LaTeX / TinyTeX；无 Quarto 时可直接交付 Step 8 纯 Python Word 图册）：

| 阶段 | 编辑的工作区文件 | 开启总控开关（`0_0filepath.py`） | 执行命令 | 产出位置 |
|---|---|---|---|---|
| **Step 9（正式报告）** | `src/9pdf/9.1_1rawtxt.txt` → `9.1_2dynamic.ipynb` | `REPORT_FORMATS = ("docx", "pdf")` | `survey run --through 9` | `output/<SURVEY_NAME>.pdf` / `.docx` |
| **Step 10（管理层 PPT）** | `src/10ppt/10.1_1rawtxt.txt` → `10.1dynamic.ipynb` | `SLIDES = True` | `survey run --through 10` | `output/<survey_title>.pptx` |
| **Step 11（质性整合）** | `src/11qual/11.1_1rawtx.txt`（取材自 `data/1.2qual.csv`） | 回填至 Step 9/10 笔记本 | 重跑 `survey run --through 10` | 更新后的定稿 PDF / DOCX / PPTX |

<details>
<summary><strong>点击展开：Step 9–11 详细分步操作指南（插图规范、PPT <code>slides</code> 字典示例与质性回填流程）</strong></summary>

#### 9. 正式 PDF / DOCX 报告（`src/9pdf/`）
1. 在 `src/9pdf/9.1_1rawtxt.txt` 整理调查概况、核心发现与行动建议（可配合 `helperfunction/9pdf/9.0note_report.txt` 与 `9.0_0prompt_report.txt` 的 AI 提示词批量生成图表解读初稿）。
2. 将核对后的执行摘要、分节解读与结论写入 `src/9pdf/9.1_2dynamic.ipynb` 的 Markdown 单元格，插图使用相对路径 `![](../../output/<分组目录>/<图片名>.png)`，注明分子/分母与小样本掩码规则。
3. 在 `0_0filepath.py` 设 `REPORT_FORMATS = ("docx", "pdf")`（或单选其一）并运行 `survey run --through 9`（自动优先套用 `local_overrides/assets/IR.png` 与 `report.tex`；单项目定制见 `step_options.py` 的 `PDF_TEMPLATE`）。

#### 10. 可编辑管理层 PPTX（`src/10ppt/`）
1. 在 `src/10ppt/10.1_1rawtxt.txt` 将报告压缩为每页 2–4 条行动要点（可参考 `helperfunction/10ppt/10.0note.txt` 的 AI 提示词生成结构化字典）。
2. 编辑 `src/10ppt/10.1dynamic.ipynb` 代码单元格中的 `survey_title`、`author`、`author_email` 与 `slides`：
   ```python
   survey_title = "2026 Student Experience Survey"
   author = "Office of Institutional Research"
   author_email = "ir@university.edu"
   slides = [
       {
           "title": "Advising satisfaction rose 6pp",
           "points": [
               "62% satisfied overall (N = 310), up from 56% in 2025.",
               "Opportunity: Sophomore satisfaction trails at 50%.",
               "Action: Expand peer advising outreach before spring registration.",
           ],
           "image": "year/regular_1_Advising_satisfaction.png",  # 相对 output/ 的路径；纯文字页留 ""
       },
   ]
   ```
3. 在 `0_0filepath.py` 设 `SLIDES = True` 并运行 `survey run --through 10`（自动优先套用 `local_overrides/assets/reference.pptx`；单项目定制见 `step_options.py` 的 `REFERENCE_PPTX`）。

#### 11. 开放题质性解读与回填定稿（`src/11qual/`，人工 + AI 辅助）
1. 在 `src/11qual/11.1_1rawtx.txt` 列出报告/PPT 中需要追问“为什么”的重点定量发现。
2. 打开 **`data/1.2qual.csv`**（注意：每列评论已独立压紧，**行号不代表受访者编号**），按主题检索对应开放题列，参考 `helperfunction/11qual/11.0note.txt` 提示词提炼主题与匿名原话写回 `11.1_1rawtx.txt`（**务必剔除姓名、邮箱及可反推个人的小群体组合**）。
3. 将确认后的质性段落回填至 `9.1_2dynamic.ipynb` 与 `10.1dynamic.ipynb` 对应章节（删去“后续收集学生反馈”类重复建议），重跑 `survey run --through 10` 输出最终交付版。

</details>

---

### Step 12（可选）：学生级回归特征准备与留存预测建模（`12.*`、`output/12_*`）

确保至少已跑通 **Step 1–3** 后，采用两轮法生成严格每位学生一行的 **`output/12_student_regression_ready.xlsx`**（详尽方法见项目内 `REG_PREP_GUIDE.md`）：

```bash
survey reg-prep   # 第 1 轮：查看 Encoding_Audit / PCA_Loadings / output/12_reg_prep_guide.txt 草稿
                  # 第 2 轮：在 step_options.py 确认命名清晰的 REG_COMPOSITES 后重跑（约 1 秒导出定稿，核查 α 与 VIF < 5）
```

<details>
<summary><strong>点击展开：如何衔接下游留存预测建模（<code>examples/retention_modeling/</code>）</strong></summary>

1. 将校内官方 Enrollment / GPA / Retention 主表放入 **`examples/retention_modeling/data/`**。
2. 编辑 **`examples/retention_modeling/config.py`** 中的 `SURVEY_SOURCES`，指向 `../2026_student_survey/output/12_student_regression_ready.xlsx`：
   - **同份问卷跨学年纵向叠加**：设为**相同 `prefix`**（自动纵向拼接后按 `(ppid, cohort_year)` 左连接）。
   - **同学年多份不同问卷横向合并**：设为**不同 `prefix`**（自动加前缀防重名）。
3. 执行 `python examples/retention_modeling/run_retention.py --check`，通过后运行 `python examples/retention_modeling/run_retention.py`。

</details>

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

<details>
<summary><strong>点击展开：仓库完整目录结构一览（<code>survey_assess/</code>、<code>helperfunction/</code>、<code>local_overrides/</code>、<code>examples/</code>）</strong></summary>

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

</details>

### 机构私有配置定制（单仓库 + `.gitignore` 隔离 `local_overrides/`）

把本机构的私有 Logo、PPT 母版、专属重编码规则与内部笔记放进仓库根目录 **`local_overrides/`**，即可在单个仓库中同步开源更新，同时零泄露风险（详见 [`local_overrides/README.md`](local_overrides/README.md)）：

| 定制需求 | 推荐本地私有覆写位置（自动生效、永不入 Git） | 单项目 / 共享备选方式 |
|---|---|---|
| **PDF 报告机构 Logo / 模板** | `local_overrides/assets/IR.png`（及可选 `report.tex`），第 9 步自动优先加载 | 在 `step_options.py` 设 `PDF_TEMPLATE` |
| **PPT 幻灯片母版** | `local_overrides/assets/reference.pptx`，第 10 步自动优先加载 | 在 `step_options.py` 设 `REFERENCE_PPTX` |
| **机构专属重编码规则 / 持久化映射表** | 放入 **`local_overrides/recode_map.xlsx`**（免代码 Excel，全机项目自动生效）或编辑 `local_overrides/recode_rules.py` | 在项目 `0_1.3recode_options.py` 设 `RECODE_MAP_FILE` / `RECODE` |
| **内部操作笔记 / 机构专属 Prompt** | 放入 `local_overrides/notes/`，本地随时查阅且永不被 Git 追踪 | 通用脱敏笔记位于 `helperfunction/` |
| **扩展默认答案与分组显示顺序**（如新增频次/量表，全机项目默认生效） | 直接在 `helperfunction/0.setup/0_5.1nameOrder_sec.py` 的 `ANSWER_ORDER` / `GROUP_ORDER` / `SUBANSWER_ORDER` 按目标顺序插入（可编辑安装 `-e` 保存即生效，大小写不敏感） | 单项目仅需临时调整时，在项目 `src/0.setup/0_5.1nameOrder_sec.py` 注释导入并覆写 `ANSWER_ORDER = [...]` |
| **调整隐私阈值与显著性开关** | `helperfunction/0.setup/0_7tableau.py` 的 `MASK_N`、`WILSON_UNSTABLE_PP`、`USE_FISHER_FALLBACK` | 在项目同名文件中覆盖 |
| **单步覆写算法** | 在项目内新建 `src/<对应步骤路径>.py` 并定义 `def run(p): ...` | 管线自动优先执行并标注 `[local]` |

> **日常私有文件与 `.gitignore` 提示**：
> - `local_overrides/*`（除 `README.md` 与 `recode_rules.example.py`）和 `examples/**/data|output/*` 均已默认忽略，日常放入新私有文件无需改 `.gitignore`。
> - 仅在 `local_overrides/` **之外**新建私有目录时，才需在根目录 `.gitignore` 末尾追加路径（若文件此前已被 Git 追踪，先执行 `git rm --cached <文件路径>` 再提交）。
> - 运行 `survey check` 可查看当前生效的 `local_overrides/` 项；推送前顺手跑 `git status -uall` 核查，切勿对私有目录使用 `git add -f`。

<details>
<summary><strong>点击展开：单项目独立设置速查表（只改当前这一份问卷，绝不影响其他项目与共享默认）</strong></summary>

所有配置按 **单项目 `src/0.setup/` & `step_options.py` ＞ `local_overrides/` ＞ `helperfunction/` 共享默认** 生效。只需改动单项目文件即可独立生效：

| 独立定制需求 | 修改当前项目哪个文件 | 怎么写（示例） |
|---|---|---|
| **覆盖任意共享常量**（掩码阈值、答案顺序、标签缩写、默认重编码、去重策略等） | 对应 `src/0.setup/0_*.py` | 注释掉 `from helperfunction import ...` 并直接赋字面量，如 `MASK_N = 10`、`SHORTEN_ANSWERS = False`、`DEDUP_KEEP = "first"`。 |
| **仅保留 1–2 道核心题的原始李克特梯度**（其余题照常合并） | `src/0.setup/0_1.3recode_options.py` | 保持 `USE_DEFAULT_RECODE = True`，仅将该题原始列名加入 `RECODE_EXCLUDE = ["Overall satisfaction"]`。 |
| **仅对某一道题单独改重编码**（如某题把 `Acceptable` 算 `Yes`） | `src/0.setup/0_1.3recode_options.py` | `RECODE_BY_QUESTION = {"原题干": {"Acceptable": "Yes"}}` 或配单项目 `RECODE_MAP_FILE = "recode_patch.xlsx"`（高优先级自动锁定）。 |
| **独立控制本项目展示的历史年份** | `src/0.setup/0_4history.py` | `HISTORY_RECENT_YEARS = 3`（只留最近 3 年含本年）或 `HISTORY_EXCLUDE_YEARS = [2022]`。 |
| **独立控制出图分组 / 仅画显著差异题 / Word 每图分页** | `src/0.setup/0_8viz.py` | `AUTO_CHART_DEMO_GROUPS = False`、自定义 `CHART_GROUPS`、`SIG_CHARTS_ONLY = ["class_level"]`、`CHART_DOC_PAGE_BREAK = True`。 |
| **独立指定多 Sheet Excel、主键正则或空行阈值** | `0_0filepath.py`、`0_1.1kept_col.py` | `SHEET = "Sheet2"`、`PPID_VALUE_PATTERN = r"^U\d{7}$"`、`MIN_ROW_VALUES = 2`。 |
| **单项目专属 PDF 模板 / Logo / PPT 母版** | 项目根目录 `step_options.py` | 设置 `PDF_TEMPLATE`、`PDF_LOGO` 或 `REFERENCE_PPTX` 路径。 |
| **单项目彻底覆写某一步算法** | 新建 `src/<步骤路径>.py` | 定义 `def run(p): ...`，流水线自动优先执行并在日志中标注 `[local]`。 |

</details>

---

## 常见问题与排错（FAQ & Troubleshooting）

1. **升级或大改 `survey-assess` 软件包之后，已有的旧问卷项目需要删掉重新 `survey new` 吗？**
   **绝大多数情况不需要。** 因为采用“薄壳项目 + 共享引擎”架构，旧项目每次运行时都会直接调用最新版 `helperfunction` 的算法、诊断表（如新增的 `1.3_0recode_prep.xlsx`、第 4 步同年份碰撞检查、第 8 步视觉统一）以及新增的共享默认值（可编辑安装 `-e` 在 `git pull` 后立刻生效，普通安装执行 `pip install --upgrade ...` 后立刻生效）。仅在两种情况下需要微调：
   - **想在旧项目里启用新版新增的可选参数**（如 `HISTORY_RECENT_YEARS = 3` 或 `RECODE_MAP_FILE = "recode_patch.xlsx"`）：直接在旧项目对应 `src/0.setup/*.py` 文件末尾追加那一行即可，无需重建项目。
   - **想把很老的项目升级为新版注释与文档骨架**：用一条命令无损迁移——`survey new 2026_survey_v2 --template ./2026_survey --raw ./2026_survey/data/raw.xlsx --year 2026`，再把 `data/` 里的名册、历史表与映射表拷进新目录即可。
2. **调查延期补收了新问卷（更换原始表），或原始 Excel 有多个 Sheet 怎么办？**
   - **多 Sheet Excel**：在 `src/0.setup/0_0filepath.py` 中设 `SHEET = "Sheet2"`（或工作表序号，从 `0` 开始）。
   - **补收更新原始表**：把新导出放入 `data/`（覆盖原文件或更新 `RAW_FILE`），直接重跑 `survey run --through 8` 即可一键全量刷新所有检查表、Tableau 与图表；已有配置、历史映射不会被改动，旧 PNG 图片也会自动清理。
3. **调试配置时，如何跳过耗时的第 8 步出图、只跑前面步骤或只跑第 12 步？**
   调整清洗、名册或历史配置时，使用 `survey run --through 1` / `--through 4` / `--through 7`（纯表格秒级跑完）；只调第 12 步回归维度时直接运行 `survey reg-prep`（跳过前 11 步，约 1 秒）；也可临时把 `0_0filepath.py` 中的 `CHARTS = False`。
4. **单项目想独立调整某项设置（如改 `MASK_N`、保留某题原始量表、只看最近 3 年），会不会影响其他项目？**
   不会。作用域严格分层：**项目内 `src/0.setup/` 与 `step_options.py`** 仅对当前项目生效；**`local_overrides/`** 对本机全部项目生效且不入 Git；**`helperfunction/`** 为开源共享默认值。具体写法见上方 [单项目独立设置速查表](#机构私有配置定制单仓库--gitignore-隔离-local_overrides)。
5. **为什么只跑 `--through 7` 时 `output/` 里没有 `.docx` 图册？或第 8 步报错缺少 `vl-convert-python` / `python-docx`？**
   PNG 图表与 Word 图册（`output/<group>/report_for_<group>.docx`）都在 **第 8 步** 生成，请运行 `survey run --through 8`（新项目模板默认已设 `CHARTS = True`）。如果你安装时用的是推荐的完整安装（`[all]`），第 8 步开箱即用；仅在当初选择了轻量核心安装时，才需补装可视化扩展：`pip install "survey-assess[viz]"`（若旧项目里被手动改过，请一并确认 `src/0.setup/0_0filepath.py` 中 `CHARTS = True`）。
6. **重跑第 8 步时，旧图片会残留吗？会不会把我已有的 `.docx` 或 `.xlsx` 删掉？**
   不会。默认 `CLEAR_OLD_CHART_IMAGES = True`（见 `src/0.setup/0_8viz.py`），每次重跑第 8 步时**仅清除对应输出子目录里上一次残留的 `.png` / `.jpg` / `.jpeg` 图片**，绝不删除 `.docx`、`.xlsx` 或 `.pdf` 文件。
7. **如何核查当前生效的 `survey-assess` 版本与源码路径，或干净升级？**
   在多虚拟环境 / Conda 环境下，可用以下命令核实当前激活路径：
   ```bash
   pip show survey-assess
   which survey
   python -c "import survey_assess as sa, helperfunction as hf; print('version:', sa.__version__); print('pkg:', sa.__file__); print('helper:', hf.__file__); print('overrides:', hf.describe_active_local_overrides())"
   ```
   若指向旧路径或需要干净升级，先执行 `pip uninstall -y survey-assess`，再重新运行安装命令即可。
8. **运行 `survey` 或留存 Demo 会不会不小心把真实学生数据提交到 GitHub？**
   不会。仓库根目录及每个新建项目的 `.gitignore` 均已默认忽略 `data/*`、`output/*`、`examples/**/data/*`、`examples/**/output/*` 与 `local_overrides/*`。**切勿使用 `git add -f` 强行提交真实学生 PII**；对外发布开放题总结（`1.2qual.csv`）前，务必复查是否含间接身份识别信息。
9. **学生编号 `ppid` 带前导零（如 `001042`），会不会被 Excel 吞掉？**
   工具包在读取时强制使用文本类型，并在 `12_student_regression_ready.xlsx` 中对 `ppid` 显式写入文本单元格格式（`@`）；下游 `examples/retention_modeling/` 同样按字符串读取主键。若需手动用 Excel 打开 CSV，请通过“数据 → 从文本导入”将 ID 列设为文本格式。
10. **为什么我的 1–6 分李克特量表在第 1–7 步被折成了 `Yes`/`No`？第 12 步会受影响吗？**
   默认 `USE_DEFAULT_RECODE = True` 会将常见量表折叠以便管理层快速读图。如需保留原始级别或连续数值，把对应列名加入 `RECODE_EXCLUDE`（`0_1.3recode_options.py`）或 `NUMERIC`（`0_3.0setup_questions.py`）。第 12 步默认从重编码前的 `1.2quan.csv` 读取（`REG_USE_RAW_LIKERT = True`），不会受折叠影响，自动保留完整李克特方差。
11. **为什么 `7.1tableau.xlsx` 里部分行显示 `masked`，部分检验显示 `fisher_mc`？**
   有效人数 `total_n < MASK_N`（默认 `5`）的亚组会自动隐藏比例以保护隐私，并在显著性检验中排除以免单个极小亚组阻断其余大组的比较。其余未屏蔽亚组中，只要出现任意观察或期望频数 `< 5`，即自动从卡方回退至 Fisher 精确检验（2×2 为 `fisher_exact`，R×2 为 `fisher_mc`）。
12. **第 12 步的 `Variable_Dictionary` 里为什么 `survey_completion_rate` 或 `multi_cnt_*` 提示 `High (VIF ≥ 5)`？**
   当所有学生都答完了单选题、缺失差异几乎全部来自多选题时，`survey_completion_rate` 与 `multi_cnt_*` 可能高度线性相关。建模前核查 `Variable_Dictionary` 的 VIF 列，剔除冗余特征或在 `REG_EXCLUDE_COLS` / `REG_COMPOSITES` 中调整即可。
13. **没有安装 Quarto 或 LaTeX 能用吗？**
   完全可以。第 1–8 步（含 PNG 图表与 Word `.docx` 图册）、第 12 步与 `examples/retention_modeling/` 均 100% 纯 Python 运行；仅第 9 步渲染 PDF/DOCX 报告和第 10 步渲染 PPTX 幻灯片时需要系统安装 Quarto（PDF 另需 LaTeX）。
14. **同时支持 Alchemer 和 Qualtrics 导出吗？**
    支持。`survey inspect` 同时识别 Alchemer（`选项:题干`）与 Qualtrics（`题干 - 选项` / `题干:选项`）多选题结构。若 Qualtrics 导出表包含第二行题目元信息行（ImportId），放到 `data/` 前先删掉多余表头行即可。
15. **下游留存模型能否同时合并多个学年、多份不同问卷？**
    可以。在 `examples/retention_modeling/config.py` 的 `SURVEY_SOURCES` 中：同份问卷跨学年用**相同 `prefix`**（自动纵向叠加后按 `(ppid, cohort_year)` 匹配），同学年多份不同问卷用**不同 `prefix`**（自动横向合并加前缀）。始终以官方 Enrollment/Retention 表为左表（`how="left"`），保留未作答学生以检验无回答偏差。
16. **如何改一次共享规则让所有本地问卷项目立刻生效？**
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
  version      = {1.4.0},
  url          = {https://github.com/ZhouLinli/survey-assess},
  license      = {MIT}
}
```

## 开源许可（License）

Copyright © 2026 Linli Zhou. 本项目采用 [MIT License](LICENSE) 开源发布。
