# `helperfunction` —— 共享分析引擎与跨项目默认值

本目录是所有问卷分析项目共享的**“核心大脑”**。通过 `survey new` 创建的每个具体项目（如 `2026_student_survey`）只是一个**极简配置薄壳**（可放在电脑任意目录，无需与 `helperfunction` 同级）：项目只需在 `src/0.setup/` 与 `step_options.py` 中配置本项目专属规则，流水线调度器 `helperfunction/pipeline.py` 会直接调用本目录的内置共享实现。

> **一句话心智模型：**
> - **`helperfunction/`** = 共享算法 + 共享默认值 + 通用操作笔记（跨项目共用，可编辑安装下改一处全机项目立即生效）
> - **`local_overrides/`** = 机构私有覆写区（Logo / PPT 母版 / 专属重编码 / 内部笔记，已被 `.gitignore` 忽略，永不提交到 GitHub）
> - **具体项目（`2026_student_survey/`）** = 极简配置外壳（只存本项目专属设置与数据产出，支持单步 `[local]` 覆写）

---

## 1. 创建并运行一个新项目

推荐直接使用全局 CLI `survey`（安装 `pip install -e ".[all,dev]"` 后在电脑任意目录可用）：

```bash
# 1) 创建新项目（支持 --template 继承往年规则字典，自动导入 --raw 并锁定 --year）
survey new 2026_student_survey --raw path/to/raw.xlsx
cd 2026_student_survey

# 2) 只读扫描原始表头，对照 output/0_setup_draft.txt 填写 src/0.setup/ 与 step_options.py
survey inspect

# 3) 开跑前体检 & 执行计划预览
survey check
survey run --dry-run --through 8

# 4) 分阶段运行
survey run --through 1      # 拆洗与重编码检查
survey run --through 3      # 名册拼接、衍生变量与本年百分比计算
survey run --through 4      #（可选）接入历年数据并对齐新旧题干
survey run --through 7      # 导出 output/7.1tableau.xlsx（掩码 + Wilson 95% CI + Fisher 回退）
survey run --through 8      # 生成分组 PNG 图表与 Word 图册（report_for_<group>.docx）
survey reg-prep             #（可选）生成第 12 步学生级回归宽表
```

> 兼容提示：在项目根目录使用 `python run.py --inspect / --check / --through 7 / --only-reg-prep` 依然 100% 可用；旧项目 `src/` 下若保留了本地脚本，管线会自动优先执行并标注 `[local]`。

---

## 2. `helperfunction` 里的三类内容

| 类别 | 存什么 | 所在位置 | 形态示例 |
|---|---|---|---|
| **A. 共享算法（步骤引擎）** | 12 个阶段的清洗、诊断、统计、检验、出图与回归降维逻辑 | `1.contact_Collect/` … `10ppt/`、`12.reg_prep/` | `def run_xxx(p): ...` |
| **B. 共享默认值（跨项目常量）** | 跨问卷通用的列表、阈值与默认规则 | `0.setup/`（**文件名与项目 `src/0.setup/` 一一对应**） | `ANSWER_ORDER = [...]`、`MASK_N = 5` |
| **C. 通用操作笔记与提示词** | 各阶段方法说明、Tableau/PDF/PPT/定性分析脱敏指引 | 与对应阶段同目录的 `*.txt` | 纯文本 |

> **命名约定**：`helperfunction/0.setup/` 的文件名刻意与模板项目 `src/0.setup/` 保持一一对应。你在项目配置里看到的任何大写参数，都能在 `helperfunction/0.setup/` 同名文件中找到它的共享默认值。

---

## 3. 共享修改速查表（改一处，本机所有项目生效）

> 前提：使用可编辑模式安装（`pip install -e ".[all,dev]"`）。具体项目若在自己的 `src/0.setup/` 或 `step_options.py` 中定义了同名变量，则以项目配置为准。

### B 类：共享默认值（`helperfunction/0.setup/`）

