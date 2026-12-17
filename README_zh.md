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
> - 需要核查生效版本或干净升级？请见 [FAQ #6](#常见问题与排错faq--troubleshooting)。

---

## 10 秒快速体验（纯合成数据，零真实数据依赖）

无需准备自己的问卷或学生数据，两行命令即可体验端到端全流程与下游留存预测建模：

```bash
# 1) 问卷分析端到端体验（60 名合成学生：李克特量表 + 多选 + 数值 + 开放题 + 合成名册）
survey demo --dest ./demo_survey_run

# 2) 下游多学年留存预测体验（2 学年 × 300 人合成数据 + 完整报告与 4 张高清诊断图）
python examples/retention_modeling/run_retention.py --demo
```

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

<details>
<summary><strong>点击展开：查看 <code>survey demo</code> 真实输出表格样例（<code>output/7.1tableau.xlsx</code> 与 <code>output/12_student_regression_ready.xlsx</code>）</strong></summary>

**样例 1：`output/7.1tableau.xlsx`（Step 7：小样本掩码 + 95% Wilson 区间 + Fisher 精确检验回退）**

| question | answer | group_sec | group_detail | total_n | percent_txt | wilson_ci_txt | unstable_ci | test_method | p_value |
|---|---|---|---|---:|---|---|---|---|---:|
| Advising satisfaction | Satisfied | Overall | Overall | 50 | 56% | 42%–69% | Unstable (>20pp) | not_tested | — |
| Faculty support satisfaction | Satisfied | Overall | Overall | 48 | 62% | 48%–75% | Unstable (>20pp) | not_tested | — |
| Advising satisfaction | Satisfied | Class Level | Sophomore | 16 | 50% | 28%–72% | Unstable (>20pp) | fisher_mc | 0.161 |
| Advising satisfaction | Satisfied | Class Level | Junior | 12 | 75% | 47%–91% | Unstable (>20pp) | fisher_mc | 0.161 |
| Advising satisfaction | Satisfied | Class Level | Non-Matriculant | 4 | **masked** | — | — | not_tested | — |

**样例 2：`output/12_student_regression_ready.xlsx`（Step 12：严格每位学生一行 + Cronbach's α + VIF 检查）**

| ppid | email | survey_year | survey_answered_n | survey_completion_rate | dim_academic_support | dim_campus_belonging | multi_cnt_campus_clubs | item_Weekly_study_hours |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `001001` | student1001@university.edu | 2026 | 10 | 1.00 | 3.6667 | 1.3333 | 3 | 13 |
| `001002` | student1002@university.edu | 2026 | 8 | 0.80 | 3.0000 | 2.6667 | 1 | 16 |
| `001003` | student1003@university.edu | 2026 | 7 | 0.70 | 3.6667 | 3.6667 | 0 | 11 |
| `001004` | student1004@university.edu | 2026 | 8 | 0.80 | 5.0000 | 3.0000 | 1 | 21 |

</details>

---

## Step-by-Step 唯一操作手册（编号与 `src/`、`data/`、`--through N` 1 对 1 对齐）

本手册**100% 自包含**——主页面只保留每步命令与核心动作，所有详细表格、排错手册、回归代码、验收清单与定制规则均收入对应折叠块，无需跳转其他文档：

```text
Step 0     初始化、扫描配置与体检          → src/0.setup/ & output/0_*
Step 1–3   拆洗、自动去 NA、名册与本年统计  → data/1.*–3.*          (survey run --through 1 / --through 3)
Step 4     [可选] 历年数据接入与题干匹配   → 0_4history.py & data/4.* (survey run --through 4)
Step 5–8   Tableau、分组图册与报告草稿预备 → output/7.1*, <group>/, 9.0_report_draft.ipynb (--through 7 / 8)
Step 9–11  [可选] 正式报告 / PPT / 质性    → src/9pdf–11qual       (survey run --through 9 / --through 10)
Step 12    [可选] 回归宽表与留存预测建模   → output/12_*           (survey reg-prep)
```

---

### Step 0：项目初始化、扫描配置与开跑体检（`src/0.setup/`、`output/0_*`）

#### 0.1 创建项目（一步备齐原始表 + 人口名册 + 历史表，新建后先 `cd` 进入）

```bash
# 方式 A：全新问卷（按需一步导入原始表 + 人口名册；无名册可省略 --population）
survey new 2026_student_survey \
  --raw path/to/raw_export.xlsx \
  --population path/to/population_2026.xlsx
cd 2026_student_survey

# 方式 B：年度复用（一步备齐今年原始表 + 名册 + 去年历史表，并安全继承去年规则 + 锁定年份）
survey new 2027_student_survey \
  --template path/to/2026_student_survey \
  --raw path/to/2027_raw.csv \
  --population path/to/population_2027.xlsx \
  --history path/to/2026_student_survey/data/4.3merged.csv \
  --year 2027
cd 2027_student_survey
```

> 自动生成约 25 个文件的极简骨架（零空壳脚本；若目标文件夹已存在会自动中止不覆盖）。`--population`（可简写 `--pop`）与 `--history` 会自动把文件拷入 `data/` 并写入 `0_2population.py` / `0_4history.py`（若传入去年的 `4.3merged.csv` 会自动改名为 `history_4.3merged.csv` 防覆盖）。**默认已开启 `POP_FILE = "auto"` 与 `HISTORY_FILE = "auto"`**——建项目时忘了传任何参数都可随时按下方折叠块无缝补上。

<details>
<summary><strong>点击展开：建项目时忘了加 <code>--raw</code> / <code>--population</code> / <code>--history</code> / <code>--year</code> / <code>--template</code> 怎么补？</strong></summary>

- **忘了 `--raw`（或后续替换更新版原始表）**：将 `.xlsx` / `.csv` 放入 **`data/`**，打开 **`src/0.setup/0_0filepath.py`** 改 `RAW_FILE = "你的文件名.xlsx"`（多 Sheet 同步设 `SHEET = "工作表名"`），然后执行 `survey inspect && survey check`。
- **忘了 `--population`（后续随时补接入名册）**：
  - *最省事（零改代码）*：模板默认 **`POP_FILE = "auto"`**，直接把名册命名为 `population_*.xlsx` 或 `roster*.csv` 拖进 **`data/`**，运行 `survey check` 即可看到自动发现提示（若 `data/` 无名册文件则自动跳过）。
  - *任意自定义文件名*：拖入 **`data/`** 后，在 **`src/0.setup/0_2population.py`** 显式填写 `POP_FILE = "你的名册.xlsx"`（想强制关闭可设 `POP_FILE = None`）。详细动态列识别与 `major_to_school` 完善见下方 **Step 1–3** 折叠块。
- **忘了 `--history`（后续随时补接入历史表）**：
  - *最省事（零改代码）*：模板默认 **`HISTORY_FILE = "auto"`**，直接把往年总体汇总表命名为 `history_*.csv` / `prior_*.xlsx` 拖进 **`data/`**（复制去年 `data/4.3merged.csv` 时请改名为 `history_2025.csv` 以免被 Step 4.3 覆盖），运行 `survey check` 即可自动识别（无历史文件则自动跳过）。
  - *任意自定义文件名*：拖入 **`data/`** 后，在 **`src/0.setup/0_4history.py`** 显式填写 `HISTORY_FILE = "你的历史表.csv"`（想强制关闭可设 `HISTORY_FILE = None`）。详细题干对齐与排错见下方 **Step 4**。
- **忘了 `--year`（或目录名年份与调研年份不同）**：在 **`src/0.setup/0_0filepath.py`** 将 `YEAR` 设为固定整数（如 `YEAR = 2026`）。
- **忘了 `--template`**：
  - *尚未改动新目录*：删掉空目录，补上 `--template` 重跑一次 `survey new`。
  - *已放入数据或已开始修改*：新建带 `--template` 的新目录（如 `2027_student_survey_v2`）并把 `data/` 拷过去；或从去年 `src/0.setup/` 复制所需规则字典（`RECODE`、`MULTI`、`SECTIONS`、`TEST_GROUPS` 及 `step_options.py`），**切勿覆盖今年的 `0_0filepath.py`**。
- **`--template` 机制（最新骨架 + AST 白名单继承）**：始终用最新模板搭建骨架，仅通过 Python AST 静态提取旧项目 9 个白名单规则文件（`0_1.1`、`0_1.2`、`0_1.3`、`0_3.0`、`0_5.1`、`0_6.2`、`0_7`、`0_8`、`step_options.py`）的非空规则变量，绝不复制旧 `data/` 或 `output/`。

</details>

#### 0.2 扫描原始表并按需配置

```bash
survey inspect
```

该命令只读扫描原始表并在 `output/` 导出列画像与配置草稿（`0_raw_profile.csv`、`0_setup_draft.txt`）；对照微调本项目需改的 `src/0.setup/` 文件（未改项全部自动使用 `helperfunction` 共享默认值），然后进入 **0.3 体检**。

<details>
<summary><strong>点击展开：<code>output/0_*</code> 草稿说明 &amp; 新建项目逐文件操作手册一览表</strong></summary>

- **`output/0_raw_profile.csv`**：全量原始列的缺失率、唯一值个数与样例值。
- **`output/0_setup_draft.txt`**：自动推断的 `ID`、元数据剔除项、开放题、数值题与多选题组草稿。

| 项目内文件路径 | 对应 Step | 文件作用 | 你需要做什么（Action） |
|---|---|---|---|
| `src/0.setup/0_0filepath.py` | 全局总控 | 原始文件名、年份、主键名与各阶段开关 | **必查**：确认 `RAW_FILE`、`YEAR`（固定整数）、`ID`；按需开启 `CHARTS`（默认 `True`）、`REPORT_FORMATS`、`SLIDES`、`REG_PREP`。 |
| `src/0.setup/0_1contact.py` | Step 1（催填） | *可选*：发放期间生成未作答催填名单 | 仅在催填阶段填写 `CONTACT_ROSTER` / `CONTACT_RESPONSES`；平时分析留 `None` 跳过。 |
| `src/0.setup/0_1.1kept_col.py` | Step 1.1 | 控制保留/剔除原始列与主键改名 | 对照 `0_setup_draft.txt` 填 `RENAME`、`EXCLUDE` 或 `FIRST_QUESTION`；其他机构可覆写 `PPID_VALUE_PATTERN`。 |
| `src/0.setup/0_1.2name_qual.py` | Step 1.2 | 强制指定开放题 / 定量题边界 | 一般留空走自动识别；仅当分流有误时加入 `QUAL_COLUMNS` 或 `QUANT_COLUMNS`。 |
| `src/0.setup/0_1.3recode_options.py` | Step 1.3–1.5 | 选项重编码、补丁表、NA 豁免与重名题干改名 | 按需填 `RECODE` / `RECODE_BY_QUESTION`、`RECODE_MAP_FILE`、`NA_KEEP_VALUES`、`RECODE_EXCLUDE`、`COLUMN_RENAME`、`LOGIC_PATTERNS`。 |
| `src/0.setup/0_2population.py` | Step 2 | *可选*：按 `ppid` 自动发现/识别名册与问卷内分组变量 | 默认 **`POP_FILE = "auto"`**（拖入 `data/population_*.xlsx` 或 `survey new --population` 即可零硬编码自动识别 `^P0000`、人口列与 3 层 `major_to_school`）；Step 2.3 自动打印问卷内 `GROUP_COLUMNS` 建议，也支持 `GROUP_COLUMNS = "auto"`。 |
| `src/0.setup/0_3.0setup_questions.py` | Step 3 | 指定多选题组与连续数值题（其余自动作单选） | 对照草稿与 `data/3.0numeric_candidates.csv` 填写 `MULTI` 与 `NUMERIC`。 |
| `src/0.setup/0_4history.py` | Step 4 | *可选*：往年历史数据、年份筛选与题干映射 | 默认 **`HISTORY_FILE = "auto"`** 与 **`QA_MAP_FILE = "auto"`**（拖入 `data/history_*.csv` 或 `data/qa_map.xlsx` 即放即用、无文件自动跳过）；按需调整 `HISTORY_RECENT_YEARS`、`HISTORY_EXCLUDE_YEARS`。 |
| `src/0.setup/0_5.1nameOrder_sec.py` | Step 5 | 划分报告章节 `SECTIONS` 与自定义选项顺序 | 填 `SECTIONS` 关键词归类；答案/分组顺序默认继承共享配置。 |
| `src/0.setup/0_6.2renameRegp_Q.py` | Step 6 | 缩短过长题干/选项标签、正则替换显示名 | 图表或 Tableau 标签过长时填 `QUESTION_PATTERNS`、`ANSWER_PATTERNS`。 |
| `src/0.setup/0_7tableau.py` | Step 7 | 小样本隐私掩码、显著性/实际差异检验与展示分组 | 默认 `TEST_GROUPS = "auto"`、`PRACTICAL_GROUPS = "auto"` 与 `USE_DEFAULT_GROUP_LABELS = True`（大小写及 `_`/空格不敏感）；如含非互斥分组可改为显式列表，`MASK_N` 默认 `5`。 |
| `src/0.setup/0_8viz.py` | Step 8 | 分组 PNG 图表、旧图清理与 Word 图册开关 | 默认已开 `AUTO_CHART_DEMO_GROUPS = True`、`CHART_DOC = True`；按需用 `SIG_CHARTS_ONLY` 仅画显著/高差异题。 |
| `step_options.py` | 2/3/6–10/12 | 进阶参数（派生变量、正向合并、母版、PCA 维度） | 常规问卷保持默认；需要 `DERIVED_ITEMS`、`POSITIVE_ANSWERS` 或 `REG_COMPOSITES` 时编辑。 |
| `src/9pdf/9.1_2dynamic.ipynb` | Step 9 | *可选*：Quarto 正式报告源稿 | Step 8 会自动预填初稿；也可上传 `data/9.0_ai_report_prompt.txt` 给 AI 生成后覆盖，再跑 `--through 9`。 |
| `src/10ppt/10.1dynamic.ipynb` | Step 10 | *可选*：PPT `slides` 结构化配置 | 上传 `data/10.0_ai_ppt_prompt.txt` 给 AI 生成后覆盖（或手改），开 `SLIDES = True` 跑 `--through 10`。 |
| `src/11qual/11.1_1rawtx.txt` | Step 11 | *可选*：开放题主题卡片与匿名原话底稿 | 从 `data/1.2qual.csv` 提炼匿名原话，回填至 Step 9/10 笔记本再重跑 `--through 10`。 |

</details>

#### 0.3 开跑前体检与预览

```bash
survey check
survey run --dry-run --through 8
```

每次改完配置先体检，确认零 `[FAIL]` 再正式执行。

---

### Step 1–3：数据拆洗、自适应去 NA、名册拼接与本年统计（`data/1.*`–`3.*`）

```bash
survey run --through 1    # Step 1：拆洗、分流、自动剥离 HTML & 非实质 NA、生成 1.3_0recode_prep.xlsx 审计
survey run --through 3    # Step 2–3：名册拼接、衍生变量与本年全部百分比计算（不含历史数据）
```

> **全英文核心输出与高可读排版（`output/execution_log.md`）**：每次执行 `survey run --through X` 结束（或报错中断）都会**自动覆盖生成全英文分层折叠执行日志 `output/execution_log.md`**（VS Code 按 `Cmd+Shift+V` / `Ctrl+Shift+V` 预览）。问题卡片采用统一的 `**Current handling:**` / `**Where to review:**` / `**Recommended fix:**` / `**If left as-is:**` / `**Impact if fixed:**` 粗体标签；每份 `data/*_prep.xlsx` 的 `suggestion` 列均采用 `Step 1 [OPEN]: ... Step 2 [EDIT]: ... Step 3 [RERUN]: ...` 统一动作前缀并附带 `impact_if_ignored` 与 `impact_if_fixed` 两列；终端与 `survey status` 保持精简对齐标签（`[DONE]` / `[LOG]` / `[REVIEW]` / `[NEXT]`）。
>
> **内置双保险**：① Step 1.3 自动剥离单元格 HTML 标签（如 `<strong>Not Applicable</strong>`）并自适应将 `Not Applicable` / `N/A` / `Not used`（及 `Did not use` / `Have not used`）/ `Does not apply` / `Prefer not to say` / `Don't know` / `Unsure` 以及含 `(Please specify)` 的占位选项转 `NA` 移出分母（同时保护 `"None"`、`"No"`、`"Never"`、`"0"` 与 5 点量表 `"Neutral"` 留在分母中，并自动保护 `How many...` 计数/数量分段题如 `None / 1 / 2 / 3 / 4 or more` 不被误折叠为二元且在 Step 5.3 自动按自然数值升序排布）；② 每个关键步骤前自动在 `data/` 写入 **`*_prep.xlsx` 诊断核查表**（`ERROR` 置顶 + 可复制修复建议）。

<details>
<summary><strong>点击展开：内置前置诊断核查表一览（<code>data/*_prep.xlsx</code>）与隐私剔除最佳实践</strong></summary>

| 诊断核查表（位于 `data/`） | 执行位置 | 自动检查内容与修复提示（`flag` + `suggestion`） |
|---|---|---|
| **`1.1_0select_col_prep.xlsx`** | `1.1select_col` 之前 | 按 `PPID_VALUE_PATTERN`（默认 `^P0000`）识别主键 `ppid`、自动剔除平台元数据（`Time Started`/`IP Address`/`Country`/`Is Manager`/`Job Title`/`Source` 等）及多余 ID，提示可加入 `EXCLUDE` 的候选列。 |
| **`1.2_0qualquan_prep.xlsx`** | `1.2qualquan` | 记录定性/定量分流依据（`decision`、`reason`、`unique_n`、`unique_ratio`）；所有含 `Please specify` / `Write In` / `::` 的选项与自由文本自动归入 `1.2qual.csv`（如需保留定量可加 `QUANT_COLUMNS`），同时保护普通勾选列与数值题。 |
| **`1.3_0recode_prep.xlsx`** | `1.3recode_value` | 三页签重编码全透明审计（`Column_Recode_Audit` 含 `dropped_to_na_n` 自动移出分母计数 + `Active_Rule_Sources` + `Active_Rules_Detail`）；置顶标出**半残二元重编码**（`ERROR: PARTIAL_BINARY_RECODE`）与**疑似未合并量表**（`WARN: UNCOLLAPSED_SCALE`），并导出 `data/1.3_0ai_recode_prompt.txt`。 |
| **`1.4_0rename_col_prep.xlsx`** | `1.4rename_col` 之前 | 展示 `old_name` → `after_exact_rename` → `new_name` 与 `sample_values`；标出重名题干（如多个 `Other`）或空列名，直接给出 `QUAL_COLUMNS` / `COLUMN_RENAME` 修复代码。 |
| **`2.1_1_0pop_prep.xlsx`** | `2.1_1pop_gp`（报错前必写） | 四页签动态名册诊断（**`Pop_Diagnostics`** 置顶标出重名列 `DUPLICATE_POP_COLUMN`、多候选名册 `MULTIPLE_AUTO_POP_FILES`、缺主键/列及对照表异常与 step-by-step 修复步骤 + `Column_Auto_Detect` 自动识别与 PII 跳过 + **`Unmapped_Majors`** 列出未覆盖专业与猜测学院 + `Active_Major_Sources` 覆盖率）。 |
| **`2.1_2_0merge_gp_prep.xlsx`** | `2.1_2merge_gp` 之前 | 检查名册重名字段、主键重复、缺失合并键、Excel 浮点 `.0`/空白清理计数、纯数字前导零错位（`LEADING_ZERO_MISMATCH`）、`EMAIL_KEY` 误开及匹配率/未匹配样例（配置 `POP_FILE` 时自动运行）。 |
| **`2.3_0crosstab_gp_prep.xlsx`** | `2.3crosstab_gp`（报错前必写） | 置顶拦截 `GROUP_COLUMNS` 拼写缺失/重名冲突并给出模糊推荐；同时自动扫描问卷内人口/场景切面题（自动排除态度量表、数值题与名册已覆盖的 `demo_*` 列），在终端打印可复制的 `GROUP_COLUMNS` / `SKIP_QUESTIONS` 建议（支持 `"auto"`）。 |
| **`3.0_0setup_prep.xlsx`** | `3.0_1SETUP_Q` 之前 | 检查 `MULTI`/`NUMERIC` 拼写错误（模糊推荐 `1.5clear_q.csv` 中最相近列名）、数值列非法文本、`ID` 空值及重复提交去重提示。 |
| **`4.1_1_0history_prep.xlsx`** | `4.1_1prep_history`（报错前必写） | 置顶检查 `HISTORY_FILE = "auto"` 多候选冲突、历史源表格式/缺列（`long`/`item`/`wide`）、重复 `(year, history_qa)`、非数字或越界百分比及历史表混入本年 `YEAR`，逐项给出 step-by-step 修复指引。 |
| **`4.1_2map_fullqa.xlsx`** | `4.2update_history` 之前 | 置顶标出本年漏重编码（`RECODE_MISMATCH_WITH_HISTORY`）、未匹配历史题答（`UNMATCHED_HISTORY_QA`）、映射拼写错误（`INVALID_MAPPED_CURRENT_QA`）及同年份多对一冲突（`DUPLICATE_TARGET_SAME_YEAR`）。 |
| **`7.1_0group_compare_prep.xlsx`** | `7.1_1sigtest` 之前 | 检查 `TEST_GROUPS` / `PRACTICAL_GROUPS` / `INCLUDE_GROUPS` 是否存在未命中拼写（模糊推荐可用分组名），并汇总各分组最终显示名与掩码前后有效亚组数（解释 `Not tested` / `Not compared` 原因）。 |

> **隐私与剔除列最佳实践**：多余系统 ID（`Response ID`）、直接个资列（`First Name`、`Last Name`，以及未配名册 `POP_FILE` 时的 `Email`）和平台元数据会在 Step 1.1 直接剔除，**不会**写入 `1.2qual.csv`（仅存放开放题评论），也不会另存个资副本。

</details>

<details>
<summary><strong>点击展开：Recode 4 层规则来源、自适应去 NA 豁免，以及用 AI 一键补齐 <code>recode_patch.xlsx</code> 并永久生效</strong></summary>

1. **查看全部生效规则与自动去 NA 明细**：打开 **`data/1.3_0recode_prep.xlsx`**：
   - **`Column_Recode_Audit`**：查看每列 `dropped_to_na_n`（移出分母的人次数）与 `value_mapping`（标出 `-> (auto-NA)`），并优先处理置顶的 `ERROR: PARTIAL_BINARY_RECODE` / `WARN: UNCOLLAPSED_SCALE`。
   - **`Active_Rule_Sources` & `Active_Rules_Detail`**：完整展示生效优先级（0 HTML 清洗 & 自适应 Auto-NA → ① 项目 `RECODE_BY_QUESTION` → ② 项目 `RECODE_MAP_FILE` → ③ 机构持久化 `local_overrides/recode_map.xlsx` → ④ 正则规则；高优先级命中后自动锁定不被覆盖）。
   - **想把某个自动去 NA 的选项留在分母里？** 在项目 `src/0.setup/0_1.3recode_options.py` 填入 `NA_KEEP_VALUES = ["Unsure"]`（或设 `USE_AUTO_NA = False` 关闭自动去 NA）。
2. **用 AI 一键补齐漏网选项**：把 **`data/1.3_0ai_recode_prompt.txt`** 上传给 AI，直接下载生成的 **`recode_patch.xlsx`**（列：`question`、`raw_value`、`new_value`、`notes`；`question` 留空=全局生效，`new_value` 留空=剔除）。
3. **选择作用范围**：
   - **仅对本项目生效（零改配置即放即用）**：直接把 `recode_patch.xlsx` 拖进 **`data/`** 重跑 `survey run --through 1` 即可——默认 **`RECODE_MAP_FILE = "auto"`** 会自动识别 `recode_patch*` / `recode_map*`（自动忽略 `1.3_0recode_prep.xlsx`），并在 `output/execution_log.md` 透明记录。
   - **让以后所有本机项目自动 Pickup（推荐）**：将通用规则行放入仓库根目录 **`local_overrides/recode_map.xlsx`**（gitignored、免写代码、全机新旧项目自动加载）。

</details>

<details>
<summary><strong>点击展开：Step-by-Step 零硬编码接入 Population File（按 <code>ppid</code> 动态识别 + 持续完善 <code>major_to_school</code>）</strong></summary>

1. **导入校内名册（两种零门槛方式任选其一）**：
   - 建项目时直接传 `survey new ... --population path/to/population_2026.xlsx`；
   - 或后续随时把名册命名为 `population_*.xlsx` / `roster*.csv` 拖入 **`data/`**（模板默认 **`POP_FILE = "auto"`**，零改代码自动发现；无名册则自动跳过）。
2. **极简配置 `src/0.setup/0_2population.py`（默认开箱即用，无需硬编码全部列名）**：
   - 默认已开启 **`POP_FILE = "auto"`**、**`AUTO_DETECT_POP = True`** 与 **`USE_BUILTIN_MAJOR_MAP = True`**：
   ```python
   POP_FILE = "auto"                   # 默认自动发现 data/ 下的 population*/roster*（也可填具体文件名或 None）
   POP_KEY = "ppid"                    # 自动按 ^P0000（或常见 ID 表头）识别主键；兼容 Excel 浮点 .0 与前导零
   SURVEY_KEY = "ppid"                 # Step 1.5 清理后的问卷主键列
   EMAIL_KEY = False                   # 按 ppid 合并保持 False；仅按同域邮箱匹配 @ 前缀时才设 True

   # 以下均留空即自动识别：自动将 class level / gender / res comm / ethnicity / major / curriculum / school /
   # first_gen / international / transfer / pell 等重命名为标准名并并入分组，同时自动跳过姓名/邮箱/电话等 PII 列！
   POP_RENAME = {}                     # 仅当贵校有特殊列名时覆写，如 {"Banner Dept": "school"}
   POP_COLUMNS = []                    # 留空自动纳入已识别人口列；显式填写则严格只用所列字段
   POP_VALUES = {}                     # 叠加在 USE_POP_DEFAULTS（FR/SO/JR/SR、R/C、F/M 等）之上的自定义替换
   LOOKUP_FILE = None                  # 留空自动启用 3 层 major_to_school；也可指定单项目对照表
   LOOKUP_KEY = "curriculum"

   # 可选：把问卷内背景/切面题复制为 demo_ 分组对比（默认 [] 会在 Step 2.3 终端打印可复制建议；
   # 设为 "auto" 则自动启用全部未与名册重复的高置信问卷人口题，如 First gen status）
   GROUP_COLUMNS = []                  # 或 "auto" / ["First gen status"]
   SKIP_QUESTIONS = []                 # 若只想作分组不想单独作为问卷题出图，把该列名加入此处
   ```
3. **体检并运行到 Step 3**：
   ```bash
   survey check
   survey run --through 3
   ```
4. **打开两张前置诊断表核查识别与匹配质量（零 `ERROR` 再往下跑）**：
   - **`data/2.1_1_0pop_prep.xlsx`（四页签前置诊断 + 动态识别 + `major_to_school` 闭环，报错前必写）**：
     - **`Pop_Diagnostics`**：置顶列出所有 `ERROR` / `WARN`（如重名列 `DUPLICATE_POP_COLUMN`、多候选名册、缺 `POP_KEY` 等）与 step-by-step 修复指引；全部 `OK` 再往下跑。
     - **`Column_Auto_Detect`**：确认 `ppid_key`、`auto_demo` 列识别准确，且 `First Name` / `Email` 等已标 `skipped_pii`。
     - **`Unmapped_Majors` 与只追加不覆盖的 `local_overrides/major_to_school.xlsx`（Step-by-Step 维护闭环）**：
       - **机构主表放在哪里（升级永不覆盖、永不推送到公开 GitHub）**：仓库根目录 **`local_overrides/major_to_school.xlsx`**（默认已被 `.gitignore` 忽略，本机全部问卷自动复用）。推荐 8 列结构：`curriculum`、`school`、`program_group`（可选二级学科组）、`school_num`、`review_status`（`Approved` / `Needs Review`）、`added_date`、`added_by_project`、`notes`（另可附带 `School_Reference` 参考页签）。
       - **第 A 步 · 严格限定本校学院猜测（`STRICT_INSTITUTIONAL_SCHOOLS = "auto"`）**：一旦 `local_overrides/major_to_school.xlsx` 含贵校完整对照（`>= 10` 行或 `>= 3` 个学院或含 `review_status` 列），Step 2.1 自动跳过通用内置 CSV，仅从贵校已有映射中动态学习学科归属，**绝不编造校外学院名**（无法匹配时标为 `Unknown (please review)`）。
       - **第 B 步 · 只追加、绝不覆盖（`AUTO_APPEND_MAJOR_MAP = True`）**：每次跑新问卷遇到未收录专业，代码自动按大小写不敏感去重后**仅在表尾追加新行**（**绝不覆盖或改动你已手改/审阅过的旧行与附表**），自动填好日期、来源问卷名、建议 `school`/`program_group`、浅黄高亮 `review_status = "Needs Review"`，并默认当次即刻启用（`AUTO_APPEND_USE_GUESSED_IMMEDIATELY = True`）。
       - **第 C 步 · 30 秒人工审阅签核**：直接用 Excel 打开 **`local_overrides/major_to_school.xlsx`** → 筛选 `review_status == "Needs Review"`（浅黄行）→ 核对或直接手改 `school` / `program_group` → 改为 `Approved` 保存 → 重跑 `survey run --through 3`（下次所有问卷自动继承；只要仍有活跃行处于 `Needs Review`，`output/execution_log.md` 与 `survey check` 均会持续温和提醒）。
       - **第 D 步 · 二级学科组与小样本护栏（`INCLUDE_PROGRAM_GROUP = True`）**：主表含 `program_group` 列时，自动在 `demo_school` 之外同步生成二级 `demo_program_group`，并在某子学科人数 `< PROGRAM_GROUP_MIN_N`（默认 `10`）时自动折叠为 `"{School} - Other"`，兼顾院内细粒度洞察与统计稳健性。
     - **`Active_Major_Sources`**：查看生效优先级（① 项目 `LOOKUP_FILE` > ② `local_overrides/major_to_school.xlsx` > ③ 包内置 `helperfunction/0.setup/major_to_school.csv`，严格本校模式下自动跳过第 3 层）与学生覆盖率。
   - **`data/2.1_2_0merge_gp_prep.xlsx`（主键合并质量核查）**：
     - 核对 `column_overlap`（零重名）、`roster_key_uniqueness`（名册主键唯一）、`key_format_normalization`（自动清理的浮点 `.0`/空白计数，以及是否触发 `WARN: LEADING_ZERO_MISMATCH` 前导零位数不一致预警）和 `survey_roster_match_rate`（匹配率与未匹配样例）。
   - **`data/2.3_0crosstab_gp_prep.xlsx`（问卷内分组候选自动发现 + 终端一键复制建议）**：
     - Step 2.3 自动扫描问卷中的身份/背景与场景切面题（自动排除态度量表、数值题与名册已覆盖的 `demo_*` 维度，防止重复建组），并直接在终端打印可复制粘贴到 `src/0.setup/0_2population.py` 的 `GROUP_COLUMNS` / `SKIP_QUESTIONS` 建议（或直接设 `GROUP_COLUMNS = "auto"` 自动启用全部高置信候选列）。

</details>

---

### Step 4（可选）：接入历年历史数据并匹配新旧题干（`0_4history.py`、`data/4.*`）

> 模板默认 **`HISTORY_FILE = "auto"`**：无历史文件时自动跳过、直接进入 **Step 5–8**；若建项目时已传 `--history` 或已将 `history_*.csv` 拖入 `data/`，跑 `survey run --through 4` 即自动接入。

1. **导入历史表到 `data/`（两种方式任选）**：
   - 建项目时传 `survey new ... --history path/to/last_year/data/4.3merged.csv`（自动拷入并改名为 `data/history_4.3merged.csv` 防止被 Step 4.3 覆盖）；
   - 或后续手动复制到 **`data/`** 并命名为 `history_2025.csv` / `prior_year.xlsx`（默认 `HISTORY_FILE = "auto"` 自动发现；其他来源须为**仅含年度总体的汇总表**，勿传含人口分组的 `4.4full_pct.xlsx` / `7.1tableau.xlsx`，自动兼容 `long` / `item` / `wide` 及 `0.56` / `"56%"`）。
2. **按需微调 `src/0.setup/0_4history.py`（默认自动发现，通常无需修改）**：
   ```python
   HISTORY_FILE = "auto"               # 默认自动发现 data/ 下的 history*/prior*/prev*；也可填具体文件名或 None
   HISTORY_LAYOUT = "auto"             # 自动识别 long / item / wide
   QA_MAP_FILE = "auto"                # 默认自动发现 data/qa_map* / history_map*（无文件时自动跳过；拖入 qa_map.xlsx 直接重跑即生效）
   HISTORY_RECENT_YEARS = 5            # 默认 5 = 展示最近 5 年（含本年）；设为 None = 显示全部历史年份
   HISTORY_EXCLUDE_YEARS = []          # 可选：显式剔除指定年份，例如 [2022]
   ```
3. **运行第 1 轮自动匹配**：执行 `survey run --through 4`：
   - **直接跑通**：全部历史题已自动对齐，跳去 **Step 5–8**。
   - **提示漏 Recode 或未匹配（在 `4.2` 安全暂停）**：
     - 标为漏重编码：传 **`data/4.1_2ai_recode_prompt.txt`** 给 AI 下载 `recode_patch.xlsx` 回填 Step 1.3 后重跑。
     - 题干改写/停用：少量手工改 **`data/4.1_2qa_map_template.xlsx`**（停用题留空）另存为 `data/qa_map.xlsx`；大量直接上传 **`data/4.1_2ai_match_prompt.txt`** 给 AI，**直接下载生成的 `qa_map.xlsx` 拖进 `data/`**。
4. **即放即用并验收（零改配置）**：直接把 **`qa_map.xlsx`** 拖进 **`data/`** 重跑 `survey run --through 4` 即可——默认 **`QA_MAP_FILE = "auto"`** 会自动识别（严格跳过 `4.1_2qa_map_template.xlsx` 与 `4.1_2map_fullqa.xlsx`），并在 `output/execution_log.md` 与 `survey check` 中记录命中文件名。（仅需强制指定或关闭时才改 `0_4history.py`。）

<details>
<summary><strong>点击展开：Step 4 常见报错与一键排错（漏 Recode、同年多对一冲突、源表重复、百分比越界等）</strong></summary>

| 报错 / 诊断标志 | 常见原因 | 一步到位处理方式 |
|---|---|---|
| **`4.1_2` 标为 `ERROR: RECODE_MISMATCH_WITH_HISTORY`**<br/>（自动生成 `data/4.1_2ai_recode_prompt.txt`） | 往年已合并为二元标签（如 `... enroll here Yes`），但本年同题漏重编码仍保留多级选项（如 `Definitely` + `Probably`）。 | **勿在 `qa_map.xlsx` 硬映射多行！**传 **`data/4.1_2ai_recode_prompt.txt`** 给 AI 下载 **`recode_patch.xlsx`**，拖入 `data/`（或 `local_overrides/recode_map.xlsx` 永久生效），直接重跑 `survey run --through 4` 即可（默认 `RECODE_MAP_FILE = "auto"` 自动加载）。 |
| **`4.2` 报错：`同年多个历史行映射到相同题答`**<br/>（`4.1_2map_fullqa.xlsx` 置顶 `ERROR: DUPLICATE_TARGET_SAME_YEAR`） | **同一历史年份** 2+ 条 `history_qa` 指向同一 `current_qa`（撞上了同年已自动占用的题，或往年拆分多级量表而今年合并）。*注：不同年份映射到同一 `current_qa` 完全合法。* | 打开 **`data/4.1_2map_fullqa.xlsx`** 查看冲突年份与项：<br/>1. **多余/停用旧子项**：在 `qa_map.xlsx` 仅保留 1 条匹配，其余冲突行 `current_qa` **留空**排除。<br/>2. **往年未折叠单选题想合并**：确认同题且分母 `total_n` 一致后，先在源历史表合并为一行（`count` 相加、重算 `percent`）；否则留空排除。 |
| **`4.1_1` 报错：`历史源文件自身存在重复的 (年份, history_qa) 行`** | 历史源表自身同年度重复（常见：误传含人口分组的 `4.4full_pct.xlsx` / `7.1tableau.xlsx`）。 | 换用仅含年度总体的汇总表（如去年 `data/4.3merged.csv`）或先去重。 |
| **`4.1_2` 标为 `ERROR: INVALID_MAPPED_CURRENT_QA`** 或 **映射表重复 `history_qa`** | 填了不存在于本年 `data/4.0current.xlsx` 的字符串，或同一 `history_qa` 写了多行。 | 对照 `4.1_2map_fullqa.xlsx` 的 `suggestion` 改为本年精确原文（或留空排除）并删去重复行。 |
| **`4.2` 报错：`历史百分比应为 0 到 1 的比例`** | 比例写成了裸数字 `56` 而非 `0.56` 或 `"56%"`。 | 除以 100 转为 `0–1` 小数（或加上 `%`）后重跑。 |
| **`4.3` 报错：`题答与年份重复`** | 历史表混入了本年年份，或 `0_0filepath.py` 的 `YEAR` 忘改与去年重号。 | 核对 `0_0filepath.py` 的 `YEAR` 或删去历史表中的本年行。 |

</details>

---

### Step 5–8：导出 Tableau 宽表、分组图册与自动预备报告草稿（`5.*`–`8.*`、`output/`）

```bash
survey run --through 7    # Step 5–7：产出 output/7.1tableau.xlsx（MASK_N=5 + Wilson CI + Fisher + BH-FDR）与 output/7.2group_effects.xlsx（Δpp + 95% CI + OR）
survey run --through 8    # Step 8：APA N=/n= 统一排序图册 + 多题 Δpp 森林图 + 双层 report_for_siggroup.docx + Step 9/10 初稿与提示词
survey status             # 随时查看已完成阶段、执行日志、待审阅 major_to_school 行数与下一步建议
```

- **Step 7–8 一键产出全部统计表、森林图与双层图册**（默认已开 `CHARTS = True`、`AUTO_CHART_DEMO_GROUPS = True`、`FOREST_PLOT = True`、`CHART_DOC = True`）：
  - **Step 7 统计表**：`output/7.1tableau.xlsx`（`MASK_N = 5` 掩码、95% Wilson 区间、卡方/Fisher 精确检验 + BH-FDR `q_value_fdr`）与 **`output/7.2group_effects.xlsx`**（3 页签效应量工作簿：`diff_pp` + 95% Newcombe-Wilson CI、BH-FDR `q_value_fdr`、Haldane-Anscombe OR、可选 G-computation 协变量调整及 `Unstable / Small n` 护栏）。
  - **总体 / 趋势 / 双层 `siggroup` 总图册**：`output/overall/`、`output/year/`（默认近 5 年趋势）、**`output/siggroup/_forest/`**（出版级多题 `Δpp` + 95% CI 森林图）、**`output/siggroup/report_for_siggroup.docx`**（**Part 1: Executive Forest Plot Overview** + **Part 2: Selected Subgroup Breakdowns**，仅收录通过 `SIGGROUP_RULE = "both"` 且 `n >= 10` 的精选图）以及各分组子目录 `output/siggroup/<group>/`。
  - **Step 9/10 自动起跑包（纯 Python 自动生成）**：`output/9.0_report_draft.ipynb`（自动嵌入森林图与 `Δpp [95% CI]` 摘要；若 `src/9pdf/9.1_2dynamic.ipynb` 未手改则自动预填）、`data/9.0_ai_report_prompt.txt` 与 `data/10.0_ai_ppt_prompt.txt`。
- **下一步**：核对 `output/7.1tableau.xlsx`、`output/7.2group_effects.xlsx` 与 Word 图册数字无误后，如只需 Tableau 与图册即可交付；如需正式 PDF/DOCX 报告、汇报 PPT 或质性整合，直接进入 **Step 9–11**。

<details>
<summary><strong>点击展开：Group Comparison Analysis 实操指南（显著性/实际差异检验 → 分组图册与 <code>SIG_CHARTS_ONLY</code>）</strong></summary>

1. **在 `src/0.setup/0_7tableau.py` 开启分组统计检验、实际差异与展示名称**（`TEST_GROUPS`、`PRACTICAL_GROUPS`、`INCLUDE_GROUPS`、`GROUP_LABELS` 均对**大小写、下划线与空格不敏感**，写 `"class"` / `"Class"` 或 `"res_comm"` / `"Res Comm"` / `"Res comm"` 均可准确命中，不再因 Step 6.5 首字母大写/下划线转空格而静默跳过）：
   ```python
   from helperfunction import MASK_N, WILSON_UNSTABLE_PP, USE_FISHER_FALLBACK, USE_DEFAULT_GROUP_LABELS

   # 1) 统计显著性检验：默认 "auto" 自动对除 Overall/Year 外的全部分组检验（如含非互斥人群请改为显式列表）；
   #    自动排除 total_n < MASK_N 的掩码小亚组，观察与期望频数 >= 5 跑卡方 chi2，否则自动回退 Fisher 精确检验
   TEST_GROUPS = "auto"          # 或显式列表：["class", "gender", "res_comm", "school"]

   # 2) 实际差异检验：默认 "auto" 自动计算同组未屏蔽亚组最高与最低比例的百分点差（>=3/5/10pp 标 ' / '' / '''）
   PRACTICAL_GROUPS = "auto"

   # 3) 导出分组筛选与友好显示名（默认已内置 class→Class Level、res_comm→Residency、school→School / College 等）
   INCLUDE_GROUPS = []
   GROUP_LABELS = {}             # 仅在需要覆盖或新增自定义展示名时填写，如 {"first gen status": "First-Gen Status"}
   ```
   > 跑完 `survey run --through 7` 后，在 **`output/7.1tableau.xlsx`** 重点查看：`group_sec`（分组名）、`group_detail`（亚组名）、`total_n`、`percent_txt`（小样本标 `masked`）、`wilson_ci_txt` / `unstable_ci`、`test_method`（`chi2` / `fisher_exact` / `fisher_mc`）、`p_value`、`statistical significance`（`p < 0.001` / `p < 0.01` / `p ≥ 0.01` / `Not tested`）、`range_pp` 与 `practical significance`。
2. **查看分组效应量汇总表（`output/7.2group_effects.xlsx`）与双层 `output/siggroup/report_for_siggroup.docx`**：
   - **Step 7.2（`output/7.2group_effects.xlsx`）**：自动计算所有可比正向题项的百分点差（**`Δpp` + 95% Newcombe-Wilson CI**）、双侧 `p_value`、**BH-FDR `q_value_fdr`** 与 **Haldane-Anscombe 修正 Odds Ratio**；默认仅纳入 Step 2.1 官方名册人口维度（`SIGGROUP_SOURCE = "roster_only"`，可选 `"all"`），自动拦截 `demo_* × demo_*` 镜像重复图（`SIGGROUP_BLOCK_DEMO_CROSS = True`）。Reference 组自动判定（二分类取最大 `n`；有序分类如 Class Level 取首档；无序多分类如 School 默认 **One-vs-Rest**），极小样本或完全分离模型标为 `Unstable / Small n`。在 `0_7tableau.py` 设 `FOREST_ADJUST_COVARIATES = True`（或协变量列表）可一键切换 G-computation 协变量标准化调整 `Δpp`。
   - **Step 8（`survey run --through 8`）**：全面落地 APA/IR 规范标注（`Overall`/`Year` 全样本大写 **`(N=...)`**，人口分组图小写 **`(n=...)`**，可选 `SHOW_COUNT_ON_BAR = True` 在分母不同柱端输出 `(count/total_n)` 绝不混淆分子分母）、全局统一排序（固有顺序优先锁定；无固有顺序按总体/最新年份/最大 `n` 亚组降序；完整 ~100% 堆叠图默认按末档反向锚点如 `Never` 升序；先全局排序后分页/双栏）及三层输出：
     - `output/overall/` + `output/overall/report_for_overall.docx`
     - `output/year/` + `output/year/report_for_year.docx`（默认近 5 年趋势）
     - **`output/siggroup/_forest/`**：出版级多题 **Forest Plot**（默认 `FOREST_EFFECT_METRIC = "diff_pp"`，可选 `"or"`），深蓝高亮显著项并右侧列印 `Δpp [95% CI]`。
     - **`output/siggroup/report_for_siggroup.docx`**：**双层结构总 Word 图册** — **Part 1: Executive Forest Plot Overview**（维度摘要表 + 多题森林图）+ **Part 2: Selected Subgroup Breakdowns**（仅保留通过严格 `"both"` 门槛的精选明细图）。
     - **`output/siggroup/<group>/`**：精选明细 PNG 及单组图册，自动嵌入 Step 8.7 报告初稿与 Step 9/10 AI 提示词。
3. **按需自定义显著筛选条件、森林图模式或关闭筛选**：
   - 默认筛选规则 **`SIGGROUP_RULE = "both"`**：同时满足 **统计显著（`p < 0.05`，开启 `SIGGROUP_USE_FDR = True` 时为 BH-FDR `q < 0.05`）AND 实际差异 `>= 10pp`**，且满足独立出图门槛 **`SIGGROUP_MIN_SUBGROUP_N = 10`**（保持 Tableau 表 `MASK_N = 5` 隐私掩码不变）。可在 `0_8viz.py` 切换 `"either"` / `"stat"` / `"practical"`，或设 `SIG_CHARTS_ONLY = []` 绘制全量题目。

</details>

---

### Step 9–11（可选）：一键生成正式报告、管理层 PPT 与质性整合（`src/9pdf/`、`src/10ppt/`、`src/11qual/`）

> **前置工具**：Step 9/10 渲染需本机安装 **Quarto**（PDF 另需 LaTeX / TinyTeX）；未安装可直接交付 Step 8 的纯 Python Word 图册 `report_for_<group>.docx`。

**两条极简路线，按需二选一（不再需要手动拼图片路径或抄数字）：**

1. **路线 A（最快 · 零 AI，直接出带图带数初稿报告）**：
   - Step 8 已自动把带精确图片路径与核对数据的初稿预填进 `src/9pdf/9.1_2dynamic.ipynb`（并备份于 `output/9.0_report_draft.ipynb`）。
   - 打开 `src/0.setup/0_0filepath.py` 设 `REPORT_FORMATS = ("docx", "pdf")`（或单选其一），执行 `survey run --through 9` → 在 `output/` 直接拿到成品报告。
2. **路线 B（完整汇报版 · AI 一键生成可下载 `.ipynb`，拖入即渲染）**：
   - **Step 9 正式报告**：上传 **`data/9.0_ai_report_prompt.txt`** 给 AI → 下载 AI 生成的 **`9.1_2dynamic.ipynb`** 覆盖进 **`src/9pdf/`** → 在 `0_0filepath.py` 设 `REPORT_FORMATS = ("docx", "pdf")` → 运行 **`survey run --through 9`**。
   - **Step 10 管理层 PPT**：上传 **`data/10.0_ai_ppt_prompt.txt`** 给 AI → 下载 AI 生成的 **`10.1dynamic.ipynb`** 覆盖进 **`src/10ppt/`** → 在 `0_0filepath.py` 设 `SLIDES = True` → 运行 **`survey run --through 10`**。
   - **Step 11 开放题质性整合（可选加分项）**：从 `data/1.2qual.csv` 提炼匿名原话写入 `src/11qual/11.1_1rawtx.txt` → 回填进上述两份 `.ipynb` 对应章节 → 重跑 **`survey run --through 10`** 输出定稿。

<details>
<summary><strong>点击展开：Step 9–11 详细实操规范（手工微调、PPT <code>slides</code> 格式与 Step 11 质性去标识化步骤）</strong></summary>

- **Step 9 手工微调与母版优先级**：
  - 插图路径须保持相对 `src/9pdf/` 的写法：主图 `![](../../output/year/<图片名>.png)`（或 `overall/`），显著群体差异图 `![](../../output/siggroup/<分组名>/<图片名>.png)`；Step 10 PPT 相对 `output/` 写 `year/<图片名>.png` 或 `siggroup/<分组名>/<图片名>.png`。
  - 若已手动编辑过 `src/9pdf/9.1_2dynamic.ipynb`，后续重跑 `--through 8` **绝不会覆盖**你的修改（仅刷新 `output/9.0_report_draft.ipynb`）。
  - 渲染 PDF 时自动优先使用 `local_overrides/assets/IR.png` 与 `report.tex`（单项目覆盖见 `step_options.py` 的 `PDF_TEMPLATE` / `PDF_LOGO`）。
- **Step 10 手工微调 `src/10ppt/10.1dynamic.ipynb` 格式要求**：
  - 代码单元格须为纯 Python 字面量（`ast.literal_eval` 解析，切勿写 `import` 或 f-string），`image` 为相对本项目 `output/` 的路径（纯文字页留 `""`）：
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
            "image": "year/regular_1_Advising_satisfaction.png",
        },
    ]
    ```
  - 自动优先套用 `local_overrides/assets/reference.pptx`（单项目覆盖见 `step_options.py` 的 `REFERENCE_PPTX`）。
- **Step 11 开放题质性整合流程（人工 + AI 辅助）**：
  1. 在 `src/11qual/11.1_1rawtx.txt` 列出报告/PPT 中需追问“为什么”的重点定量发现。
  2. 打开 **`data/1.2qual.csv`**（注意：每列评论已独立压紧，**行号不代表受访者编号**），逐条发现检索对应开放题列，提炼核心主题与代表原话写回 `11.1_1rawtx.txt`（**务必剔除姓名、邮箱及可反推个人的冷门专业/小群体组合**）。
  3. 把确认后的质性段落插入 `9.1_2dynamic.ipynb` 与 `10.1dynamic.ipynb` 对应章节（删掉“后续收集学生反馈”类重复建议），重跑 `survey run --through 10` 导出最终版。

</details>

---

### Step 12（可选）：学生级回归特征准备与留存预测建模（`12.*`、`output/12_*`）

确保至少跑通 **Step 1–3** 后，执行两轮法导出严格每位学生一行的 **`output/12_student_regression_ready.xlsx`**（自动从重编码前的 `1.2quan.csv` 读取，完整保留李克特原始方差）：

```bash
survey reg-prep   # 第 1 轮：查看 Encoding_Audit / PCA_Loadings / output/12_reg_prep_guide.txt 草稿
                  # 第 2 轮：在 step_options.py 确认命名清晰的 REG_COMPOSITES 后重跑（约 1 秒导出定稿，核查 α 与 VIF < 5）
```

<details>
<summary><strong>点击展开：Step 12 详细两轮指南、8 页签说明与 Python Left-Join 留存逻辑回归模板</strong></summary>

1. **第 1 轮检查 `output/12_student_regression_ready.xlsx`**：
   - `Encoding_Audit`：确认每题数值编码方向（反向题如压力/担忧加入 `REG_REVERSE_ITEMS`，特殊量表文案加入 `REG_SCALE_MAP`）。
   - `PCA_Variance` & `PCA_Loadings`：查看 **KMO**（建议 ≥ 0.60）、**Bartlett p**（< 0.05）与 Varimax 正交旋转载荷。
   - `High_Corr_Pairs` & `Dimension_Reliability`：识别 $|r| \ge 0.70$ 的冗余题对，核查推荐维度的 **Cronbach's α**（≥ 0.70 优良）。
2. **第 2 轮在 `step_options.py` 确认可解释维度并重跑 `survey reg-prep`**：
   ```python
   REG_COMPOSITES = {
       "dim_academic_support": ["Advising satisfaction", "Faculty availability", "Course quality"],
       "dim_campus_belonging": ["Sense of belonging", "Peer connection", "Campus community"],
   }
   REG_REVERSE_ITEMS = ["Financial stress concern"]
   REG_KEEP_STANDALONE = ["Weekly study hours", "Overall satisfaction"]
   ```
   重跑后确认 `Variable_Dictionary` 中预测变量 **VIF < 5**。
3. **最小 Python 横向合并 + Odds Ratio 逻辑回归模板**：
   ```python
   import numpy as np, pandas as pd, statsmodels.formula.api as smf

   enroll = pd.read_excel("enrollment_retention_2026.xlsx", dtype={"ppid": str})
   survey = pd.read_excel("output/12_student_regression_ready.xlsx", sheet_name="Student_Features", dtype={"ppid": str})
   enroll["ppid"], survey["ppid"] = enroll["ppid"].str.strip(), survey["ppid"].str.strip()

   df = enroll.merge(survey, on="ppid", how="left", validate="one_to_one")
   df["survey_responded"] = df["survey_completion_rate"].notna().astype(int)

   resp = df.loc[df["survey_responded"] == 1].dropna(subset=["retained_next_fall", "dim_academic_support", "hs_gpa"])
   m = smf.logit("retained_next_fall ~ dim_academic_support + dim_campus_belonging + hs_gpa + first_gen", data=resp).fit()
   print(pd.DataFrame({"OR": np.exp(m.params), "p": m.pvalues}).round(3))
   ```

</details>

<details>
<summary><strong>点击展开：衔接完整下游留存预测建模模板（<code>examples/retention_modeling/</code> 多学年叠加与多问卷合并）</strong></summary>

1. 将校内官方 Enrollment / GPA / Retention 主表放入 **`examples/retention_modeling/data/`**。
2. 编辑 **`examples/retention_modeling/config.py`** 中的 `SURVEY_SOURCES`，指向 `../2026_student_survey/output/12_student_regression_ready.xlsx`：
   - **同份问卷跨学年纵向叠加**：设为**相同 `prefix`**（如 `"entry_survey"`），自动纵向拼接后按 `(ppid, cohort_year)` 左连接。
   - **同学年多份不同问卷横向合并**：设为**不同 `prefix`**（如 `"entry_survey"` 与 `"end_of_year"`），自动加前缀防重名。
3. 执行体检与全流程（自动完成无回答偏差检验 → 5 折分层 LASSO 交叉验证 → 可解释逻辑回归 OR/AME/VIF → 分学院协变量标准化留存对比）：
   ```bash
   python examples/retention_modeling/run_retention.py --check
   python examples/retention_modeling/run_retention.py
   ```

</details>

---

<details>
<summary><strong>点击展开：项目交付前质量与隐私验收清单（QA Checklist）</strong></summary>

- [ ] **Step 0**：已固定整数 `YEAR`，运行 `survey inspect` 与 `survey check` 且零 `[FAIL]`。
- [ ] **Step 1–3**：已查看 `1.1_0`–`1.4_0`、`2.1_2_0`、`3.0_0` 诊断表；核对 `1.3_0recode_prep.xlsx` 的 `dropped_to_na_n` 确认 `Not Applicable` 等已移出分母且无 `ERROR: PARTIAL_BINARY_RECODE`；核对去重后有效样本量 `N`。
- [ ] **Step 4**（如有历史）：`QA_MAP_FILE` 映射完整、同年份无冲突、年份范围符合预期。
- [ ] **Step 5–8**：确认 `local_overrides/major_to_school.xlsx` 中无遗漏的 `Needs Review` 行；抽检 `output/7.1tableau.xlsx`（`n < MASK_N` 掩码）、`output/7.2group_effects.xlsx`（`Δpp [95% CI]`、`Unstable / Small n`）、APA `N=`/`n=` 标注及双层 `output/siggroup/report_for_siggroup.docx`。
- [ ] **Step 9–11**（如有报告/PPT）：所有引用数字与 `7.1tableau.xlsx` 严格一致；开放题引用已完成去标识化（不含姓名、邮箱或可反推个人的小群体组合）。
- [ ] **Step 12**（如有建模）：核对 `Encoding_Audit` 方向、`Dimension_Reliability`（α）与 `Variable_Dictionary`（VIF < 5），与官方表合并时使用 `dtype={"ppid": str}` 与 `how="left", validate="one_to_one"`。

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

## 定制指南与共享默认配置（单仓库 + `.gitignore` 隔离 `local_overrides/`）

配置按 **单项目 `src/0.setup/` & `step_options.py` ＞ `local_overrides/`（本机全部项目生效，永不入 Git）＞ `helperfunction/` 共享默认** 三层叠加：

| 定制需求 | 推荐位置（全机生效、永不入 Git） | 单项目覆写备选 |
|---|---|---|
| **PDF 报告机构 Logo / 模板** | `local_overrides/assets/IR.png`（及可选 `report.tex`） | `step_options.py` 设 `PDF_TEMPLATE` / `PDF_LOGO` |
| **PPT 幻灯片母版** | `local_overrides/assets/reference.pptx` | `step_options.py` 设 `REFERENCE_PPTX` |
| **机构专属重编码 / 持久化映射表** | **`local_overrides/recode_map.xlsx`**（免代码 Excel）或 `local_overrides/recode_rules.py` | 项目 `0_1.3recode_options.py` 设 `RECODE_MAP_FILE` / `RECODE` |
| **内部操作笔记 / 机构专属 Prompt** | `local_overrides/notes/`（永不被 Git 追踪） | 通用脱敏笔记在 `helperfunction/` |
| **持续积累专业→学院与二级学科组对照表** | 只追加不覆盖的机构主表放 `local_overrides/major_to_school.xlsx`（gitignored、限定本校学院名、自动追加 `Needs Review` 新专业、支持二级 `program_group`）；通用基线在 `helperfunction/0.setup/major_to_school.csv` | 项目 `src/0.setup/0_2population.py` 填 `LOOKUP_FILE` |
| **扩展默认答案与分组显示顺序** | `helperfunction/0.setup/0_5.1nameOrder_sec.py` 的 `ANSWER_ORDER` / `GROUP_ORDER` / `SUBANSWER_ORDER`（`-e` 安装即刻生效） | 项目 `0_5.1nameOrder_sec.py` 注释导入后覆写 |
| **单步覆写算法** | 项目内新建 `src/<对应步骤路径>.py` 定义 `def run(p): ...` | 管线自动优先执行并标注 `[local]` |

> `.gitignore` 已默认忽略 `local_overrides/*`（仅保留 `README.md` 与 `recode_rules.example.py`）和 `examples/**/data|output/*`，日常放入私有文件无需改 `.gitignore`；推送前跑 `git status -uall` 核查，切勿对私有目录用 `git add -f`。

<details>
<summary><strong>点击展开：单项目独立设置速查表（只改当前一份问卷，绝不影响其他项目）</strong></summary>

| 独立定制需求 | 修改当前项目哪个文件 | 怎么写（示例） |
|---|---|---|
| **覆盖任意共享导入常量**（掩码阈值、答案顺序、标签缩写、去重策略等） | 对应 `src/0.setup/0_*.py` | 注释 `from helperfunction import ...` 并直接赋字面量，如 `MASK_N = 10`、`SHORTEN_ANSWERS = False`、`DEDUP_KEEP = "first"`。 |
| **仅保留 1–2 道核心题的原始李克特梯度** | `src/0.setup/0_1.3recode_options.py` | 保持 `USE_DEFAULT_RECODE = True`，将列名加入 `RECODE_EXCLUDE = ["Overall satisfaction"]`。 |
| **仅对某一道题单独改重编码 / 豁免自动去 NA** | `src/0.setup/0_1.3recode_options.py` | `RECODE_BY_QUESTION = {"原题干": {"Acceptable": "Yes"}}`、`RECODE_MAP_FILE = "recode_patch.xlsx"` 或 `NA_KEEP_VALUES = ["Unsure"]`。 |
| **独立控制本项目展示的历史年份** | `src/0.setup/0_4history.py` | `HISTORY_RECENT_YEARS = 3`（只留最近 3 年含本年）或 `HISTORY_EXCLUDE_YEARS = [2022]`。 |
| **独立控制出图分组 / 仅画显著题 / Word 分页** | `src/0.setup/0_8viz.py` | `AUTO_CHART_DEMO_GROUPS = False`、自定义 `CHART_GROUPS`、`SIG_CHARTS_ONLY = ["class_level"]`、`CHART_DOC_PAGE_BREAK = True`。 |
| **多 Sheet Excel、主键正则或空行阈值** | `0_0filepath.py`、`0_1.1kept_col.py` | `SHEET = "Sheet2"`、`PPID_VALUE_PATTERN = r"^U\d{7}$"`、`MIN_ROW_VALUES = 2`。 |
| **单项目专属 PDF 模板 / Logo / PPT 母版** | 项目根目录 `step_options.py` | 设置 `PDF_TEMPLATE`、`PDF_LOGO` 或 `REFERENCE_PPTX` 路径。 |

</details>

<details>
<summary><strong>点击展开：<code>helperfunction/0.setup/</code> 共享默认值速查表（可编辑安装下改一处，全机项目生效）</strong></summary>

| 想统一调整的全局默认项 | 文件（位于 `helperfunction/0.setup/`） | 关键变量 |
|---|---|---|
| 主键正则、空行/空列阈值、平台元数据自动剔除 | `0_1.1kept_col.py` | `PPID_VALUE_PATTERN`、`MIN_ROW_VALUES`、`MIN_COL_VALUES` |
| 开放题长度阈值 | `0_1.2name_qual.py` | `MAX_ANSWER_LENGTH` |
| 共享重编码规则、即放即用 `RECODE_MAP_FILE="auto"` 与自适应 Auto-NA | `0_1.3recode_options.py` | `USE_DEFAULT_RECODE`、`RECODE_MAP_FILE`、`FIS_RULES`、`USE_AUTO_NA`、`DEFAULT_NA_PATTERNS` |
| 名册默认标签、严格本校学院、只追加主表与二级学科组 | `0_2population.py` | `USE_POP_DEFAULTS`、`STRICT_INSTITUTIONAL_SCHOOLS`、`AUTO_APPEND_MAJOR_MAP`、`INCLUDE_PROGRAM_GROUP`、`PROGRAM_GROUP_MIN_N` |
| 多选未勾选补 No / 自动识别选项 / 去重策略 | `0_3.0setup_questions.py` | `FILL_UNCHECKED`、`AUTO_OPTIONS`、`DEDUP_KEEP` |
| 历史年份默认范围、剔除年份与即放即用 `QA_MAP_FILE="auto"` | `0_4history.py` | `QA_MAP_FILE`、`HISTORY_RECENT_YEARS`、`HISTORY_EXCLUDE_YEARS` |
| 答案、分组与子答案显示顺序 | `0_5.1nameOrder_sec.py` | `ANSWER_ORDER`、`GROUP_ORDER`、`SUBANSWER_ORDER` |
| 语境安全缩写开关 | `0_6.2renameRegp_Q.py` | `SHORTEN_ANSWERS` |
| 隐私掩码、Wilson 区间、Fisher 回退、siggroup 门槛与协变量调整 | `0_7tableau.py` | `MASK_N`、`WILSON_UNSTABLE_PP`、`USE_FISHER_FALLBACK`、`SIGGROUP_SOURCE`、`SIGGROUP_MIN_SUBGROUP_N`、`SIGGROUP_USE_FDR`、`FOREST_ADJUST_COVARIATES` |
| APA N=/n= 标注、统一排序、森林图与双层 Word 图册 | `0_8viz.py` | `SIGGROUP_RULE`、`SHOW_COUNT_ON_BAR`、`STACKED_FULL_SORT_MODE`、`FOREST_PLOT`、`FOREST_EFFECT_METRIC`、`CHART_DOC`、`SIGGROUP_DOC` |

</details>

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
│   ├── 0.setup/                    # 共享默认值（答案顺序、MASK_N、重编码与 Auto-NA 规则等）
│   ├── 1.contact_Collect/ ... 7.tableau/  # 拆洗、审计、名册、比例引擎、掩码、Wilson 与 Fisher
│   ├── 8.pdf_viz/ 9pdf/ 10ppt/ 11qual/    # Altair 图表、Word 图册、自动报告初稿/AI 提示词与 Quarto 渲染
│   ├── 12.reg_prep/                # 学生级李克特编码、Varimax PCA、Cronbach's α 与 VIF 导出
│   └── add/                        # 独立贝叶斯层级与协变量调整问卷分析参考模板
├── local_overrides/                # 已入 .gitignore 的机构私有覆写区（Logo/PPT母版/recode_map/内部笔记）
├── examples/
│   └── retention_modeling/         # 下游 6 步留存预测建模配套模板（仅存于 GitHub，不打进 wheel）
├── tests/                          # pytest 测试套件（覆盖 CLI、Python API、诊断表与出图）
├── docs/assets/                    # 仓库海报与真实 Demo 图表
├── pyproject.toml                  # 标准 PEP 621 打包配置与可选依赖组
└── CONTRIBUTING.md                 # 本地开发、测试与发版说明
```

</details>

---

## 常见问题与排错（FAQ & Troubleshooting）

1. **升级或大改 `survey-assess` 软件包之后，已有的旧问卷项目需要删掉重新 `survey new` 吗？**
   **绝大多数情况不需要。** 薄壳项目每次运行都会直接调用最新版 `helperfunction` 的算法、诊断表与共享默认值（`-e` 安装在 `git pull` 后立刻生效）。仅当想显式启用新版新增参数（如 `HISTORY_RECENT_YEARS = 3`、`RECODE_MAP_FILE`、`NA_KEEP_VALUES`）时在对应 `0_*.py` 追加一行即可；若想刷新很老项目的注释骨架，用 `survey new <新名> --template <旧目录> --raw <原表> --year <年份>` 一键迁移即可。
2. **调查延期补收了新问卷（更换原始表），或原始 Excel 有多个 Sheet 怎么办？**
   多 Sheet 在 `0_0filepath.py` 设 `SHEET = "Sheet2"`（或从 `0` 起的序号）。补收更新原始表只需替换 `data/` 内文件（或更新 `RAW_FILE`）并重跑 `survey run --through 8`，配置与历史映射保持不变，旧 PNG 自动清理。
3. **为什么 `Not Applicable` 或 `<strong>Not Applicable</strong>` 不会再拉低百分比？如果某题需要保留 `Unsure` 在分母里怎么办？**
   Step 1.3 内置自动 HTML 清洗与自适应 Auto-NA，会将 `Not Applicable` / `N/A` / `Does not apply` / `Prefer not to say` / `Don't know` / `Unsure` 等移出分母（移出人数透明记在 `data/1.3_0recode_prep.xlsx` 的 `dropped_to_na_n` 列），同时保护 `"None"`、`"No"`、`"Never"`、`"0"` 与 5 点量表 `"Neutral"` 留在分母中。如需豁免某选项，在 `0_1.3recode_options.py` 设 `NA_KEEP_VALUES = ["Unsure"]`。
4. **为什么只跑 `--through 7` 时 `output/` 里没有 `.docx` 图册？重跑第 8 步会删掉 `.docx` 吗？**
   PNG 图表、Word 图册（`output/<group>/report_for_<group>.docx`）与 Step 9/10 自动草稿均在 **Step 8** 生成，请运行 `survey run --through 8`（仅轻量核心安装需补装 `pip install "survey-assess[viz]"`）。重跑 Step 8 时 `CLEAR_OLD_CHART_IMAGES = True` **仅清除旧图片（`.png`/`.jpg`/`.jpeg`）**，绝不删除 `.docx`、`.xlsx` 或 `.pdf`。
5. **调试配置时，如何跳过耗时的 Step 8 出图提速？**
   调清洗/名册/历史规则时跑 `survey run --through 1` / `--through 4` / `--through 7`（秒级完成）；调 Step 12 维度直接跑 `survey reg-prep`（约 1 秒）；也可临时设 `CHARTS = False`。
6. **如何核查当前生效的 `survey-assess` 版本与源码路径，或干净升级？**
   ```bash
   pip show survey-assess && which survey
   python -c "import survey_assess as sa, helperfunction as hf; print('version:', sa.__version__); print('pkg:', sa.__file__); print('helper:', hf.__file__); print('overrides:', hf.describe_active_local_overrides())"
   ```
   若指向旧目录，先执行 `pip uninstall -y survey-assess` 再重装即可。

<details>
<summary><strong>点击展开：更多常见问题（隐私防泄漏、前导零、李克特折叠、Wilson/Fisher、VIF、Quarto、Qualtrics、多学年留存）</strong></summary>

7. **运行 `survey` 或留存 Demo 会不会不小心把真实学生数据提交到 GitHub？**
   不会。仓库及每个项目的 `.gitignore` 均默认忽略 `data/*`、`output/*`、`examples/**/data|output/*` 与 `local_overrides/*`。切勿使用 `git add -f` 提交学生 PII；对外发布开放题评论前务必复查去标识化。
8. **学生编号 `ppid` 带前导零（如 `001042`）或被 Excel 读成 `10042.0`，合并名册时会漏匹配吗？**
   不会静默出错：工具包按文本读取 CSV，并在名册合并前自动剥离纯数字浮点尾随 `.0` 与两端空白、同时严格保留前导零（`"001042.0"` → `"001042"`）；若两侧 Excel 文件原本前导零位数就不一致，`data/2.1_2_0merge_gp_prep.xlsx` 会自动给出 `WARN: LEADING_ZERO_MISMATCH` 预警。`12_student_regression_ready.xlsx` 亦显式写入文本格式（`@`）；手动用 Excel 打开 CSV 时请用“数据 → 从文本导入”将 ID 列设为文本。
9. **为什么我的 1–6 分李克特量表在 Step 1–7 被折成了二元标签？Step 12 会受影响吗？**
   默认 `USE_DEFAULT_RECODE = True` 折叠常见量表以便管理层读图与历年对比；单题需保留原等级时加入 `RECODE_EXCLUDE`。Step 12 默认读重编码前的 `1.2quan.csv`（`REG_USE_RAW_LIKERT = True`），完整保留原始李克特方差。
10. **为什么 `7.1tableau.xlsx` 里部分行显示 `masked`，部分检验显示 `fisher_mc`？**
    `total_n < MASK_N`（默认 `5`）的亚组自动隐藏比例并排除出检验，以免单个极小亚组阻断大组比较；其余未屏蔽亚组只要任意观察或期望频数 `< 5`，即自动从卡方回退至 Fisher 精确检验（2×2 为 `fisher_exact`，R×2 为 `fisher_mc`）。
11. **Step 12 的 `Variable_Dictionary` 里为什么 `survey_completion_rate` 或 `multi_cnt_*` 提示 `High (VIF ≥ 5)`？**
    当全员答完单选题、缺失差异几乎全来自多选题时两者高度线性相关；建模前核查 VIF 列，剔除冗余特征或在 `REG_EXCLUDE_COLS` / `REG_COMPOSITES` 中调整即可。
12. **没有安装 Quarto 或 LaTeX 能用吗？**
    完全可以。Step 1–8（含 PNG 图表、Word `.docx` 图册与自动生成的报告草稿/AI 提示词）、Step 12 与 `examples/retention_modeling/` 均 100% 纯 Python；仅 Step 9/10 渲染正式 PDF/DOCX/PPTX 时调用 Quarto（PDF 另需 LaTeX）。
13. **同时支持 Alchemer 和 Qualtrics 导出吗？**
    支持。`survey inspect` 同时识别 Alchemer（`选项:题干`）与 Qualtrics（`题干 - 选项` / `题干:选项`）。若 Qualtrics 导出表含第二行 ImportId 元信息行，放入 `data/` 前先删去该多余表头行即可。
14. **下游留存模型能否同时合并多个学年、多份不同问卷？**
    可以。在 `examples/retention_modeling/config.py` 的 `SURVEY_SOURCES` 中：同份问卷跨学年用**相同 `prefix`**（纵向叠加），同学年多份不同问卷用**不同 `prefix`**（横向合并加前缀），始终以官方 Enrollment/Retention 表为左表。
15. **如何改一次共享规则让所有本地问卷项目立刻生效？**
    使用可编辑模式安装（`pip install -e ".[all,dev]"`）；修改 `helperfunction/0.setup/` 或在 `local_overrides/recode_map.xlsx` 追加规则后，本机所有项目下次运行立即生效。

</details>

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
  version      = {1.6.0},
  url          = {https://github.com/ZhouLinli/survey-assess},
  license      = {MIT}
}
```

## 开源许可（License）

Copyright © 2026 Linli Zhou. 本项目采用 [MIT License](LICENSE) 开源发布。
