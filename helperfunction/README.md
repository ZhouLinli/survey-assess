# helperfunction —— 共享分析库（配合 survey_analysis_template 使用）

本目录是**所有问卷分析项目共享的"大脑"**。每个具体项目（如 `2026_student_survey`）只是一个**薄壳**：
它复制 `survey_analysis_template`，在 `src/0.setup/` 里填写**本项目专属**设置，然后 `src/` 里的每一步
都是一行 `from helperfunction import run_xxx as run`，实际逻辑全部在**本目录**里执行。

> 一句话心智模型：
> **helperfunction = 共享逻辑 + 共享预定义数据 + 共享笔记（会被所有项目共用，改一处全体生效）**
> **survey_analysis_template = 过程性外壳：一步步调用 helperfunction 完成问卷分析**

---

## 1. 开始一个新项目

```bash
# 1) 复制模板到与 helperfunction 同级
cp -r survey_analysis_template 2026_MYNEW_SURVEY
cd 2026_MYNEW_SURVEY
# 2) 原始导出放进来（xlsx 或 csv），在 src/0.setup/0_0filepath.py 里填 RAW_FILE / ID / YEAR
# 3) 按需要在 src/0.setup/ 各文件里填“本项目专属”的值（SECTIONS、RECODE、SECTIONS、名册…）
#    —— 共享的默认值（答案顺序、MASK_N 等）不用填，helperfunction 已提供
# 4) 运行
python run.py --through 1      # 只跑到拆分检查
python run.py --through 8      # 生成 Tableau + 年度图
python run.py --list           # 列出所有步骤
python run.py --through 7      # 到 Tableau 表
```

项目 `src/` 里的每个步骤文件都形如：

```python
# src/5.order/5.3ans_num.py
from helperfunction import run_rank_answers as run
```

所以**你几乎永远不需要改 `src/` 里的步骤文件**；要改行为，改 helperfunction。

---

## 2. helperfunction 里到底有哪三类东西

| 类别 | 存什么 | 放在哪 | 长什么样 |
|---|---|---|---|
| **A. 共享逻辑（函数）** | 每一步的算法：拆分、算百分比、排序、出表、画图… | `1.split_raw/ … 8.pdf_viz/ 9pdf/ 10ppt/ 11qual/` | `def run_xxx(p): …` |
| **B. 共享预定义数据/默认值** | 跨问卷都一样的**列表和常量**：答案顺序、分组顺序、子答案顺序、`MASK_N`… | `0.setup/`（**文件名与模板 `src/0.setup` 一一对应**） | `ANSWER_ORDER = [ … ]`、`MASK_N = 5` |
| **C. 共享笔记/说明** | 操作步骤、Tableau/PDF/PPT/定性分析的注意事项 | 与对应步骤同目录的 `*.txt` | 纯文本 |

> **关键点**：`0.setup/` 是"设置类共享值"的家，**文件名刻意和模板 `src/0.setup/` 保持一致**，
> 这样你在模板里看到哪个设置项，到 helperfunction/0.setup 就能看到/改它的共享默认值。

---

## 3. 我要改共享的东西，去哪里改？（更新速查表）

> 改 **helperfunction** 一处，**所有**引用它的项目下次运行都会用到新值。项目里若填了自己的值，则以项目为准。

### B 类：共享预定义 / 默认值（`helperfunction/0.setup/`）