| 想改的内容 | 文件路径 | 关键变量 |
|---|---|---|
| 主键正则、空行/空列阈值、自动剔除平台元数据 | `0.setup/0_1.1kept_col.py` | `PPID_VALUE_PATTERN`、`MIN_ROW_VALUES`、`MIN_COL_VALUES` |
| 开放题长度阈值与自述判定辅助配置 | `0.setup/0_1.2name_qual.py` | `MAX_ANSWER_LENGTH` |
| 是否启用共享重编码规则（含默认 Top-2-Box） | `0.setup/0_1.3recode_options.py` | `USE_DEFAULT_RECODE`、`FIS_RULES` |
| 历史年份默认范围与剔除年份 | `0.setup/0_4history.py` | `HISTORY_RECENT_YEARS`、`HISTORY_EXCLUDE_YEARS` |
| 名册默认标签映射（class/gender 等） | `0.setup/0_2population.py` | `USE_POP_DEFAULTS` |
| 多选未勾选补 No / 自动识别选项 / 去重保留策略 | `0.setup/0_3.0setup_questions.py` | `FILL_UNCHECKED`、`AUTO_OPTIONS`、`DEDUP_KEEP` |
| **答案、分组与子答案显示顺序** | `0.setup/0_5.1nameOrder_sec.py` | `ANSWER_ORDER`、`GROUP_ORDER`、`SUBANSWER_ORDER` |
| 量表词缩写（如 Very important → Very） | `0.setup/0_6.2renameRegp_Q.py` | `SHORTEN_ANSWERS` |
| 隐私掩码阈值、Wilson 不稳定宽度、Fisher 回退开关 | `0.setup/0_7tableau.py` | `MASK_N`、`WILSON_UNSTABLE_PP`、`USE_FISHER_FALLBACK` |
| 默认出图分组、自动人口分组、旧图片清理与 Word 图册 | `0.setup/0_8viz.py` | `CHART_GROUPS`、`AUTO_CHART_DEMO_GROUPS`、`CLEAR_OLD_CHART_IMAGES`、`CHART_DOC` |

**示例：为所有项目新增一个答案显示顺序**
```python
# 打开 helperfunction/0.setup/0_5.1nameOrder_sec.py，在 ANSWER_ORDER 中插入：
ANSWER_ORDER = [
    'Extremely important',
    'Very important',
    'New response option',   # ← 插入位置即显示顺序
    ...
]
```
保存即可；所有未在项目内覆盖 `ANSWER_ORDER` 的问卷下次运行都会自动应用。

### A 类：共享步骤算法

| 阶段 | 目录 | 核心能力（含内置前置诊断表 `*_prep.xlsx`） |
|---|---|---|
| 1 拆洗 | `1.contact_Collect/`、`1.split_raw/` | 名单清理、列筛选诊断（`1.1_0`）、定性/定量多信号分流与核查（`1.2`）、4 层重编码与三页签审计（`1.3_0recode_prep.xlsx` + AI 补丁提示词）、题干清洗与重名诊断（`1.4_0`）、跳转题整理 |
| 2 加变量 | `2.add_var/` | 衍生分组、名册整理与合并诊断（`2.1_2_0`）、列合并、计分、交叉分组 |
| 3 算比例 | `3.calc_pct/`、`3.clean_pct/` | 题型配置诊断（`3.0_0`）、去重、多选/单选/数值统计、问答清洗与正向汇总 |
| 4 加历史 | `4.add_pct/` | 标准化历史表（`long`/`item`/`wide`/`auto` + 源表去重校验）、三层自动匹配 + 同年多对一冲突诊断 + AI 直出 `qa_map.xlsx` 提示词（`4.1_2`）、多年合并 |
| 5 排序 | `5.order/` | 章节、子节、答案与分组排序 |
| 6 格式化 | `6.format/` | 拆分子答案、缩短题干/答案、显示文本与字段筛选 |
| 7 Tableau | `7.tableau/` | 小样本隐私掩码（`MASK_N`）、**95% Wilson 置信区间**、卡方 + **Fisher 精确检验回退**、实际差异标记 |
| 8 可视化 | `8.pdf_viz/` | 分组 Altair PNG 出图、自动清理旧图（保留 `.docx`）、自动打包分组 Word 图册（`report_for_<group>.docx`） |
| 9 报告 | `9pdf/` | Quarto 渲染 PDF / DOCX 报告（自动优先加载 `local_overrides/assets/`） |
| 10 幻灯片 | `10ppt/` | Quarto 渲染 PPTX 幻灯片（自动优先加载 `local_overrides/assets/reference.pptx`） |
| 11 定性 | `11qual/` | 人工质性分析指引与去标识化提示（见 `11.0note.txt`） |
| 12 回归准备 | `12.reg_prep/` | 原始李克特编码、Spearman/Pearson 相关性、KMO/Bartlett、Varimax PCA、Cronbach's α 与 VIF 诊断，导出 `12_student_regression_ready.xlsx` |

