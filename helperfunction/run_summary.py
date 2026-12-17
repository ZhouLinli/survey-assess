"""执行日志（output/execution_log.md）、前置诊断影响标注与终端极简摘要引擎。

核心设计：
1. **所有 `data/*_prep.xlsx` 统一追加 `impact_if_ignored`（不处理的后果）与 `impact_if_fixed`（处理后的效果）两列**，
   打开任意 Excel 诊断表都能直接评估是否需要处理。
2. **每次 `survey run` 覆盖生成分层折叠的 `output/execution_log.md`**：
   - 最顶端标注 Markdown 预览指引（VS Code `Cmd+Shift+V` / `Ctrl+Shift+V`）；
   - 主视图只保留极简要点框架，详细“当前处理 / 解决步骤”与“不处理 vs. 处理后影响对比”逐层收纳在 `<details>` 折叠块内，零大段文字墙。
3. **Bash 终端只打印 6–9 行极简高览**：总结做了什么、提示如何预览 `output/execution_log.md`、列出 Top 审阅项与建议下一步。
"""
from datetime import datetime
import json
from pathlib import Path
import pandas as pd

EXECUTION_LOG_REL = "output/execution_log.md"

PREP_REGISTRY = (
    {
        "filename": "1.1_0select_col_prep.xlsx",
        "stage": 1,
        "label": "1.1 裁列、自动识别 ppid 与平台元数据剔除",
        "sheet": 0,
        "edit_where": "src/0.setup/0_1.1kept_col.py（RENAME / KEEP / EXCLUDE / PPID_VALUE_PATTERN）",
    },
    {
        "filename": "1.2_0qualquan_prep.xlsx",
        "stage": 1,
        "label": "1.2 定性（开放题/please specify）与定量分流",
        "sheet": 0,
        "edit_where": "src/0.setup/0_1.2name_qual.py（QUAL_COLUMNS / QUANT_COLUMNS / QUAL_PATTERNS）",
    },
    {
        "filename": "1.3_0recode_prep.xlsx",
        "stage": 1,
        "label": "1.3 重编码、自动去 NA 与计数题保护审计",
        "sheet": "Column_Recode_Audit",
        "edit_where": "src/0.setup/0_1.3recode_options.py（RECODE_MAP_FILE / RECODE_BY_QUESTION / RECODE_EXCLUDE / NA_KEEP_VALUES）或 local_overrides/recode_map.xlsx",
    },
    {
        "filename": "1.4_0rename_col_prep.xlsx",
        "stage": 1,
        "label": "1.4 清理后列名与重名题干冲突检查",
        "sheet": 0,
        "edit_where": "src/0.setup/0_1.3recode_options.py（COLUMN_RENAME）或 0_1.2name_qual.py（QUAL_COLUMNS）",
    },
    {
        "filename": "2.1_1_0pop_prep.xlsx",
        "stage": 2,
        "label": "2.1 名册动态列识别、PII 跳过与专业→学院覆盖",
        "sheet": "Pop_Diagnostics",
        "extra_sheets": ("Column_Auto_Detect", "Unmapped_Majors"),
        "edit_where": "src/0.setup/0_2population.py（POP_FILE / POP_KEY / POP_RENAME / POP_COLUMNS / POP_VALUES）或 local_overrides/major_to_school.xlsx",
    },
    {
        "filename": "2.1_2_0merge_gp_prep.xlsx",
        "stage": 2,
        "label": "2.1 名册主键合并率、浮点/前导零与冲突检查",
        "sheet": 0,
        "edit_where": "src/0.setup/0_2population.py（POP_KEY / SURVEY_KEY / EMAIL_KEY / POP_RENAME）",
    },
    {
        "filename": "2.3_0crosstab_gp_prep.xlsx",
        "stage": 2,
        "label": "2.3 问卷内分组候选推荐与 GROUP_COLUMNS 核查",
        "sheet": 0,
        "edit_where": "src/0.setup/0_2population.py（GROUP_COLUMNS / SKIP_QUESTIONS）",
    },
    {
        "filename": "3.0_0setup_prep.xlsx",
        "stage": 3,
        "label": "3.0 MULTI / NUMERIC / ID 配置完整性检查",
        "sheet": 0,
        "edit_where": "src/0.setup/0_3.0setup_questions.py（MULTI / NUMERIC / DEDUP_KEEP）或 0_0filepath.py（ID）",
    },
    {
        "filename": "4.1_1_0history_prep.xlsx",
        "stage": 4,
        "label": "4.1 历史源表格式、重复行与年份重叠检查",
        "sheet": 0,
        "edit_where": "src/0.setup/0_4history.py（HISTORY_FILE / HISTORY_LAYOUT / HISTORY_RECENT_YEARS / HISTORY_EXCLUDE_YEARS）",
    },
    {
        "filename": "4.1_2map_fullqa.xlsx",
        "stage": 4,
        "label": "4.1 历史题干对齐、漏 Recode 与同年冲突审计",
        "sheet": 0,
        "edit_where": "src/0.setup/0_4history.py（QA_MAP_FILE）或 0_1.3recode_options.py（RECODE_MAP_FILE）",
    },
    {
        "filename": "7.1_0group_compare_prep.xlsx",
        "stage": 7,
        "label": "7.1 分组显著性/实际差异配置命中与亚组有效人数",
        "sheet": 0,
        "edit_where": "src/0.setup/0_7tableau.py（TEST_GROUPS / PRACTICAL_GROUPS / GROUP_LABELS / INCLUDE_GROUPS / MASK_N）",
    },
)

STEP_TO_PREP_FILES = {
    "1.split_raw/1.1select_col.py": ("1.1_0select_col_prep.xlsx",),
    "1.split_raw/1.2qualquan.py": ("1.2_0qualquan_prep.xlsx",),
    "1.split_raw/1.3recode_value.py": ("1.3_0recode_prep.xlsx",),
    "1.split_raw/1.4rename_col.py": ("1.4_0rename_col_prep.xlsx",),
    "2.add_var/2.1_1pop_gp.py": ("2.1_1_0pop_prep.xlsx",),
    "2.add_var/2.1_2merge_gp.py": ("2.1_2_0merge_gp_prep.xlsx",),
    "2.add_var/2.3crosstab_gp.py": ("2.3_0crosstab_gp_prep.xlsx",),
    "3.calc_pct/3.0_1SETUP_Q.py": ("3.0_0setup_prep.xlsx",),
    "3.calc_pct/3.0_3dedupppid.py": ("3.0_0setup_prep.xlsx",),
    "4.add_pct/4.1_1prep_history.py": ("4.1_1_0history_prep.xlsx",),
    "4.add_pct/4.1_2prep_fullmap.py": ("4.1_2map_fullqa.xlsx",),
    "4.add_pct/4.2update_history.py": ("4.1_2map_fullqa.xlsx",),
    "7.tableau/7.1_1sigtest.py": ("7.1_0group_compare_prep.xlsx",),
}