| 想改的东西 | 打开这个文件 | 改哪一行 |
|---|---|---|
| **答案显示顺序**（如加一个新量表选项 / 调顺序） | `0.setup/0_5.1nameOrder_sec.py` | `ANSWER_ORDER = [ … ]` |
| **分组类别顺序**（Yes/No、年级、…） | `0.setup/0_5.1nameOrder_sec.py` | `GROUP_ORDER = [ … ]` |
| **子答案顺序**（多选子项、年份短表） | `0.setup/0_5.1nameOrder_sec.py` | `SUBANSWER_ORDER = [ … ]` |
| 每行/每列最少非空值阈值 | `0.setup/0_1.1kept_col.py` | `MIN_ROW_VALUES` / `MIN_COL_VALUES` |
| 超过多少字符判为开放题 | `0.setup/0_1.2name_qual.py` | `MAX_ANSWER_LENGTH` |
| 是否启用共享替换规则 | `0.setup/0_1.3recode_options.py` | `USE_DEFAULT_RECODE` |
| 名册默认标签（class/gender/…） | `0.setup/0_2population.py` | `USE_POP_DEFAULTS` |
| 未勾选当 No / 同题干检测 / 去重保留哪份 | `0.setup/0_3.0setup_questions.py` | `FILL_UNCHECKED` / `AUTO_OPTIONS` / `DEDUP_KEEP` |
| 量表词缩写（Very important→Very） | `0.setup/0_6.2renameRegp_Q.py` | `SHORTEN_ANSWERS` |
| 小样本屏蔽阈值（分母小于 N 隐藏） | `0.setup/0_7tableau.py` | `MASK_N` |

**示例：给答案顺序加一个新选项**
```python
# 打开 helperfunction/0.setup/0_5.1nameOrder_sec.py，在 ANSWER_ORDER 列表里插入：
ANSWER_ORDER = [
    'Extremely important',
    'Very important',
    'New response option',   # ← 新加在这里（位置 = 显示顺序）
    ...
]
```
保存即可。任何用 helperfunction 的项目下次 `run.py` 都会用上它（除非该项目自己在
`src/0.setup/0_5.1nameOrder_sec.py` 里覆盖了 `ANSWER_ORDER`）。

### A 类：共享逻辑（步骤算法）

| 阶段 | 目录 | 主要内容（`run_*` 函数见各文件 docstring） |
|---|---|---|
| 1 收集/清理 | `1.contact_Collect/` `1.split_raw/` | 拆分定性/定量、去空行、替换、重命名、理清跳转题 |
| 2 加变量 | `2.add_var/` | 分组变量、名册、列合并、打分、交叉 |
| 3 算比例 | `3.calc_pct/` `3.clean_pct/` | 分母/分子、多选/单选/数值题百分比、清洗 |
| 4 加历史 | `4.add_pct/` | 本年/往年/全表合并 |
| 5 排序 | `5.order/` | 章节、子题、答案/分组排序 |
| 6 格式化 | `6.format/` | 题干/答案缩短、显示名、输出选择 |
| 7 Tableau | `7.tableau/` | 小样本屏蔽、显著性、出 Tableau 表 |
| 8 年度图 | `8.pdf_viz/` | 年度对比图（各类图） |
| 9 报告 | `9pdf/` | 渲染 Word/PDF 报告 |
| 10 幻灯片 | `10ppt/` | 渲染 PPT |
| 11 定性 | `11qual/` | 人工步骤，见 `11.0note.txt` |

改算法 = 打开对应 `.py` 改函数体（保持 `run_xxx(p)` 的签名不变，`p` 是本次项目状态对象）。

### C 类：共享笔记（操作手册）

| 主题 | 文件 |
|---|---|
| 总流程 / 复查清单 | `0.setup/0.7notes.txt`、`0.setup/0.7original_review_notes.txt` |
| 跳转/显示逻辑 | `1.split_raw/1.5logic_notes.txt` |
| 名册匹配注意 | `2.add_var/2.1notes.txt` |
| 分母/多选题说明 | `3.calc_pct/3.0notes.txt` |
| 历史映射说明 | `4.add_pct/4.1notes.txt` |
| **Tableau 操作** | `7.tableau/7.0note_tableau_steps.txt` |
| 年度图说明 | `8.pdf_viz/8.0notes.txt` |
| **报告/PDF 提示词** | `9pdf/9.0note_report.txt`、`9pdf/9.0_0prompt_report.txt` |
| **幻灯片提示词** | `10ppt/10.0note.txt` |
| 定性分析提示词 | `11qual/11.0note.txt` |

---

## 4. 模板是怎么"拿到"这些共享值的？（机制，了解即可）

- `helperfunction/__init__.py` 里有一张表 `_MODULES`：名字 → 它所在的文件，
  例如 `_MODULES['ANSWER_ORDER'] = '0.setup/0_5.1nameOrder_sec.py'`。