改算法时只需编辑对应 `.py` 文件，保持 `run_xxx(p)` 签名不变（`p` 为当前项目的状态对象）。

### C 类：通用操作笔记

| 主题 | 文件 |
|---|---|
| 总流程与复查清单 | `0.setup/0.7notes.txt`、`0.setup/0.7original_review_notes.txt` |
| 跳转与显示逻辑 | `1.split_raw/1.5logic_notes.txt` |
| 名册匹配注意事项 | `2.add_var/2.1notes.txt` |
| 分母与多选题说明 | `3.calc_pct/3.0notes.txt` |
| 历史映射说明 | `4.add_pct/4.1notes.txt` |
| Tableau 操作说明 | `7.tableau/7.0note_tableau_steps.txt` |
| 出图说明 | `8.pdf_viz/8.0notes.txt` |
| 报告 / PDF 提示词 | `9pdf/9.0note_report.txt`、`9pdf/9.0_0prompt_report.txt` |
| 幻灯片提示词 | `10ppt/10.0note.txt` |
| 定性分析提示词 | `11qual/11.0note.txt` |
| 第 12 步回归准备笔记 | `12.reg_prep/12.0note_reg_prep.txt` |

---

## 4. 调度与覆盖优先级（了解机制即可）

1. **懒加载注册表（`helperfunction/__init__.py`）**：通过 `_MODULES` 映射函数与常量名称到对应模块；写 `from helperfunction import ANSWER_ORDER` 即可直接按需加载。
2. **三层配置覆盖顺序**：`pipeline.py` 启动时先读取 `helperfunction/0.setup/` 默认值 → 再合并 `local_overrides/`（如有机构私有规则/资产）→ 最后读取具体项目的 `src/0.setup/` 与根目录 `step_options.py`（项目配置优先级最高）。
3. **内置步骤 vs. 单步 `[local]` 覆写**：`pipeline.py` 的 `BUILTIN_RUNNERS` 内置了全部步骤调度映射，新项目无需存放任何空壳步骤脚本。若某个特殊项目需定制单步逻辑，只需在项目内新建 `src/<对应步骤路径>.py` 并定义 `def run(p): ...`，管线会自动优先执行并在日志标为 `[local]`。可用 `survey run --dry-run --through 8` 提前预览每一步走“内置共享”还是“本地覆写”。

---

## 5. 边界划分一句话判据

- **放进 `helperfunction/`**：所有高校/所有问卷通用的算法、默认值、通用脱敏笔记（会随仓库开源发布）。
- **放进 `local_overrides/`**：仅限本机构共用的私有 Logo、PPT 母版、专属重编码规则、内部备忘录（被 `.gitignore` 忽略，绝不推送到 GitHub）。
- **留在具体项目的 `src/0.setup/` 与 `step_options.py`**：仅对当前这一份问卷成立的配置（`RAW_FILE`、`YEAR`、`SECTIONS`、`RECODE`、`POP_FILE`、`HISTORY_FILE`、`REG_COMPOSITES` 等）。