# 全链路 11 份前置诊断表完整影响知识库（供 Excel impact_if_ignored / impact_if_fixed 与 execution_log.md 共用）
ISSUE_PLAYBOOK = {
    # --- Step 1.1 ---
    "ERROR: FIRST_QUESTION_MATCHED_": {
        "title": "FIRST_QUESTION 未精确命中唯一原始列",
        "current_handling": "Step 1.1 安全中止，尚未执行裁列。",
        "if_ignored": "流水线在 Step 1.1 中断，无法继续后续所有步骤。",
        "where_to_review": "`data/1.1_0select_col_prep.xlsx` 置顶 `ERROR` 行与 `output/0_raw_profile.csv`。",
        "solution": ["打开 `src/0.setup/0_1.1kept_col.py`", "修正 `FIRST_QUESTION` 为精确唯一前缀（或设为 `None` 保留全列）", "重跑 `survey run --through 1`"],
        "if_solved": "Step 1.1 精确裁出目标问卷题并继续后续清洗。",
    },
    "ERROR: DUPLICATE_AFTER_RENAME": {
        "title": "Step 1.1 重命名后产生重复列名",
        "current_handling": "Step 1.1 安全中止，避免后续列定位冲突。",
        "if_ignored": "流水线在 Step 1.1 中断，无法继续。",
        "where_to_review": "`data/1.1_0select_col_prep.xlsx` 置顶 `ERROR: DUPLICATE_AFTER_RENAME` 行。",
        "solution": ["打开 `src/0.setup/0_1.1kept_col.py`", "检查 `RENAME`，确保没有两列同时映射到相同名称", "重跑 `survey run --through 1`"],
        "if_solved": "所有输出列名唯一，顺利进入 Step 1.2 分流。",
    },
    "ERROR: MISSING_KEEP_COL": {
        "title": "KEEP 中配置的列名在原始表中不存在",
        "current_handling": "Step 1.1 标红告警，该列不会被保留。",
        "if_ignored": "你可能丢失本打算保留的 ID 或元数据列（若为主键会导致 Step 3 报错）。",
        "where_to_review": "`data/1.1_0select_col_prep.xlsx` 置顶 `ERROR: MISSING_KEEP_COL` 行。",
        "solution": ["对照 `output/0_raw_profile.csv` 核对原始表头", "修正 `src/0.setup/0_1.1kept_col.py` 的 `KEEP`"],
        "if_solved": "所需 ID/元数据列准确保留进入后续步骤。",
    },
    "ERROR: MISSING_EXCLUDE_COL": {
        "title": "EXCLUDE 中配置的列名在原始表中不存在",
        "current_handling": "该配置项未命中任何列，实际未起剔除作用。",
        "if_ignored": "原本想剔除的列（因拼写偏差）可能仍残留在定量表并被当成问卷题出图。",
        "where_to_review": "`data/1.1_0select_col_prep.xlsx` 的 `ERROR: MISSING_EXCLUDE_COL` 行。",
        "solution": ["打开 `src/0.setup/0_1.1kept_col.py`", "按 `suggestion` 修正或删去无效的 `EXCLUDE` 列名"],
        "if_solved": "无效列准确剔除，问卷题表干净无杂项。",
    },
    "WARN: ID_NOT_PRESENT_AFTER_1.1": {
        "title": "Step 1.1 结束后缺少主键 ID 列",
        "current_handling": "Step 1.1 虽继续执行，但输出表中缺少 `0_0filepath.py` 指定的 `ID` 列。",
        "if_ignored": "运行到 Step 3.0_3 去重时必然报错中断，且无法按 `ppid` 合并名册。",
        "where_to_review": "`data/1.1_0select_col_prep.xlsx` 的 `WARN: ID_NOT_PRESENT_AFTER_1.1` 行。",
        "solution": ["打开 `src/0.setup/0_1.1kept_col.py`", "在 `RENAME` 将实际主键列映射为 `'ppid'`（或调整 `PPID_VALUE_PATTERN`）"],
        "if_solved": "主键贯通全流程，支持名册合并、去重与 Step 12 回归。",
    },
    "WARN: CANDIDATE_DROP_META": {
        "title": "疑似平台元数据/辅助列尚未剔除",
        "current_handling": "当前保留该列并流入后续定量分析，会被当作普通问卷题统计和出图。",
        "if_ignored": "若属系统时间/链接/设备等无分析价值字段，报告和图册中会多出无意义图表。",
        "where_to_review": "`data/1.1_0select_col_prep.xlsx` 的 `WARN: CANDIDATE_DROP_META` 行。",
        "solution": ["确认无分析价值后，打开 `src/0.setup/0_1.1kept_col.py`", "将列名加入 `EXCLUDE = [...]` 并重跑"],
        "if_solved": "产出表与图册只保留真正的调研问题。",
    },
    # --- Step 1.2 ---
    "WARN: HIGH_CARDINALITY_QUAN": {
        "title": "定量表中存在高基数文本列（疑似开放题）",
        "current_handling": "暂留在定量表 `1.2quan.csv`，会被当作多分类单选题展开成数十条选项行。",
        "if_ignored": "若实为开放填空题，图表会被零散长句撑爆；若实为固定下拉项（如专业列表）可忽略。",
        "where_to_review": "`data/1.2_0qualquan_prep.xlsx` 查看 `sample_values` 与 `unique_n`。",
        "solution": ["如确为开放题，打开 `src/0.setup/0_1.2name_qual.py`", "将其加入 `QUAL_COLUMNS = [...]` 后重跑"],
        "if_solved": "自由文本安全归入 `data/1.2qual.csv`，定量图表保持简洁。",
    },
    "INFO: AUTO_QUAL": {
        "title": "已自动分流至开放题表（1.2qual.csv）",
        "current_handling": "该列已移出定量统计表，仅保存在 `data/1.2qual.csv` 供质性阅读。",
        "if_ignored": "对真正开放题或 `Please specify` 填写项完全正确，无需处理；仅当误判定量选择题时才需干预。",
        "where_to_review": "`data/1.2_0qualquan_prep.xlsx` 的 `INFO: AUTO_QUAL` 行。",
        "solution": ["如误将某定量选择题归入开放题，将其加入 `src/0.setup/0_1.2name_qual.py` 的 `QUANT_COLUMNS`"],
        "if_solved": "该列将恢复参与定量百分比计算与出图。",
    },
    # --- Step 1.3 ---
    "ERROR: PARTIAL_BINARY_RECODE": {
        "title": "半残二元重编码（同题混杂二元标签与漏网原始选项）",
        "current_handling": "流水线继续运行，但同题混杂已折叠标签（如 `Yes`/`No`）与未折叠原文，Step 3.5 只过滤 `No` 会导致比例口径错乱。",
        "if_ignored": "该题图表与 Tableau 百分比口径不一致，极易导致汇报解读错误。",
        "where_to_review": "`data/1.3_0recode_prep.xlsx` → `[Column_Recode_Audit]`（并已生成 `data/1.3_0ai_recode_prompt.txt`）。",
        "solution": [
            "将 `data/1.3_0ai_recode_prompt.txt` 传给 AI 下载 `recode_patch.xlsx`",
            "放入 `data/` 并设 `RECODE_MAP_FILE = 'recode_patch.xlsx'`（或把通用规则写入 `local_overrides/recode_map.xlsx` 永久生效）",
            "若刻意保留原多级分布，将该列加入 `0_1.3recode_options.py` 的 `RECODE_EXCLUDE`",
        ],
        "if_solved": "该题选项口径完全统一，正向占比或完整多级分布准确无歧义。",
    },
    "WARN: UNCOLLAPSED_SCALE": {
        "title": "检测到尚未折叠的序数/态度量表",
        "current_handling": "当前保留该题完整多级选项，Step 3–8 按多级堆叠/并列图展示。",
        "if_ignored": "若希望展示多级量表则没问题；若往年按二元口径发布，则与历史趋势口径不对齐。",
        "where_to_review": "`data/1.3_0recode_prep.xlsx` → `[Column_Recode_Audit]`。",
        "solution": [
            "需折叠为二元：用 `data/1.3_0ai_recode_prompt.txt` 生成 `recode_patch.xlsx` 或更新 `local_overrides/recode_map.xlsx`",
            "刻意保留多级：加入 `src/0.setup/0_1.3recode_options.py` 的 `RECODE_EXCLUDE`",
        ],
        "if_solved": "明确锁定该题统计口径，并消除历史趋势口径冲突。",
    },
    # --- Step 1.4 ---
    "ERROR: DUPLICATE_NEW_NAME": {
        "title": "Step 1.4 清理列名后产生重名题干",
        "current_handling": "Step 1.4 安全中止，防止重名题干互相覆盖。",
        "if_ignored": "流水线在 Step 1.4 中断，无法进入 Step 2–8。",
        "where_to_review": "`data/1.4_0rename_col_prep.xlsx` 置顶 `ERROR: DUPLICATE_NEW_NAME` 行。",
        "solution": ["打开 `src/0.setup/0_1.3recode_options.py` 配置 `COLUMN_RENAME` 区分重名列（或将开放题移入 `0_1.2name_qual.py` 的 `QUAL_COLUMNS`）"],
        "if_solved": "每道定量题具备唯一清晰题干，顺利进入后续步骤。",
    },
    "ERROR: EMPTY_NEW_NAME": {
        "title": "Step 1.4 清理后产生空列名",
        "current_handling": "Step 1.4 安全中止，防止空表头流入分析。",
        "if_ignored": "流水线在 Step 1.4 中断。",
        "where_to_review": "`data/1.4_0rename_col_prep.xlsx` 的 `ERROR: EMPTY_NEW_NAME` 行。",
        "solution": ["在 `src/0.setup/0_1.3recode_options.py` 的 `COLUMN_RENAME` 给该列起明确短名，或在 `0_1.1kept_col.py` 排除"],
        "if_solved": "列名为可读短题干，不再触发空列名异常。",
    },
    "WARN: LONG_NEW_NAME": {
        "title": "清理后题干超过 120 字符",
        "current_handling": "保留完整长题干继续分析，出图时自动换行并按 75 字符截断文件名。",
        "if_ignored": "功能完全不受影响，仅图表标题可能较长、略占版面。",
        "where_to_review": "`data/1.4_0rename_col_prep.xlsx` 的 `WARN: LONG_NEW_NAME` 行。",
        "solution": ["可选：在 `0_1.3recode_options.py` 的 `COLUMN_RENAME` 或 `0_6.2renameRegp_Q.py` 的 `QUESTION_PATTERNS` 中精简题干"],
        "if_solved": "图表与 Tableau 标题更简洁美观。",
    },
    # --- Step 2.1_1 ---
    "WARN: UNMAPPED_MAJORS": {
        "title": "名册存在未映射至学院（School）的专业",
        "current_handling": "流水线已跑通；未映射学生在 `demo_school` 记为缺失（`NA`），仍完整计入 `Overall`/`Year` 及其他分组，但不计入 `School / College` 亚组分母与显著性检验。",
        "if_ignored": "`School / College` 样本量偏小且偏向已覆盖学院；若某学院因漏映射跌破 `MASK_N`（5）会被隐私掩码隐藏。",
        "where_to_review": "`data/2.1_1_0pop_prep.xlsx` → `[Unmapped_Majors]`（按学生数降序，前两列为 `curriculum` 与猜测 `guessed_school`）。",
        "solution": [
            "打开 `[Unmapped_Majors]` 核对或修改 `guessed_school`",
            "复制前两列粘贴到 `local_overrides/major_to_school.xlsx`（本机全项目永久复用）或 `helperfunction/0.setup/major_to_school.csv`",
            "重跑 `survey run --through 3` 直至覆盖率 100%",
        ],
        "if_solved": "`School / College` 覆盖率达 100%、亚组检验更稳健，且后续所有项目自动复用。",
    },
    "ERROR: DUPLICATE_POP_COLUMN": {
        "title": "名册存在重名列（导致分组/映射冲突）",
        "current_handling": "Step 2.1 安全中止并已落盘诊断表，防止产生二维重名列报错。",
        "if_ignored": "无法继续执行 Step 2 及后续步骤。",
        "where_to_review": "`data/2.1_1_0pop_prep.xlsx` → `[Pop_Diagnostics]` 与 `[Column_Auto_Detect]` 置顶 `ERROR` 行。",
        "solution": ["确认哪几列改名后重名", "删改原始名册重复表头，或在 `src/0.setup/0_2population.py` 的 `POP_RENAME` 仅保留 1 列映射为该名后重跑"],
        "if_solved": "名册列名唯一无冲突，自动完成专业映射与名册合并。",
    },
    "ERROR: MULTIPLE_AUTO_POP_FILES": {
        "title": "data/ 下检测到多个疑似名册文件",
        "current_handling": "Step 2.1 拒绝盲猜并安全中止。",
        "if_ignored": "无法自动选择名册，流水线在 Step 2.1 中断。",
        "where_to_review": "`data/2.1_1_0pop_prep.xlsx` → `[Pop_Diagnostics]`。",
        "solution": ["在 `src/0.setup/0_2population.py` 将 `POP_FILE` 设为明确文件名（或移走多余旧名册）后重跑"],
        "if_solved": "锁定唯一准确名册文件，恢复自动识别合并。",
    },
    "ERROR: MISSING_POP_KEY": {
        "title": "名册中找不到合并主键 POP_KEY",
        "current_handling": "Step 2.1 安全中止，未能合并名册。",
        "if_ignored": "无法关联学生背景信息，流水线在 Step 2.1 中断。",
        "where_to_review": "`data/2.1_1_0pop_prep.xlsx` → `[Column_Auto_Detect]` 查看名册真实表头。",
        "solution": ["在 `src/0.setup/0_2population.py` 的 `POP_RENAME` 把主键列改名为 `'ppid'`（或修改 `POP_KEY`）后重跑"],
        "if_solved": "主键对齐成功，顺利合并名册人口字段。",
    },
    "ERROR: POP_KEY_IN_POP_COLUMNS": {
        "title": "误将主键列写入 POP_COLUMNS",
        "current_handling": "Step 2.1 安全中止，阻止把唯一学生编号拆成成百上千个人口分组。",
        "if_ignored": "流水线在 Step 2.1 中断。",
        "where_to_review": "`data/2.1_1_0pop_prep.xlsx` → `[Pop_Diagnostics]`。",
        "solution": ["打开 `src/0.setup/0_2population.py`，从 `POP_COLUMNS` 中移除主键列（如 `'ppid'`）"],
        "if_solved": "仅按有意义的人口分类生成分组图册与检验。",
    },
    "ERROR: MISSING_POP_COLUMN": {
        "title": "POP_COLUMNS 中配置的列在名册中不存在",
        "current_handling": "Step 2.1 安全中止并给出相近列提示。",
        "if_ignored": "流水线在 Step 2.1 中断。",
        "where_to_review": "`data/2.1_1_0pop_prep.xlsx` → `[Pop_Diagnostics]` 与 `[Column_Auto_Detect]`。",
        "solution": ["对照 `[Column_Auto_Detect]` 的 `renamed_to` 列，修正 `src/0.setup/0_2population.py` 的 `POP_COLUMNS` 或 `POP_RENAME`"],
        "if_solved": "所有人口分组列准确并入问卷表。",
    },
    "ERROR: INVALID_LOOKUP_FILE": {
        "title": "专业→学院对照表格式不合法",
        "current_handling": "Step 2.1 安全中止。",
        "if_ignored": "无法映射 `school`，流水线在 Step 2.1 中断。",
        "where_to_review": "`data/2.1_1_0pop_prep.xlsx` → `[Pop_Diagnostics]`。",
        "solution": ["确认 `LOOKUP_FILE` 至少包含 `curriculum` 与 `school` 两列且无多余空表头行"],
        "if_solved": "专业对照表正常加载，自动映射 `demo_school`。",
    },
    "ERROR: MISSING_LOOKUP_KEY": {
        "title": "名册中找不到专业对照键 LOOKUP_KEY",
        "current_handling": "Step 2.1 安全中止。",
        "if_ignored": "无法关联 `LOOKUP_FILE`，流水线在 Step 2.1 中断。",
        "where_to_review": "`data/2.1_1_0pop_prep.xlsx` → `[Column_Auto_Detect]`。",
        "solution": ["在 `0_2population.py` 的 `POP_RENAME` 将专业列改名为 `curriculum`（或调整 `LOOKUP_KEY`）"],
        "if_solved": "专业顺利映射至学院 `demo_school`。",
    },
    "ERROR: POP_DERIVED_FAILED": {
        "title": "自定义派生函数 POP_DERIVED 执行失败",
        "current_handling": "Step 2.1 捕获异常并安全中止。",
        "if_ignored": "无法生成派生分组列，流水线中断。",
        "where_to_review": "`data/2.1_1_0pop_prep.xlsx` → `[Pop_Diagnostics]`。",
        "solution": ["核对 `0_2population.py` 中 `POP_DERIVED` 引用的列名是否与 `[Column_Auto_Detect]` 一致"],
        "if_solved": "自定义派生分组正常生成并进入对比分析。",
    },
    "INFO: DUPLICATE_SEMANTIC_SKIPPED": {
        "title": "已跳过同义重复名册列以防撞车",
        "current_handling": "系统仅自动采用优先级更高的一列（如优先用 `Curriculum` 而保留 `Major` 原名），不纳入重复分组。",
        "if_ignored": "默认保留的列通常就是最规范的字段，无需修改。",
        "where_to_review": "`data/2.1_1_0pop_prep.xlsx` → `[Column_Auto_Detect]`。",
        "solution": ["若更想用被跳过的那一列，在 `0_2population.py` 显式配置 `POP_RENAME` 指定该列"],
        "if_solved": "按你偏好的名册列口径生成人口分组。",
    },
    "INFO: NOT_SELECTED": {
        "title": "名册中未自动纳入分组的其他列",
        "current_handling": "系统未自动并入该列，保持分析维度精简可控。",
        "if_ignored": "不影响任何现有分析；仅当需要按该列对比时才需手动加入。",
        "where_to_review": "`data/2.1_1_0pop_prep.xlsx` → `[Column_Auto_Detect]`。",
        "solution": ["如需新增该分组，在 `0_2population.py` 的 `POP_RENAME` / `POP_COLUMNS` 显式加入"],
        "if_solved": "自动为该新维度生成交叉占比、显著性检验与 `siggroup` 图。",
    },
    # --- Step 2.1_2 ---
    "ERROR: MISSING_SURVEY_KEY": {
        "title": "问卷中找不到合并主键 SURVEY_KEY",
        "current_handling": "Step 2.1_2 安全中止，未执行合并。",
        "if_ignored": "无法关联名册，流水线在 Step 2.1_2 中断。",
        "where_to_review": "`data/2.1_2_0merge_gp_prep.xlsx` 与 `data/1.5clear_q.csv` 表头。",
        "solution": ["在 `src/0.setup/0_2population.py` 将 `SURVEY_KEY` 改为 `1.5clear_q.csv` 中的实际主键名（通常为 `'ppid'`）"],
        "if_solved": "问卷与名册按主键顺利左连接。",
    },
    "ERROR: COLUMN_OVERLAP": {
        "title": "名册分析列与问卷列名重名",
        "current_handling": "Step 2.1_2 安全中止，防止覆盖原问卷列。",
        "if_ignored": "流水线在 Step 2.1_2 中断。",
        "where_to_review": "`data/2.1_2_0merge_gp_prep.xlsx` 的 `ERROR: COLUMN_OVERLAP` 行。",
        "solution": ["在 `0_2population.py` 的 `POP_RENAME` 给冲突名册列改名并同步更新 `POP_COLUMNS`"],
        "if_solved": "消除列名冲突，安全并入 `demo_*` 字段。",
    },
    "ERROR: DUPLICATE_ROSTER_KEY": {
        "title": "名册存在重复主键",
        "current_handling": "Step 2.1_2 安全中止，阻止 `many_to_one` 合并导致答卷行数倍增。",
        "if_ignored": "流水线在 Step 2.1_2 中断（若强行合并会严重扭曲样本量与百分比）。",
        "where_to_review": "`data/2.1_2_0merge_gp_prep.xlsx` 的 `roster_key_uniqueness` 行（含重复键样例）。",
        "solution": ["查清是一人多专业重复行还是同名冲突，对名册按主键去重后重跑（或关闭 `EMAIL_KEY`）"],
        "if_solved": "严格满足 `many_to_one` 左连接，每名受访者仅保留 1 行。",
    },
    "WARN: LEADING_ZERO_MISMATCH": {
        "title": "问卷与名册纯数字 ppid 前导零位数不一致",
        "current_handling": "左连接已保留全部答卷，但位数不一致的受访者未能匹配，其所有 `demo_*` 人口字段记为 `NA`。",
        "if_ignored": "大量受访者在人口分组对比中被丢弃，导致分组有效 N 偏低与覆盖偏差。",
        "where_to_review": "`data/2.1_2_0merge_gp_prep.xlsx` 的 `key_format_normalization` 行。",
        "solution": ["将问卷与名册两侧纯数字 `ppid` 统一补齐相同位数（以文本格式导出），保存后重跑 `--through 3`"],
        "if_solved": "名册匹配率跃升（通常接近 100%），各人口分组样本完整。",
    },
    "WARN: LOW_MATCH_RATE": {
        "title": "问卷与名册匹配率低于 70%",
        "current_handling": "左连接保留全部答卷，未匹配行的 `demo_*` 全部记为 `NA`，不计入人口分组分母。",
        "if_ignored": "人口分组仅覆盖少数已匹配人群，结论代表性严重不足。",
        "where_to_review": "`data/2.1_2_0merge_gp_prep.xlsx` 的 `survey_roster_match_rate` 行（含未匹配样例）。",
        "solution": ["对照未匹配样例检查 `SURVEY_KEY` / `POP_KEY` / `EMAIL_KEY` 与名册人群范围，修正后重跑"],
        "if_solved": "匹配率恢复至正常高水平，分组对比准确可靠。",
    },
    "WARN: PARTIAL_UNMATCHED": {
        "title": "少量答卷未匹配到名册",
        "current_handling": "左连接保留全部答卷；未匹配行正常计入 `Overall`/`Year`，但在名册分组记为缺失（不入该组分母）。",
        "if_ignored": "若未匹配者为测试行或非注册学生，直接忽略即可；若属真实漏人则略微降低分组样本量。",
        "where_to_review": "`data/2.1_2_0merge_gp_prep.xlsx` 的 `survey_roster_match_rate` 行。",
        "solution": ["核对未匹配样例：合理记录可忽略；名册漏人则补全后重跑"],
        "if_solved": "未匹配原因透明可解释，或补回遗漏学生的背景分组。",
    },
    "WARN: EMAIL_KEY_ON_NON_EMAIL": {
        "title": "按 ppid/ID 合并时误开了 EMAIL_KEY = True",
        "current_handling": "合并仍可完成，但会额外检查 `@` 截断。",
        "if_ignored": "对不含 `@` 的纯 ID 无实质影响，但配置语义不规范。",
        "where_to_review": "`data/2.1_2_0merge_gp_prep.xlsx` 的 `email_key_sanity` 行。",
        "solution": ["在 `src/0.setup/0_2population.py` 设置 `EMAIL_KEY = False`"],
        "if_solved": "配置清晰准确，`survey check` 零提醒。",
    },
    "WARN: EMPTY_POP_COLUMNS": {
        "title": "未选择任何名册分析列（POP_COLUMNS 为空）",
        "current_handling": "名册仅含主键，合并后未新增任何 `demo_*` 分组列。",
        "if_ignored": "本次分析不会产出任何基于名册的人口分组对比与 `siggroup` 图。",
        "where_to_review": "`data/2.1_1_0pop_prep.xlsx` → `[Column_Auto_Detect]`。",
        "solution": ["打开 `src/0.setup/0_2population.py`，保持 `AUTO_DETECT_POP = True` 或手动填写 `POP_RENAME` 与 `POP_COLUMNS`"],
        "if_solved": "自动并入所选人口字段并生成分组对比与检验。",
    },
    # --- Step 2.3 ---
    "ERROR: MISSING_GROUP_COLUMN": {
        "title": "GROUP_COLUMNS 中指定的问卷列不存在",
        "current_handling": "Step 2.3 安全中止并已写入模糊相近列名。",
        "if_ignored": "流水线在 Step 2.3 中断。",
        "where_to_review": "`data/2.3_0crosstab_gp_prep.xlsx` 置顶 `ERROR` 行与 `data/1.5clear_q.csv`。",
        "solution": ["打开 `src/0.setup/0_2population.py`，按 `suggestion` 更正 `GROUP_COLUMNS` 中的清理后列名"],
        "if_solved": "问卷内题目顺利复制为 `demo_*` 分组变量。",
    },
    "ERROR: DUPLICATE_DEMO_COLUMN": {
        "title": "GROUP_COLUMNS 与名册已有 demo_ 列重名",
        "current_handling": "Step 2.3 安全中止，防止覆盖名册官方口径列。",
        "if_ignored": "流水线在 Step 2.3 中断。",
        "where_to_review": "`data/2.3_0crosstab_gp_prep.xlsx` 置顶 `ERROR` 行。",
        "solution": ["从 `0_2population.py` 的 `GROUP_COLUMNS` 中移除重复列（保留名册官方 `demo_*` 口径）"],
        "if_solved": "避免重复分组，保持单一权威人口口径。",
    },
    "SUGGEST: GROUP_COLUMN": {
        "title": "问卷内发现可作交叉分组的背景/切面题",
        "current_handling": "当前仅作为普通问卷题计算总体占比，尚未生成 `demo_*` 分组对比与 `siggroup` 图。",
        "if_ignored": "完全不影响运行；只是报告中缺少按该维度（如 First-Gen、Course Modality）切分的群体对比。",
        "where_to_review": "`data/2.3_0crosstab_gp_prep.xlsx` 查看候选列与亚组样本量。",
        "solution": [
            "打开 `src/0.setup/0_2population.py` 填入 `GROUP_COLUMNS = [...]`（或设 `GROUP_COLUMNS = \"auto\"`）",
            "若只想作分组不想再单独出单题图，同步加入 `SKIP_QUESTIONS = [...]`",
        ],
        "if_solved": "Step 3–8 自动产出该维度的交叉统计、显著性检验与 `output/siggroup/<group>/` 图表。",
    },
    "INFO: COVERED_BY_ROSTER": {
        "title": "问卷自填人口题已由名册覆盖（自动跳过重复分组）",
        "current_handling": "已自动跳过该列，避免与名册官方 `demo_*` 生成两套重复分组。",
        "if_ignored": "使用名册官方口径更准确；仅当你不想把该自填题再单独出题时才需加 `SKIP_QUESTIONS`。",
        "where_to_review": "`data/2.3_0crosstab_gp_prep.xlsx` 的 `INFO: COVERED_BY_ROSTER` 行。",
        "solution": ["可选：如不想在主体报告重复展示自填人口题，将其加入 `0_2population.py` 的 `SKIP_QUESTIONS`"],
        "if_solved": "避免主体报告中重复展示与名册重合的人口题。",
    },
    "INFO: CONSTANT_SKIP_CANDIDATE": {
        "title": "检测到全表仅 1 个取值的常量列",
        "current_handling": "当前作为普通单题保留（会画出一条 100% 的单柱图）。",
        "if_ignored": "不报错，但图册里会多出一张没有信息量的 100% 常量图。",
        "where_to_review": "`data/2.3_0crosstab_gp_prep.xlsx` 的 `INFO: CONSTANT_SKIP_CANDIDATE` 行。",
        "solution": ["如无展示必要，将其加入 `src/0.setup/0_2population.py` 的 `SKIP_QUESTIONS`"],
        "if_solved": "图册与 Tableau 宽表更精炼，去除无信息量常量题。",
    },
    "INFO: TOO_SMALL_FOR_GROUP": {
        "title": "候选分组列有效亚组不足 2 个",
        "current_handling": "已自动跳过，不推荐作为分组维度。",
        "if_ignored": "完全合理，无需处理（强行分组也会因人数不足被 `MASK_N` 掩码）。",
        "where_to_review": "`data/2.3_0crosstab_gp_prep.xlsx`。",
        "solution": ["无需操作；如确需合并小类后再对比，可在 `step_options.py` 配置 `MUTATE_GROUP_RULES`"],
        "if_solved": "合并小类别后可形成 ≥2 个有效亚组进行统计对比。",
    },
    # --- Step 3.0 ---
    "ERROR: MISSING_ID_COL": {
        "title": "Step 3 缺少唯一受访者主键 ID 列",
        "current_handling": "Step 3.0_3 去重安全中止。",
        "if_ignored": "无法按人去重和计算人数分母，流水线中断。",
        "where_to_review": "`data/3.0_0setup_prep.xlsx` 置顶 `ERROR` 行。",
        "solution": ["在 `0_1.1kept_col.py` 的 `RENAME` 映射 `'ppid'`，或在 `0_0filepath.py` 核对 `ID`"],
        "if_solved": "准确识别每人唯一编号并完成 Step 3 全部统计。",
    },
    "ERROR: NULL_ID_ROWS": {
        "title": "主键 ID 列存在空值行",
        "current_handling": "Step 3.0_3 拒绝把空 ID 的多人错误合并成同一人并安全中止。",
        "if_ignored": "流水线在 Step 3.0_3 中断。",
        "where_to_review": "`data/3.0_0setup_prep.xlsx` 与 `data/1.1raw_selectcol.csv`。",
        "solution": ["清理原始表中的空白测试行/多余表头行，或调高 `0_1.1kept_col.py` 的 `MIN_ROW_VALUES`"],
        "if_solved": "每条有效答卷均有唯一非空主键，去重与分母计算精确。",
    },
    "ERROR: MISSING_MULTI_COL": {
        "title": "MULTI 中的选项列名与 1.5 清理后表头不一致",
        "current_handling": "Step 3.0_1 安全中止并给出最接近的真实列名。",
        "if_ignored": "流水线在 Step 3.0_1 中断。",
        "where_to_review": "`data/3.0_0setup_prep.xlsx` 置顶 `ERROR: MISSING_MULTI_COL` 行。",
        "solution": ["打开 `src/0.setup/0_3.0setup_questions.py`，按 `suggestion` 里的推荐列名更新 `MULTI`"],
        "if_solved": "多选题组准确合并计算复选占比。",
    },
    "ERROR: EMPTY_MULTI_LIST": {
        "title": "MULTI 某题选项列表为空",
        "current_handling": "Step 3.0_1 安全中止。",
        "if_ignored": "流水线中断。",
        "where_to_review": "`data/3.0_0setup_prep.xlsx`。",
        "solution": ["在 `src/0.setup/0_3.0setup_questions.py` 补全或移除空的 `MULTI` 键"],
        "if_solved": "多选题配置合法并通过校验。",
    },
    "ERROR: DUPLICATE_MULTI_OPTION": {
        "title": "同一选项列在 MULTI 中重复配置",
        "current_handling": "Step 3.0_1 安全中止。",
        "if_ignored": "流水线中断。",
        "where_to_review": "`data/3.0_0setup_prep.xlsx`。",
        "solution": ["在 `0_3.0setup_questions.py` 的 `MULTI` 中确保每个选项列只归属 1 组"],
        "if_solved": "避免同一选项被重复统计。",
    },
    "ERROR: OVERLAP_MULTI_NUMERIC": {
        "title": "同一列同时出现在 MULTI 与 NUMERIC 中",
        "current_handling": "Step 3.0_1 安全中止。",
        "if_ignored": "流水线中断。",
        "where_to_review": "`data/3.0_0setup_prep.xlsx`。",
        "solution": ["在 `0_3.0setup_questions.py` 中将其仅保留在 `MULTI` 或 `NUMERIC` 之一"],
        "if_solved": "题型分工明确，顺利计算比例或均值/中位数。",
    },
    "ERROR: MISSING_NUMERIC_COL": {
        "title": "NUMERIC 中配置的数值列不存在",
        "current_handling": "Step 3.0_1 安全中止并给出最相近列名。",
        "if_ignored": "流水线中断。",
        "where_to_review": "`data/3.0_0setup_prep.xlsx`。",
        "solution": ["按 `suggestion` 更新 `src/0.setup/0_3.0setup_questions.py` 的 `NUMERIC`"],
        "if_solved": "连续数值题顺利产出均值与中位数统计。",
    },
    "ERROR: NON_NUMERIC_VALUES": {
        "title": "NUMERIC 数值列混入非数字文本",
        "current_handling": "Step 3.2_5 数值聚合将报错中断。",
        "if_ignored": "流水线在 Step 3.2_5 中断。",
        "where_to_review": "`data/3.0_0setup_prep.xlsx` 查看非法文本样例。",
        "solution": ["在 `0_1.3recode_options.py` 的 `RECODE_BY_QUESTION` 清理该文本（或移出 `NUMERIC` 改作分类题）"],
        "if_solved": "数值列纯数字无脏值，均值与中位数准确计算。",
    },
    "WARN: DUPLICATE_ID_ROWS": {
        "title": "问卷存在同一受访者重复提交",
        "current_handling": "Step 3.0_3 已按 `DEDUP_KEEP`（默认 `'last'`，保留最后一次提交）自动去重。",
        "if_ignored": "保留最新提交已是常规做法，无需干预。",
        "where_to_review": "`data/3.0_0setup_prep.xlsx` 查看重复提交条数。",
        "solution": ["如需保留首次提交而非最后一次，在 `src/0.setup/0_3.0setup_questions.py` 设 `DEDUP_KEEP = 'first'`"],
        "if_solved": "去重规则与研究口径完全一致。",
    },
    # --- Step 4.1_1 ---
    "ERROR: MULTIPLE_AUTO_HISTORY_FILES": {
        "title": "data/ 下检测到多个疑似历史表文件",
        "current_handling": "Step 4.1_1 拒绝盲猜并安全中止。",
        "if_ignored": "流水线在 Step 4.1_1 中断。",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx`。",
        "solution": ["在 `src/0.setup/0_4history.py` 将 `HISTORY_FILE` 设为明确文件名（或设 `None` 跳过）"],
        "if_solved": "锁定准确历史源表，顺利展开历年趋势。",
    },
    "ERROR: DUPLICATE_HISTORY_COLUMNS": {
        "title": "历史源表包含重复表头",
        "current_handling": "Step 4.1_1 安全中止。",
        "if_ignored": "无法解析历史数据，流水线中断。",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx`。",
        "solution": ["打开历史表清理重复列后重跑 `--through 4`"],
        "if_solved": "历史源表结构规范并顺利加载。",
    },
    "ERROR: INVALID_HISTORY_LAYOUT": {
        "title": "无法识别历史源表格式（long/item/wide）",
        "current_handling": "Step 4.1_1 安全中止。",
        "if_ignored": "流水线中断。",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx`。",
        "solution": ["核对历史表是否符合 `long`/`item`/`wide` 三种格式之一（推荐直接用去年 `data/4.3merged.csv` 改名）"],
        "if_solved": "历史数据自动标准化为统一长表参与趋势对比。",
    },
    "ERROR: MISSING_HISTORY_COLUMNS": {
        "title": "历史源表缺少必需列",
        "current_handling": "Step 4.1_1 安全中止。",
        "if_ignored": "流水线中断。",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx`。",
        "solution": ["补齐缺失列或换用去年 `data/4.3merged.csv`"],
        "if_solved": "历史表顺利加载进入题干对齐。",
    },
    "ERROR: NON_NUMERIC_HISTORY_PERCENT": {
        "title": "历史源表比例列含非数字文本",
        "current_handling": "Step 4.1_1 将因无法转数值而中止。",
        "if_ignored": "流水线在 Step 4.1_1 中断。",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx` 查看样例行。",
        "solution": ["将历史表中的 `'N/A'` / `'masked'` / `'-'` 改为留空，确保比例为 `0–1` 小数或 `'56%'`"],
        "if_solved": "历史百分比准确解析进入趋势图。",
    },
    "ERROR: DUPLICATE_HISTORY_SOURCE_ROWS": {
        "title": "历史源表存在同年份重复题答行",
        "current_handling": "Step 4.1_1 安全中止（常见原因：误传含人口分组的 `4.4` 或 `7.1tableau.xlsx`）。",
        "if_ignored": "流水线在 Step 4.1_1 中断。",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx` 查看重复样例。",
        "solution": ["换用仅含年度总体的汇总表（如去年 `data/4.3merged.csv`）或先去重"],
        "if_solved": "每年每题答唯一，历史趋势准确无重复点。",
    },
    "ERROR: INVALID_YEAR_FILTER": {
        "title": "HISTORY_RECENT_YEARS 参数不合法",
        "current_handling": "Step 4.1_1 安全中止。",
        "if_ignored": "流水线中断。",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx`。",
        "solution": ["在 `src/0.setup/0_4history.py` 将 `HISTORY_RECENT_YEARS` 设为正整数（默认 `5`）或 `None`"],
        "if_solved": "按预期年份窗口展示历史趋势。",
    },
    "WARN: PERCENT_OUTSIDE_0_1": {
        "title": "历史比例存在超出 [0, 1] 范围的值",
        "current_handling": "Step 4.1_1 暂行预警；若是普通比例题（非数值题），Step 4.2 将拦截报错。",
        "if_ignored": "若属裸数字 `56`（应为 `0.56` 或 `'56%'`），Step 4.2 会中止；若属数值题均值则正常放行。",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx` 的 `WARN: PERCENT_OUTSIDE_0_1` 行。",
        "solution": ["确认是否为百分比：若是，除以 100 改为 `0.56` 或加 `%` 后重跑"],
        "if_solved": "避免尺度错乱（5600%）并顺利通过 Step 4.2 校验。",
    },
    "WARN: CURRENT_YEAR_IN_HISTORY": {
        "title": "历史表混入了与本年 YEAR 相同的年份",
        "current_handling": "Step 4.1 预警；到 Step 4.3 合并本年与往年时会因同年份重号报错中止。",
        "if_ignored": "运行至 Step 4.3 将失败。",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx` 的 `history_year_overlap` 行。",
        "solution": ["核对 `0_0filepath.py` 的 `YEAR` 是否已更新为今年，或在 `0_4history.py` 把该年加入 `HISTORY_EXCLUDE_YEARS`"],
        "if_solved": "历史与本年年份清晰不重号，顺利生成年度趋势。",
    },
    "WARN: EMPTY_AFTER_YEAR_FILTER": {
        "title": "年份筛选后无剩余历史行",
        "current_handling": "保留 0 行历史，本年趋势仅显示当年。",
        "if_ignored": "不会报错，但 `output/year/` 趋势图将只有今年单年柱子。",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx` 查看源表年份清单。",
        "solution": ["在 `src/0.setup/0_4history.py` 调大 `HISTORY_RECENT_YEARS`（或设为 `None` 显示全部年份）"],
        "if_solved": "多年度历史趋势正常呈现在图表与 Tableau 中。",
    },
    # --- Step 4.1_2 ---
    "ERROR: RECODE_MISMATCH_WITH_HISTORY": {
        "title": "本年漏重编码导致与往年二元口径不一致",
        "current_handling": "Step 4.2 安全暂停，并自动生成 `data/4.1_2ai_recode_prompt.txt`。",
        "if_ignored": "无法完成 Step 4 历史合并。",
        "where_to_review": "`data/4.1_2map_fullqa.xlsx` 置顶 `ERROR: RECODE_MISMATCH_WITH_HISTORY` 行。",
        "solution": ["将 `data/4.1_2ai_recode_prompt.txt` 传给 AI 生成 `recode_patch.xlsx`，接入 Step 1.3 后重跑 `--through 4`"],
        "if_solved": "本年与往年自动精确对齐，无需手工映射多行。",
    },
    "ERROR: UNMATCHED_HISTORY_QA": {
        "title": "存在未匹配的历史题答（题干改写或停用）",
        "current_handling": "Step 4.2 安全暂停，已生成 `data/4.1_2qa_map_template.xlsx` 与 `data/4.1_2ai_match_prompt.txt`。",
        "if_ignored": "流水线暂停在 Step 4.2，直到确认每条历史题的归属或排除。",
        "where_to_review": "`data/4.1_2map_fullqa.xlsx` 与 `data/4.1_2qa_map_template.xlsx`。",
        "solution": ["手工填写模板（停用题留空）或上传 `4.1_2ai_match_prompt.txt` 给 AI 生成 `data/qa_map.xlsx`，设 `QA_MAP_FILE = 'qa_map.xlsx'` 后重跑"],
        "if_solved": "改写题干跨年贯通，停用题干净排除。",
    },
    "ERROR: DUPLICATE_TARGET_SAME_YEAR": {
        "title": "同一年份多条历史行映射到相同本年题答",
        "current_handling": "Step 4.2 安全中止，防止同年份重复加总或覆盖。",
        "if_ignored": "流水线在 Step 4.2 中断。",
        "where_to_review": "`data/4.1_2map_fullqa.xlsx` 置顶 `ERROR: DUPLICATE_TARGET_SAME_YEAR` 行。",
        "solution": ["在 `qa_map.xlsx` 仅保留 1 条 1 对 1 匹配、多余项留空排除（或先在历史源表合并同分母互斥项）"],
        "if_solved": "每年每题答严格 1 对 1，趋势线真实无误。",
    },
    "ERROR: INVALID_MAPPED_CURRENT_QA": {
        "title": "QA_MAP_FILE 中填写了不存在的本年题答字符串",
        "current_handling": "Step 4.2 安全中止。",
        "if_ignored": "流水线中断。",
        "where_to_review": "`data/4.1_2map_fullqa.xlsx` 与 `data/4.0current.xlsx`。",
        "solution": ["按 `suggestion` 修正 `qa_map.xlsx` 中的拼写（需与 `4.0current.xlsx` 完全一致，或留空排除）"],
        "if_solved": "映射表全部精确命中，顺利合并历年数据。",
    },
    # --- Step 7.1 ---
    "WARN: UNMATCHED_": {
        "title": "Step 7 分组检验配置存在未命中拼写",
        "current_handling": "未命中的分组名被忽略，仅对已命中分组执行检验。",
        "if_ignored": "目标分组在 `7.1tableau.xlsx` 显示 `Not tested`/`Not compared`，且不会进入 `output/siggroup/`。",
        "where_to_review": "`data/7.1_0group_compare_prep.xlsx` 置顶 `WARN` 行与下方可用 `group_sec` 清单。",
        "solution": ["打开 `src/0.setup/0_7tableau.py`，按推荐名修正或直接设为 `'auto'` 后重跑 `--through 7`"],
        "if_solved": "所有目标分组均执行卡方/Fisher 检验并自动汇总进 `output/siggroup/report_for_siggroup.docx`。",
    },
    "INFO: INSUFFICIENT_UNMASKED_SUBGROUPS": {
        "title": "分组经 MASK_N 屏蔽后有效亚组不足 2 个",
        "current_handling": "按统计与隐私规范跳过该组检验，标为 `Not tested` / `Not compared`。",
        "if_ignored": "属于正常样本量保护，无需强行干预。",
        "where_to_review": "`data/7.1_0group_compare_prep.xlsx` 查看屏蔽前后亚组数。",
        "solution": ["通常无需修改；若需合并小亚组，可在 `0_2population.py` 的 `POP_VALUES` 归类后再跑"],
        "if_solved": "归类后若达到 ≥2 个满足 `MASK_N` 的亚组，即可恢复组间比较。",
    },
    "INFO: NOT_IN_TEST_OR_PRACTICAL": {
        "title": "该分组当前未开启统计或实际差异检验",
        "current_handling": "保留该分组百分比展示，但不计算 p 值与百分点差，亦不会入选 `output/siggroup/`。",
        "if_ignored": "若本就不需检验（如非互斥分组）则正确；若漏配则会缺少显著性标注。",
        "where_to_review": "`data/7.1_0group_compare_prep.xlsx`。",
        "solution": ["如需检验，在 `src/0.setup/0_7tableau.py` 加入 `TEST_GROUPS` / `PRACTICAL_GROUPS`（或设 `'auto'`）"],
        "if_solved": "该分组纳入显著性检验与 `output/siggroup/` 显著筛选。",
    },
}