- 你写 `from helperfunction import ANSWER_ORDER`，Python 就按这张表去加载对应文件并取出
  `ANSWER_ORDER`。**所以"导入 helperfunction 里的名字" = 取出对应文件里那个 `NAME = …` 的定义。**
- 运行管线 `helperfunction/pipeline.py` 会先把 `0.setup/` 里这些共享默认值读进项目对象 `p`，
  再读项目自己的 `src/0.setup/`（项目值覆盖共享值）。步骤代码统一从 `p` 取值（`p.ANSWER_ORDER` 等）。

> 因此模板里 `src/0.setup/0_5.1nameOrder_sec.py` 只需一行
> `from helperfunction import ANSWER_ORDER, GROUP_ORDER, SUBANSWER_ORDER`，
> 就把整份"预定义答案顺序表"接进来了 —— 这就是"在模板里 import 一下即可调用预定义列表"。

---

## 5. 项目里 vs helperfunction，边界怎么划

- **放进 helperfunction（共享，改一处全体生效）**：所有问卷通用的算法；跨问卷通用的列表/默认值
  （答案顺序、`MASK_N` 等）；通用的操作笔记。
- **留在具体项目的 `src/0.setup/`（项目专属）**：本问卷的章节划分 `SECTIONS`、本问卷的重编码
  `RECODE`/`RECODE_BY_QUESTION`、名册文件 `POP_FILE`、`YEAR`/`ID`/`RAW_FILE` 等。

一句话判据：**"换个问卷它还成立吗？"成立 → helperfunction；只对这个问卷成立 → 项目 `src/0.setup/`。**

---

## 6. 极简新项目模式 & 单步覆写（v4 升级）

新版 `pipeline.py` 已内置全部 65 步的默认调度映射：
- **旧项目 100% 兼容**：若项目目录中存在 `src/<步骤>.py`，仍优先执行项目本地脚本。
- **新项目零空壳**：使用新版 `survey_analysis_template` 创建的项目不再包含 65 个两行空壳脚本；步骤级参数统一写在项目根目录的 `step_options.py` 中。
- **单步按需覆写**：如某个特殊项目需要定制单步逻辑，只需在项目中新建同名文件（如 `src/3.clean_pct/3.5filter_pct.py`）并定义 `def run(p): ...`，管线会自动识别并标注 `[local]`。
- **执行预览**：运行 `python run.py --dry-run --through 7` 可先查看每一步将走“内置共享”还是“本地覆写”，不修改任何文件。

---

## 7. 统计稳健性升级与第 12 步学生级回归准备（v5 升级）

- **第 7 步统计增强（`7.tableau/`）**：
  - `7.0maskn.py` 自动为每个未屏蔽比例行计算 **95% Wilson 置信区间**（`wilson_lower`、`wilson_upper`、`wilson_width_pp`、`unstable_ci`），宽度超过 `WILSON_UNSTABLE_PP`（默认 20pp）自动标为不稳定；`7.final.tableau.py` 同步输出 `wilson_ci_txt`。
  - `7.1_1sigtest.py` 在卡方观察或期望频数 `< 5` 时（当 `USE_FISHER_FALLBACK=True`）自动回退至 **Fisher 精确检验**（2×2 精确 / R×2 固定边际多元超几何蒙特卡洛精确检验），并记录 `test_method`（`chi2` / `fisher_exact` / `fisher_mc` / `not_tested`）。
- **第 12 步回归特征准备（`12.reg_prep/`）**：
  - `12.1encode_student.py`：优先保留未折叠原始李克特量表，生成每人一行的数值宽表、多选计数特征与编码审计表。
  - `12.2reduce_explore.py`：计算 Spearman/Pearson 相关性矩阵、高共线性题对、KMO、Bartlett 球形检验、Varimax 正交旋转 PCA 载荷与 Cronbach's α，输出 `output/12_reg_prep_guide.txt`。
  - `12.3build_student_features.py`：生成可直接按 `ppid` 横向合并的多页签 Excel `output/12_student_regression_ready.xlsx`（含 `Student_Features`、`Variable_Dictionary`+VIF、`Dimension_Reliability` 等 8 个页签）及 `output/12_student_features.csv`。