def _match_playbook(flag: str, filename: str = "") -> dict:
    """按 flag 精确或前缀匹配决策知识库。"""
    f = str(flag or "").strip()
    if f in ISSUE_PLAYBOOK:
        return ISSUE_PLAYBOOK[f]
    for prefix, entry in ISSUE_PLAYBOOK.items():
        if f.startswith(prefix):
            return entry
    is_err = f.startswith("ERROR:")
    return {
        "title": f or f"{filename} 需核查项",
        "current_handling": "流水线已安全中止并写入诊断表。" if is_err else "流水线已按安全默认值继续执行。",
        "if_ignored": "不修复该 ERROR 将无法继续后续阶段。" if is_err else "流程可跑通，但相关题目/分组口径可能与预期存在偏差。",
        "where_to_review": f"`data/{filename}` 置顶 `{f}` 行。",
        "solution": ["打开对应诊断表，按 `suggestion` 列逐步修改配置并重跑"],
        "if_solved": "消除该告警，确保统计分母、分组口径与图表输出准确。",
    }


def annotate_prep_impacts(df: pd.DataFrame, filename: str = "") -> pd.DataFrame:
    """为任意前置诊断表自动追加 `impact_if_ignored`（不处理的后果）与 `impact_if_fixed`（处理后的效果）两列。
    OK 行保持空白以维持 Excel 简洁可读；完整保留 DataFrame.attrs。
    """
    if df is None or "flag" not in df.columns:
        return df
    out = df.copy()
    saved_attrs = dict(getattr(df, "attrs", {}))
    if out.empty:
        out["impact_if_ignored"] = pd.Series(dtype="object")
        out["impact_if_fixed"] = pd.Series(dtype="object")
        out.attrs = saved_attrs
        return out

    ignored_list = []
    fixed_list = []
    for raw_flag in out["flag"]:
        f = "" if pd.isna(raw_flag) else str(raw_flag).strip()
        if not f or f.startswith("OK"):
            ignored_list.append("")
            fixed_list.append("")
            continue
        # 若单格以 '; ' 拼了多个 flag，取最严重（第一个）匹配
        first_flag = f.split(";", 1)[0].strip()
        pb = _match_playbook(first_flag, filename)
        ignored_list.append(pb["if_ignored"])
        fixed_list.append(pb["if_solved"])

    out["impact_if_ignored"] = ignored_list
    out["impact_if_fixed"] = fixed_list
    out.attrs = saved_attrs
    return out


def add_run_note(p, stage: str, title: str, detail: str, review_file: str | None = None, edit_where: str | None = None, severity: str = "info") -> None:
    """向 Project 实例追加一条结构化动态识别/审阅记录。"""
    notes = getattr(p, "run_notes", None)
    if not isinstance(notes, list):
        return
    notes.append({
        "stage": str(stage),
        "title": str(title),
        "detail": str(detail),
        "review_file": str(review_file) if review_file else "",
        "edit_where": str(edit_where) if edit_where else "",
        "severity": str(severity),
    })


def _safe_read_prep_sheet(path: Path, sheet):
    try:
        return pd.read_excel(path, sheet_name=sheet)
    except Exception:
        try:
            return pd.read_excel(path, sheet_name=0)
        except Exception:
            return None


def scan_prep_diagnostics(project_dir: Path, max_stage: int | None = None) -> list[dict]:
    """扫描项目 data/ 目录下全部已生成的 *_prep.xlsx 诊断表。"""
    data_dir = Path(project_dir) / "data"
    if not data_dir.is_dir():
        return []

    results: list[dict] = []
    for meta in PREP_REGISTRY:
        if max_stage is not None and meta["stage"] > max_stage:
            continue
        path = data_dir / meta["filename"]
        if not path.is_file():
            continue
        df = _safe_read_prep_sheet(path, meta["sheet"])
        if df is None or "flag" not in df.columns:
            continue

        flags = df["flag"].fillna("").astype(str).str.strip()
        n_err = int(flags.str.startswith("ERROR:").sum())
        n_warn = int(flags.str.startswith("WARN:").sum())
        n_suggest = int(flags.str.startswith("SUGGEST:").sum())
        n_info = int(flags.str.startswith("INFO:").sum())

        unmapped_majors_n = 0
        unmapped_majors_preview: list[str] = []
        if meta["filename"] == "2.1_1_0pop_prep.xlsx":
            um_df = _safe_read_prep_sheet(path, "Unmapped_Majors")
            if um_df is not None and not um_df.empty:
                unmapped_majors_n = int(len(um_df))
                for _, r in um_df.head(5).iterrows():
                    curr_v = str(r.iloc[0])
                    guess_v = str(r.iloc[1]) if len(r) > 1 else ""
                    cnt_v = f"n={int(r['student_count'])}" if "student_count" in um_df.columns and pd.notna(r.get("student_count")) else ""
                    unmapped_majors_preview.append(f"`{curr_v}` → `{guess_v}`" + (f" ({cnt_v})" if cnt_v else ""))

        findings: list[dict] = []
        for prefix in ("ERROR:", "WARN:", "SUGGEST:"):
            sub = df.loc[flags.str.startswith(prefix)]
            for _, row in sub.iterrows():
                f_str = str(row.get("flag", "")).strip()
                s_str = str(row.get("suggestion", "")).strip() if "suggestion" in sub.columns and pd.notna(row.get("suggestion")) else ""
                m_str = ""
                for col_cand in ("metric_value", "column", "target", "raw_column", "group_sec", "history_qa"):
                    if col_cand in sub.columns and pd.notna(row.get(col_cand)):
                        val = str(row.get(col_cand)).strip()
                        if val:
                            m_str = val
                            break
                findings.append({"flag": f_str, "detail": m_str, "suggestion": s_str})

        top_flag = findings[0]["flag"] if findings else ""
        top_suggestion = findings[0]["suggestion"] if findings else ""

        suggested_group_cols: list[str] = []
        if meta["filename"] == "2.3_0crosstab_gp_prep.xlsx" and "column" in df.columns:
            suggested_group_cols = df.loc[flags.str.startswith("SUGGEST:"), "column"].astype(str).tolist()

        results.append({
            "filename": meta["filename"],
            "rel_path": f"data/{meta['filename']}",
            "stage": meta["stage"],
            "label": meta["label"],
            "edit_where": meta["edit_where"],
            "n_err": n_err,
            "n_warn": n_warn,
            "n_suggest": n_suggest,
            "n_info": n_info,
            "unmapped_majors_n": unmapped_majors_n,
            "unmapped_majors_preview": unmapped_majors_preview,
            "suggested_group_cols": suggested_group_cols,
            "findings": findings,
            "top_flag": top_flag,
            "top_suggestion": top_suggestion,
            "needs_attention": bool(n_err or n_warn or n_suggest or unmapped_majors_n),
        })
    return results


def _collect_key_outputs(project_dir: Path) -> list[str]:
    out_dir = Path(project_dir) / "output"
    if not out_dir.is_dir():
        return []
    found = []
    for rel in (
        "7.1tableau.xlsx",
        "siggroup/report_for_siggroup.docx",
        "overall/report_for_overall.docx",
        "year/report_for_year.docx",
        "9.0_report_draft.ipynb",
        "12_student_regression_ready.xlsx",
    ):
        if (out_dir / rel).is_file():
            found.append(f"output/{rel}")
    return found


def _recommend_next_step(through: int, only_reg_prep: bool, prep_items: list[dict], project_dir: Path) -> list[str]:
    has_err = any(item["n_err"] > 0 for item in prep_items)
    if has_err:
        err_files = ", ".join(item["rel_path"] for item in prep_items if item["n_err"] > 0)
        return [
            f"在 VS Code 预览 `{EXECUTION_LOG_REL}`（`Cmd+Shift+V`）并打开 `{err_files}` 修复置顶 `ERROR`。",
            f"修复后重跑：`survey run --through {through}`",
        ]

    tips = [f"用 Markdown 预览打开 `{EXECUTION_LOG_REL}`（VS Code 按 `Cmd+Shift+V` / `Ctrl+Shift+V`）按需展开审阅要点。"]
    if only_reg_prep or through >= 12:
        tips.append("核对 `output/12_student_regression_ready.xlsx` 与 `output/12_reg_prep_guide.txt` 后进入建模。")
    elif through == 1:
        tips.append("运行：`survey run --through 3`（名册合并 + 专业映射 + 本年统计）")
    elif through in (2, 3):
        tips.append("有历史数据运行 `survey run --through 4`；无历史数据直接运行 `survey run --through 7`（或 `--through 8` 一步出图）")
    elif through == 4:
        tips.append("运行 `survey run --through 7`（Tableau 宽表）或 `survey run --through 8`（含 `output/siggroup/report_for_siggroup.docx`）")
    elif through in (5, 6, 7):
        tips.append("运行：`survey run --through 8`（生成 `output/siggroup/report_for_siggroup.docx` 与报告初稿）或 `survey reg-prep`")
    elif through == 8:
        tips.append("打开 `output/siggroup/report_for_siggroup.docx` 与 `output/9.0_report_draft.ipynb`；正式渲染进入 Step 9–10，或跑 `survey reg-prep`")
    else:
        tips.append("运行 `survey status` 查看全项目最新进度。")
    return tips


def _md_escape(text: str) -> str:
    return str(text or "").replace("|", "\\|").replace("\n", " ")


def write_execution_log(
    project_dir: Path,
    through: int,
    only_reg_prep: bool,
    total_steps: int,
    elapsed_s: float,
    notes: list[dict],
    prep_items: list[dict],
    failed_step: str | None = None,
    error_msg: str | None = None,
) -> Path:
    """生成分层折叠、高可读性的 Markdown 执行日志 `output/execution_log.md`（每次运行自动覆盖）。"""
    log_path = Path(project_dir) / EXECUTION_LOG_REL
    log_path.parent.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    scope_label = "Step 12 (`--only-reg-prep`)" if only_reg_prep else f"Step 1–{through}"
    status_badge = f"❌ 中断于 `{failed_step}`" if failed_step else "✅ 执行完成"

    total_err = sum(x["n_err"] for x in prep_items)
    total_warn = sum(x["n_warn"] for x in prep_items)
    total_unmapped = sum(x["unmapped_majors_n"] for x in prep_items)
    total_sugg = sum(x["n_suggest"] for x in prep_items)
    health_parts = []
    if total_err:
        health_parts.append(f"❌ **{total_err} ERROR**")
    if total_warn:
        health_parts.append(f"⚠️ **{total_warn} WARN**")
    if total_unmapped:
        health_parts.append(f"⚠️ **{total_unmapped} 未映射专业**")
    if total_sugg:
        health_parts.append(f"💡 **{total_sugg} SUGGEST**")
    health_str = " · ".join(health_parts) if health_parts else "✅ **0 ERROR / 0 WARN / 0 SUGGEST**"

    outputs = _collect_key_outputs(project_dir)
    out_str = " · ".join(f"`{o}`" for o in outputs) if outputs else "仅生成 `data/` 中间表与诊断表"

    lines: list[str] = [
        f"# Execution Log — `{Path(project_dir).name}`",
        "",
        "> **📖 最佳阅读方式（请用 Markdown 预览，勿直接看 raw 源码）**",
        "> - **VS Code / Cursor**：打开本文件后按 **`Cmd + Shift + V`**（Windows/Linux：**`Ctrl + Shift + V`**）或点右上角预览图标，可交互展开/折叠所有明细。",
        "> - **GitHub / Typora / Obsidian**：直接打开即自动渲染折叠块。",
        "> - *本文件在每次 `survey run` 后自动覆盖更新；点击下方 `▶` 按需展开细节。*",
        "",
        "### 一览（At a Glance）",
        "",
        f"- **状态**：{status_badge}（{scope_label} · `{total_steps}` 步 · `{elapsed_s:.2f}s` · `{ts}`）",
        f"- **健康度**：{health_str}",
        f"- **核心产出**：{out_str}",
        "",
    ]

    if failed_step:
        lines.extend([
            f"> **❌ 运行中断于 `{failed_step}`**：`{error_msg or 'see terminal traceback'}`",
            "",
        ])

    # ------------------------------------------------------------------
    # Section 1: Priority Review (clean bullet framework + layered <details>)
    # ------------------------------------------------------------------
    attn_items = [x for x in prep_items if x["needs_attention"]]
    lines.extend([
        "---",
        "",
        "## 1. 重点审阅（仅列需关注项，点击展开方案与影响）",
        "",
    ])

    if not attn_items:
        lines.append("- ✅ 全部诊断表均为 **0 ERROR / 0 WARN / 0 SUGGEST**，当前无需额外处理。")
    else:
        card_idx = 0
        for item in attn_items:
            grouped_by_flag: dict[str, list[dict]] = {}
            for f in item["findings"]:
                grouped_by_flag.setdefault(f["flag"], []).append(f)
            if not grouped_by_flag and item["unmapped_majors_n"] > 0:
                grouped_by_flag["WARN: UNMAPPED_MAJORS"] = [{
                    "flag": "WARN: UNMAPPED_MAJORS",
                    "detail": f"{item['unmapped_majors_n']} unmapped majors",
                    "suggestion": "",
                }]

            for flag_key, entries in grouped_by_flag.items():
                card_idx += 1
                pb = _match_playbook(flag_key, item["filename"])
                icon = "❌" if flag_key.startswith("ERROR:") else ("⚠️" if flag_key.startswith("WARN:") else "💡")
                cnt_tag = f"（{len(entries)} 项）" if len(entries) > 1 else ""
                if flag_key == "WARN: UNMAPPED_MAJORS" and item["unmapped_majors_n"]:
                    cnt_tag = f"（{item['unmapped_majors_n']} 个）"

                # 1-line scannable framework bullet
                lines.append(
                    f"- {icon} **1.{card_idx} {pb['title']}{cnt_tag}** — 核查 `{item['rel_path']}` · 修改 `{item['edit_where']}`"
                )
                lines.append("")

                sample_details = [e["detail"] for e in entries[:4] if e.get("detail")]
                detail_str = " · ".join(f"`{d}`" for d in sample_details) if sample_details else f"`{flag_key}`"
                if flag_key == "WARN: UNMAPPED_MAJORS" and item.get("unmapped_majors_preview"):
                    detail_str = " · ".join(item["unmapped_majors_preview"])

                sol_steps = pb["solution"] if isinstance(pb["solution"], (list, tuple)) else [str(pb["solution"])]

                # Layer 1 collapse: Current Handling + Review + Solution (0-indent for 100% VS Code / GitHub Markdown compatibility)
                lines.extend([
                    "<details>",
                    f"<summary>展开详情：当前如何处理 &amp; 怎么解决（<code>{flag_key}</code>）</summary>",
                    "",
                    f"- **检出项**：{detail_str}",
                    f"- **目前系统如何处理**：{pb['current_handling']}",
                    f"- **在哪里审阅**：{pb['where_to_review']}",
                    "- **推荐解决步骤**：",
                ])
                for step_txt in sol_steps:
                    lines.append(f"  - {step_txt}")
                raw_sugg = entries[0].get("suggestion", "")
                if raw_sugg:
                    lines.append(f"- **精准定位提示**：{raw_sugg}")

                if item["filename"] == "2.3_0crosstab_gp_prep.xlsx" and item.get("suggested_group_cols"):
                    s_cols = item["suggested_group_cols"]
                    lines.extend([
                        "",
                        "```python",
                        "# 复制到 src/0.setup/0_2population.py：",
                        f"GROUP_COLUMNS = {s_cols!r}",
                        f"# 若只想作分组不想单独出单题图，同步加入：SKIP_QUESTIONS = {s_cols!r}",
                        '# 或设 GROUP_COLUMNS = "auto" 自动启用高置信问卷人口题',
                        "```",
                    ])

                # Layer 2 nested collapse: Impact if ignored vs. if solved (on demand!)
                lines.extend([
                    "",
                    "<details>",
                    "<summary>影响对比：不处理会怎样 vs. 解决后会怎样</summary>",
                    "",
                    f"- **如果不处理**：{pb['if_ignored']}",
                    f"- **解决后的影响**：{pb['if_solved']}",
                    "",
                    "</details>",
                    "",
                    "</details>",
                    "",
                ])

    # ------------------------------------------------------------------
    # Section 2: High-level What Was Done + collapsed Dynamic Audit Table
    # ------------------------------------------------------------------
    lines.extend([
        "---",
        "",
        "## 2. 本次做了什么 &amp; 动态自动识别",
        "",
    ])
    if notes:
        for n in notes:
            icon = "⚠️" if n.get("severity") == "warn" else ("💡" if n.get("severity") == "suggest" else "✅")
            lines.append(f"- {icon} **Step {n.get('stage', '')} · {n.get('title', '')}**：{n.get('detail', '')}")
        lines.extend([
            "",
            "<details>",
            f"<summary>展开全部动态识别明细表（共 {len(notes)} 项 — 含核查文件与覆写位置）</summary>",
            "",
            "| 阶段 | 自动识别项 | 识别结果 | 核查文件 | 如需修改（文件与变量） |",
            "|---|---|---|---|---|",
        ])
        for n in notes:
            rev = f"`{n['review_file']}`" if n.get("review_file") else "—"
            ed = f"`{n['edit_where']}`" if n.get("edit_where") else "—"
            lines.append(
                f"| Step {n.get('stage', '')} | **{_md_escape(n.get('title', ''))}** | {_md_escape(n.get('detail', ''))} | {_md_escape(rev)} | {_md_escape(ed)} |"
            )
        lines.extend(["", "</details>"])
    else:
        lines.append(f"- 已完成 {scope_label} 全部预定步骤。")

    # ------------------------------------------------------------------
    # Section 3: Diagnostic Workbooks Index (OK files collapsed!)
    # ------------------------------------------------------------------
    lines.extend([
        "",
        "---",
        "",
        "## 3. 前置诊断表索引（`data/*_prep.xlsx`）",
        "",
        "> 每份 Excel 诊断表均自带 `flag`、`suggestion`、`impact_if_ignored`（不处理后果）与 `impact_if_fixed`（处理后效果）四列。",
        "",
    ])
    ok_items = [x for x in prep_items if not x["needs_attention"]]
    if attn_items:
        lines.extend([
            "| 需关注诊断表 | 状态 | 修改位置 |",
            "|---|---|---|",
        ])
        for item in attn_items:
            parts = []
            if item["n_err"]:
                parts.append(f"❌ {item['n_err']} ERROR")
            if item["n_warn"]:
                parts.append(f"⚠️ {item['n_warn']} WARN")
            if item["unmapped_majors_n"]:
                parts.append(f"⚠️ {item['unmapped_majors_n']} 未映射专业")
            if item["n_suggest"]:
                parts.append(f"💡 {item['n_suggest']} SUGGEST")
            lines.append(f"| `{item['rel_path']}` | {' / '.join(parts)} | `{_md_escape(item['edit_where'])}` |")
        lines.append("")

    if ok_items:
        lines.extend([
            "<details>",
            f"<summary>展开查看已全部通过的 {len(ok_items)} 份诊断表（0 ERROR / 0 WARN）</summary>",
            "",
        ])
        for item in ok_items:
            lines.append(f"- ✅ `{item['rel_path']}` — {item['label']}")
        lines.extend(["", "</details>"])
    elif not attn_items:
        lines.append("- （尚未生成前置诊断表）")

    # ------------------------------------------------------------------
    # Section 4: Next Steps
    # ------------------------------------------------------------------
    lines.extend([
        "",
        "---",
        "",
        "## 4. 下一步建议",
        "",
    ])
    for idx, tip in enumerate(_recommend_next_step(through, only_reg_prep, prep_items, project_dir), 1):
        lines.append(f"{idx}. {tip}")
    lines.append("")

    log_path.write_text("\n".join(lines), encoding="utf-8")
    return log_path


def save_last_run_audit(
    project_dir: Path,
    through: int,
    only_reg_prep: bool,
    total_steps: int,
    elapsed_s: float,
    notes: list[dict],
    failed_step: str | None = None,
    error_msg: str | None = None,
) -> Path:
    out_path = Path(project_dir) / "data" / "0_last_run_audit.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "through": int(through),
        "only_reg_prep": bool(only_reg_prep),
        "total_steps": int(total_steps),
        "elapsed_s": round(float(elapsed_s), 2),
        "status": "failed" if failed_step else "completed",
        "failed_step": failed_step or "",
        "error_msg": error_msg or "",
        "execution_log": EXECUTION_LOG_REL,
        "notes": list(notes or []),
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path


def load_last_run_audit(project_dir: Path) -> dict | None:
    path = Path(project_dir) / "data" / "0_last_run_audit.json"
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _build_high_level_done_line(through: int, only_reg_prep: bool, project_dir: Path) -> str:
    if only_reg_prep:
        return "Step 12 学生级回归特征编码、降维诊断与宽表导出"
    parts = []
    if through >= 1:
        parts.append("Step 1 拆洗/Recode")
    if through >= 2:
        parts.append("Step 2 名册识别合并")
    if through >= 3:
        parts.append("Step 3 本年统计")
    if through >= 4:
        parts.append("Step 4 历史对比")
    if through >= 7:
        parts.append("Step 5–7 排序/检验/Tableau")
    if through >= 8 and (Path(project_dir) / "output" / "9.0_report_draft.ipynb").is_file():
        parts.append("Step 8 图册/siggroup/报告初稿")
    return " → ".join(parts)


def print_post_run_summary(
    project_dir: Path,
    p,
    through: int,
    only_reg_prep: bool,
    total_steps: int,
    elapsed_s: float,
) -> None:
    """覆盖生成 `output/execution_log.md`，终端仅打印 6–9 行极简高览 + VS Code 预览提示。"""
    notes = list(getattr(p, "run_notes", []) or [])
    max_stage = 12 if only_reg_prep else through
    prep_items = scan_prep_diagnostics(project_dir, max_stage=max_stage)
    save_last_run_audit(project_dir, through, only_reg_prep, total_steps, elapsed_s, notes)
    write_execution_log(project_dir, through, only_reg_prep, total_steps, elapsed_s, notes, prep_items)

    attn = [x for x in prep_items if x["needs_attention"]]
    clean_n = len(prep_items) - len(attn)
    done_line = _build_high_level_done_line(through, only_reg_prep, project_dir)

    print(f"\n{'-' * 64}", flush=True)
    print(f"• 本次已完成：{done_line}", flush=True)
    print(f"• 执行日志：{EXECUTION_LOG_REL}（含全部动态识别、当前处理、不处理/处理后影响与方案）", flush=True)
    print("  ↳ 如何阅读：VS Code 打开后按 Cmd+Shift+V（Win: Ctrl+Shift+V）切换 Markdown 预览（支持折叠，勿直接看 raw）", flush=True)
    if attn:
        print(f"• 重点审阅（{len(attn)} 项，其余 {clean_n} 份 *_prep.xlsx 全部通过）：", flush=True)
        for idx, item in enumerate(attn[:4], 1):
            badges = []
            if item["n_err"]:
                badges.append(f"✗ {item['n_err']} ERROR")
            if item["n_warn"]:
                badges.append(f"⚠ {item['n_warn']} WARN")
            if item["unmapped_majors_n"]:
                badges.append(f"⚠ {item['unmapped_majors_n']} 未映射专业")
            if item["n_suggest"]:
                badges.append(f"💡 {item['n_suggest']} SUGGEST")
            print(f"    {idx}. [{', '.join(badges)}] {item['rel_path']}", flush=True)
        if len(attn) > 4:
            print(f"    ... 其余 {len(attn) - 4} 项详见 {EXECUTION_LOG_REL}", flush=True)
    else:
        print(f"• 诊断核查：全部 {len(prep_items)} 份 data/*_prep.xlsx 通过（0 ERROR / 0 WARN）。", flush=True)

    next_tips = _recommend_next_step(through, only_reg_prep, prep_items, project_dir)
    cmd_tip = next_tips[-1].replace("**", "").replace("`", "")
    print(f"• 下一步：先预览 {EXECUTION_LOG_REL}；确认后 -> {cmd_tip}", flush=True)
    print(f"{'-' * 64}", flush=True)


def print_failure_guidance(
    project_dir: Path,
    p,
    relative_step: str,
    exc: Exception,
    through: int,
    only_reg_prep: bool,
    completed_steps: int,
    elapsed_s: float,
) -> None:
    """中断时覆盖更新 `output/execution_log.md`，并在终端给出极简排错指向。"""
    notes = list(getattr(p, "run_notes", []) or [])
    prep_items = scan_prep_diagnostics(project_dir)
    save_last_run_audit(
        project_dir,
        through,
        only_reg_prep,
        completed_steps,
        elapsed_s,
        notes,
        failed_step=relative_step,
        error_msg=str(exc),
    )
    write_execution_log(
        project_dir,
        through,
        only_reg_prep,
        completed_steps,
        elapsed_s,
        notes,
        prep_items,
        failed_step=relative_step,
        error_msg=str(exc),
    )

    prep_names = STEP_TO_PREP_FILES.get(relative_step, ())
    all_preps = {item["filename"]: item for item in prep_items}
    matched_preps = [all_preps[nm] for nm in prep_names if nm in all_preps]

    print(f"\n[ERROR] 流水线在步骤 {relative_step} 中断。", flush=True)
    print(f"  ▶ 排错日志已写入：{EXECUTION_LOG_REL}（VS Code 按 Cmd+Shift+V 预览）", flush=True)
    if matched_preps:
        for item in matched_preps:
            print(f"  ▶ 请先打开诊断表：{item['rel_path']}（含 ERROR、suggestion 与不处理/处理后影响）", flush=True)
            if item["top_flag"]:
                print(f"    - 置顶问题：{item['top_flag']}", flush=True)
            print(f"    - 修改位置：{item['edit_where']}", flush=True)
    else:
        print(f"  ▶ 请预览 {EXECUTION_LOG_REL} 或运行 `survey status` 查看诊断汇总。", flush=True)
