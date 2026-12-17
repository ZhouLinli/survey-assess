"""运行执行日志（output/execution_log.md）生成器与前置诊断表（data/*_prep.xlsx）统一扫描器。

设计理念（终端精简 + 文档详尽）：
1. **每次 `survey run --through X` 结束或中断时**，自动生成/覆盖一份高可读性的 Markdown 执行日志：
   **`output/execution_log.md`**（带结构化分节、表格、要点清单与可复制代码片段），完整写清：
   - 本次运行做了什么（高览与关键产物）；
   - 每一项待审阅问题（`ERROR` / `WARN` / `未映射专业` / `SUGGEST`）的：
     ① **目前系统如何处理**（Current Handling）；
     ② **如果不处理会怎样**（Impact If Left As-Is）；
     ③ **去哪里审阅**（Where to Review，精确到 Excel 文件与页签）；
     ④ **推荐解决方案与修改位置**（Recommended Solution & Where to Edit）；
     ⑤ **解决后的影响**（Impact Once Resolved）；
   - 本次全部动态/自动识别决策明细表（若自动识别有误，去哪个文件改哪个变量）；
   - 全部 `data/*_prep.xlsx` 核查总表与建议下一步命令。
2. **终端（Bash）只打印精简高览**：
   - 一句话总结本次做了什么 + 核心自动识别概况；
   - 明确指向 `output/execution_log.md`；
   - 仅列出最重要的 Top 审阅项（每项 1 行）与建议下一步。
3. **`survey status`** 同步读取 `data/0_last_run_audit.json` 与磁盘上全部 `data/*_prep.xlsx`，
   精简展示最新运行日志路径、已完成阶段、Top 待核查项与下一步指引。
"""
from datetime import datetime
import json
from pathlib import Path
import pandas as pd

EXECUTION_LOG_REL = "output/execution_log.md"

# 全部内置前置诊断表注册表（按流水线阶段顺序）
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

# 针对每类诊断标志的“当前处理 / 不处理后果 / 审阅位置 / 解决方案 / 解决后影响”决策知识库
ISSUE_PLAYBOOK = {
    "WARN: UNMAPPED_MAJORS": {
        "title": "名册中存在未映射至学院（School）的专业",
        "current_handling": (
            "流水线已成功运行；这些未映射专业的学生在 `demo_school` 列中被记为**缺失值（NA）**。"
            "他们仍完整计入 `Overall`、`Year` 以及 `Class Level` / `Residency` 等其他分组，但**不会被计入 `School / College` 亚组的分母与显著性检验**。"
        ),
        "if_ignored": (
            "`School / College` 维度的有效样本量偏小，学院占比可能偏向已被字典覆盖的学院；"
            "若某学院因漏映射导致人数跌破 `MASK_N`（默认 5），该学院会被隐私掩码隐藏。"
        ),
        "where_to_review": "`data/2.1_1_0pop_prep.xlsx` → **`[Unmapped_Majors]`** 页签（已按学生人数降序排列，前两列即 `curriculum` 与自动猜测的 `guessed_school`）。",
        "solution": (
            "1. 打开 `[Unmapped_Majors]` 核对或微调 `guessed_school`；\n"
            "2. 复制前两列粘贴到仓库 **`local_overrides/major_to_school.xlsx`**（两列 `curriculum`, `school`，gitignored、本机全部项目永久生效）"
            "或包内置 **`helperfunction/0.setup/major_to_school.csv`**；\n"
            "3. 重跑 `survey run --through 3`（或 `--through 8`）直到覆盖率达 100%。"
        ),
        "if_solved": (
            "所有学生将归入准确学院，`School / College` 覆盖率提升至 100%、亚组统计检验功效更稳健，且后续所有问卷项目会自动复用该对照表。"
        ),
    },
    "ERROR: DUPLICATE_POP_COLUMN": {
        "title": "名册存在重名列（导致分组/映射中断）",
        "current_handling": "流水线已在 Step 2.1 安全中止并保留诊断表，防止产生二维重名列污染后续分组。",
        "if_ignored": "无法继续执行 Step 2 及后续步骤。",
        "where_to_review": "`data/2.1_1_0pop_prep.xlsx` → **`[Pop_Diagnostics]`** 与 **`[Column_Auto_Detect]`** 置顶 `ERROR` 行。",
        "solution": (
            "1. 确认哪几列在改名后同为同一列名；\n"
            "2. 若原始名册本身含重复表头请先删去或改名多余列；若是 `POP_RENAME` 冲突，打开 **`src/0.setup/0_2population.py`** 仅保留 1 列映射到该标准名后重跑。"
        ),
        "if_solved": "名册列名唯一无冲突，Step 2.1 自动完成专业映射与人口合并。",
    },
    "WARN: LEADING_ZERO_MISMATCH": {
        "title": "问卷与名册纯数字 ppid 前导零位数不一致",
        "current_handling": (
            "系统已做左连接保留全部答卷，但前导零位数不同的行（如 `'1042'` vs `'001042'`）**未能匹配**，其全部 `demo_*` 人口字段被置为缺失（NA）。"
        ),
        "if_ignored": "大量受访者在所有人口分组对比中被丢弃，导致分组有效样本量 N 偏低且可能引入无回答偏差。",
        "where_to_review": "`data/2.1_2_0merge_gp_prep.xlsx` → `key_format_normalization` 与 `survey_roster_match_rate` 行。",
        "solution": (
            "1. 核对哪一侧导出文件被 Excel 吞掉了前导零；\n"
            "2. 将两侧主键统一补齐相同位数（以文本格式导出或补零），保存回 `data/` 后重跑 `survey run --through 3`。"
        ),
        "if_solved": "名册匹配率显著跃升（通常接近 100%），各人口分组样本完整且检验更准确。",
    },
    "WARN: LOW_MATCH_RATE": {
        "title": "问卷与名册主键匹配率低于 70%",
        "current_handling": "系统已保留全部问卷答卷（左连接），未匹配行的 `demo_*` 人口字段全部记为缺失（NA），不参与对应人口分组计算。",
        "if_ignored": "人口分组分析仅代表已匹配子集，分母大幅缩水且结果可能存在严重覆盖偏差。",
        "where_to_review": "`data/2.1_2_0merge_gp_prep.xlsx` → `survey_roster_match_rate` 行（含未匹配主键样例）。",
        "solution": (
            "1. 对照未匹配样例检查 `src/0.setup/0_2population.py` 的 `SURVEY_KEY`、`POP_KEY`、`EMAIL_KEY` 是否正确；\n"
            "2. 确认放入 `data/` 的名册是否为本期目标人群的完整名册，修正后重跑 `survey run --through 3`。"
        ),
        "if_solved": "匹配率恢复至合理水平，分组统计与显著性检验更具代表性。",
    },
    "WARN: PARTIAL_UNMATCHED": {
        "title": "存在少量答卷未匹配到名册",
        "current_handling": "左连接已保留全部答卷；未匹配行正常计入 `Overall` 与 `Year`，但在名册派生的 `demo_*` 分组中记为缺失（不计入该分组分母）。",
        "if_ignored": "若未匹配者属合理情况（如测试答卷、已退学/非本学期注册学生），无需处理，直接维持现状即可。",
        "where_to_review": "`data/2.1_2_0merge_gp_prep.xlsx` → `survey_roster_match_rate` 行查看未匹配条数与样例。",
        "solution": "核对未匹配样例：如属合理校外/测试记录可忽略；如属主键格式或名册漏人，补全名册后重跑。",
        "if_solved": "确认未匹配原因透明可解释，或补回遗漏学生的背景分组信息。",
    },
    "WARN: EMAIL_KEY_ON_NON_EMAIL": {
        "title": "按 ppid/ID 合并时误开了 EMAIL_KEY = True",
        "current_handling": "当前合并虽未出错，但仍对主键执行了 `@` 截断检查。",
        "if_ignored": "一般不影响不含 `@` 的纯 ID，但配置语义容易误导后续维护者。",
        "where_to_review": "`data/2.1_2_0merge_gp_prep.xlsx` → `email_key_sanity` 行。",
        "solution": "在 **`src/0.setup/0_2population.py`** 将 `EMAIL_KEY = False`。",
        "if_solved": "配置清晰规范，`survey check` 与诊断表全绿。",
    },
    "SUGGEST: GROUP_COLUMN": {
        "title": "问卷内发现可作交叉分组的背景/切面题",
        "current_handling": (
            "当前这些列**仅作为普通问卷题**输出总体占比，**尚未**生成 `demo_*` 分组对比与 `output/siggroup/` 显著差异图。"
        ),
        "if_ignored": "不会报错；只是分析中不包含按该维度（如 First-Gen、Course Modality）切分的群体差异对比。",
        "where_to_review": "`data/2.3_0crosstab_gp_prep.xlsx`（列出所有候选列、亚组人数分布及是否已被名册覆盖）。",
        "solution": (
            "打开 **`src/0.setup/0_2population.py`**：\n"
            "- 将想对比的列名填入 `GROUP_COLUMNS = [...]`（或直接设 `GROUP_COLUMNS = \"auto\"` 自动启用高置信问卷人口题）；\n"
            "- 若只想把该题当分组维度、不想在主报告里再单独当一道题出图，同时把列名加入 `SKIP_QUESTIONS = [...]`。"
        ),
        "if_solved": "Step 3–8 自动产出该维度的交叉百分比、统计/实际显著性检验及 `output/siggroup/<group>/` 对比图。",
    },
    "ERROR: PARTIAL_BINARY_RECODE": {
        "title": "存在半残二元重编码（同题混杂二元标签与漏网原始选项）",
        "current_handling": "流水线已继续运行，但该题同时存在已折叠标签（如 `Yes`/`No`）与未折叠原文（如 `Mediocre`），且 Step 3.5 只过滤了 `No`，会导致比例口径混乱。",
        "if_ignored": "该题图表与 Tableau 百分比口径不一致，管理层极易误读。",
        "where_to_review": "`data/1.3_0recode_prep.xlsx` → `[Column_Recode_Audit]` 置顶 `ERROR` 行（并已生成 `data/1.3_0ai_recode_prompt.txt`）。",
        "solution": (
            "1. 把 `data/1.3_0ai_recode_prompt.txt` 传给 AI 下载 `recode_patch.xlsx`，放入 `data/` 并设 `RECODE_MAP_FILE = 'recode_patch.xlsx'`"
            "（或把通用规则写入 `local_overrides/recode_map.xlsx` 永久生效）；\n"
            "2. 若刻意保留该题原始多级分布，将其加入 `src/0.setup/0_1.3recode_options.py` 的 `RECODE_EXCLUDE` 后重跑。"
        ),
        "if_solved": "该题所有选项口径统一，二元正向占比或完整量表分布均准确无歧义。",
    },
    "WARN: UNCOLLAPSED_SCALE": {
        "title": "检测到尚未折叠的序数/态度量表",
        "current_handling": "当前保留该题的完整多级选项（未折叠为二元标签），Step 3–8 会按多级堆叠/并列分布展示。",
        "if_ignored": "若本来就想展示完整多级量表分布则完全没问题；若往年该题按二元口径发布，则会与历史趋势口径不对齐。",
        "where_to_review": "`data/1.3_0recode_prep.xlsx` → `[Column_Recode_Audit]` 的 `WARN: UNCOLLAPSED_SCALE` 行。",
        "solution": (
            "- 如需折叠为二元指标：通过 `data/1.3_0ai_recode_prompt.txt` 生成 `recode_patch.xlsx` 或更新 `local_overrides/recode_map.xlsx`；\n"
            "- 如刻意保留多级：加入 `src/0.setup/0_1.3recode_options.py` 的 `RECODE_EXCLUDE` 消除告警。"
        ),
        "if_solved": "明确锁定该题为二元口径或原始多级口径，避免与历史口径冲突。",
    },
    "WARN: CANDIDATE_DROP_META": {
        "title": "检测到疑似平台元数据/辅助列尚未剔除",
        "current_handling": "当前该列被保留并流入后续定量分析，可能会被当作一道普通问卷题统计和出图。",
        "if_ignored": "若确属系统时间/链接/设备等无分析价值字段，报告与图册里会多出无意义图表。",
        "where_to_review": "`data/1.1_0select_col_prep.xlsx` → `WARN: CANDIDATE_DROP_META` 行。",
        "solution": "确认无分析价值后，将该列名加入 **`src/0.setup/0_1.1kept_col.py`** 的 `EXCLUDE = [...]` 并重跑。",
        "if_solved": "输出表与图册更干净，只保留真正的调研问题。",
    },
    "WARN: HIGH_CARDINALITY_QUAN": {
        "title": "定量表中存在高基数文本列（疑似开放题）",
        "current_handling": "当前该列暂留在定量表 `1.2quan.csv`，会被当作多分类单选题展开成数十条选项行。",
        "if_ignored": "若实际为开放题，图表会被大量零散文本撑爆；若实际为固定下拉列表（如专业/院系）则可保留。",
        "where_to_review": "`data/1.2_0qualquan_prep.xlsx` → 置顶 `WARN: HIGH_CARDINALITY_QUAN` 行查看 `sample_values`。",
        "solution": "若为开放题，将其加入 **`src/0.setup/0_1.2name_qual.py`** 的 `QUAL_COLUMNS = [...]` 后重跑。",
        "if_solved": "自由文本安全归入 `data/1.2qual.csv` 供质性分析，定量图表保持简洁。",
    },
    "WARN: DUPLICATE_ID_ROWS": {
        "title": "问卷中存在同一受访者重复提交",
        "current_handling": "Step 3.0_3 已按 `DEDUP_KEEP`（默认 `'last'`，保留最后一次提交）自动去重，确保每人仅计入一次分母。",
        "if_ignored": "默认保留最新一次提交已是行业常规，通常无需干预。",
        "where_to_review": "`data/3.0_0setup_prep.xlsx` → `config:ID` 行查看去重条数。",
        "solution": "若希望保留首次提交而非最后一次，在 **`src/0.setup/0_3.0setup_questions.py`** 覆写 `DEDUP_KEEP = 'first'`。",
        "if_solved": "去重策略与项目研究方案完全一致。",
    },
    "WARN: CURRENT_YEAR_IN_HISTORY": {
        "title": "历史源表中包含与本年 YEAR 相同的年份",
        "current_handling": "Step 4.1 仅作预警；到 Step 4.3 合并本年与历史时会因同年份重号报错中断。",
        "if_ignored": "运行到 Step 4.3 将失败。",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx` → `history_year_overlap` 行。",
        "solution": "核对 **`src/0.setup/0_0filepath.py`** 的 `YEAR` 是否为今年；或把该年份加入 **`src/0.setup/0_4history.py`** 的 `HISTORY_EXCLUDE_YEARS`。",
        "if_solved": "历史与本年年份边界清晰，Step 4.3 顺利纵向拼接。",
    },
    "WARN: UNMATCHED_": {
        "title": "Step 7 分组检验配置存在未命中的分组名",
        "current_handling": "未命中的拼写被静默忽略，仅对已命中的分组执行统计/实际差异检验。",
        "if_ignored": "你原本想检验的某个分组在 `7.1tableau.xlsx` 中会显示 `Not tested` / `Not compared`，且不会进入 `output/siggroup/`。",
        "where_to_review": "`data/7.1_0group_compare_prep.xlsx` → 置顶 `WARN: UNMATCHED_*` 行与下方可用 `group_sec` 清单。",
        "solution": "打开 **`src/0.setup/0_7tableau.py`** 按模糊推荐更正拼写（或直接设 `TEST_GROUPS = 'auto'` / `PRACTICAL_GROUPS = 'auto'`）后重跑 `--through 7`。",
        "if_solved": "目标分组全部命中检验，显著差异自动汇入 `output/siggroup/report_for_siggroup.docx`。",
    },
}


def _match_playbook(flag: str, filename: str) -> dict:
    """按 flag 精确或前缀匹配决策知识库，未命中时返回通用结构化说明。"""
    f = str(flag or "").strip()
    if f in ISSUE_PLAYBOOK:
        return ISSUE_PLAYBOOK[f]
    for prefix, entry in ISSUE_PLAYBOOK.items():
        if f.startswith(prefix):
            return entry
    is_err = f.startswith("ERROR:")
    return {
        "title": f or f"{filename} 需核查项",
        "current_handling": (
            "流水线在此步骤安全中止（或已标红告警），并已将完整排查信息写入对应诊断表。"
            if is_err
            else "流水线已按默认安全策略继续执行，并将异常/提醒详情记录在诊断表中。"
        ),
        "if_ignored": (
            "不修复该 ERROR 将无法继续完成后续分析阶段。"
            if is_err
            else "流水线虽可继续跑通，但相关题目或分组的口径/覆盖率可能与预期存在偏差。"
        ),
        "where_to_review": f"`data/{filename}` 置顶 `{f}` 行。",
        "solution": "打开对应诊断表，直接按 `suggestion` 列给出的 Step 1 / Step 2 指引修改配置并重跑。",
        "if_solved": "消除该异常/预警，确保统计分母、分组口径与图表输出准确无误。",
    }


def add_run_note(p, stage: str, title: str, detail: str, review_file: str | None = None, edit_where: str | None = None, severity: str = "info") -> None:
    """向 Project 实例追加一条结构化动态识别/审阅记录（兼容无 run_notes 属性的简易测试对象）。"""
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
    """扫描项目 data/ 目录下全部已生成的 *_prep.xlsx 诊断表，统计 ERROR / WARN / SUGGEST 与明细。"""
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
                    unmapped_majors_preview.append(f"`{curr_v}` → 猜测 `{guess_v}`" + (f" ({cnt_v})" if cnt_v else ""))

        # 收集所有非 OK 重点条目（按 ERROR > WARN > SUGGEST 顺序）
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

        # 提取 2.3 候选列名以便在 execution_log.md 中生成一键复制代码块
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
    tips: list[str] = []

    if has_err:
        err_files = ", ".join(item["rel_path"] for item in prep_items if item["n_err"] > 0)
        tips.append(f"打开 `{EXECUTION_LOG_REL}` 与 `{err_files}` 按置顶 `ERROR` 指引修复配置，然后重跑 `survey run --through {through}`。")
        return tips

    tips.append(f"打开 **`{EXECUTION_LOG_REL}`** 查看完整动态识别明细、当前处理方式、不处理 vs. 处理后的影响及可复制配置建议。")

    if only_reg_prep or through >= 12:
        tips.append("核对 `output/12_student_regression_ready.xlsx` 与 `output/12_reg_prep_guide.txt` 后进入下游留存/预测建模。")
    elif through == 1:
        tips.append("核对无误后运行：`survey run --through 3`（名册合并、专业→学院映射与本年百分比统计）。")
    elif through in (2, 3):
        tips.append("核对无误后，有历史数据运行 `survey run --through 4`；无历史数据直接运行 `survey run --through 7`（或 `--through 8` 一步出图）。")
    elif through == 4:
        tips.append("历史题干对齐完成后，运行 `survey run --through 7`（Tableau 宽表）或 `survey run --through 8`（含 `output/siggroup/` 显著差异总图册）。")
    elif through in (5, 6, 7):
        tips.append("抽检 `output/7.1tableau.xlsx` 后运行：`survey run --through 8`（生成 `output/siggroup/report_for_siggroup.docx` 与报告初稿）或 `survey reg-prep`。")
    elif through == 8:
        tips.append("审阅 `output/siggroup/report_for_siggroup.docx` 与 `output/9.0_report_draft.ipynb`；需要正式报告/PPT 进入 Step 9–10，或运行 `survey reg-prep`。")
    else:
        tips.append("随时运行 `survey status` 查看项目产出进度与重点核查项。")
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
    """生成高可读性的 Markdown 执行日志 `output/execution_log.md`（每次运行自动覆盖）。"""
    log_path = Path(project_dir) / EXECUTION_LOG_REL
    log_path.parent.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    scope_label = "Step 12 (`--only-reg-prep`)" if only_reg_prep else f"Step 1–{through} (`--through {through}`)"
    status_badge = f"❌ 中断于 `{failed_step}`" if failed_step else "✅ 执行完成"

    total_err = sum(x["n_err"] for x in prep_items)
    total_warn = sum(x["n_warn"] for x in prep_items)
    total_unmapped = sum(x["unmapped_majors_n"] for x in prep_items)
    total_sugg = sum(x["n_suggest"] for x in prep_items)
    attn_summary = (
        f"**{total_err} ERROR** · **{total_warn} WARN** · **{total_unmapped} 未映射专业** · **{total_sugg} SUGGEST**"
        if (total_err or total_warn or total_unmapped or total_sugg)
        else "✅ 全部通过（0 ERROR / 0 WARN / 0 SUGGEST）"
    )

    outputs = _collect_key_outputs(project_dir)
    out_str = ", ".join(f"`{o}`" for o in outputs) if outputs else "（本次尚未生成 `output/` 正式成果，中间表位于 `data/`）"

    lines: list[str] = [
        f"# Execution Log & Review Guide — `{Path(project_dir).name}`",
        "",
        "> 本文件由 `survey-assess` 在每次运行后**自动覆盖更新**，集中记录本次执行的动态/自动识别详情、待审阅项目的**当前处理方式 / 不处理后果 / 推荐方案 / 解决后影响**，以及全部 `data/*_prep.xlsx` 核查索引。",
        "",
        "| 项目信息 | 本次运行值 |",
        "|---|---|",
        f"| **运行时间** | `{ts}` |",
        f"| **执行范围** | {scope_label}（共 `{total_steps}` 步，耗时 `{elapsed_s:.2f}s`） |",
        f"| **执行状态** | {status_badge} |",
        f"| **审阅汇总** | {attn_summary} |",
        f"| **已就绪核心产出** | {out_str} |",
        "",
        "---",
        "",
        "## 1. 本次运行高览（What Was Done）",
        "",
    ]

    if failed_step:
        lines.extend([
            f"> **❌ 运行中断**：流水线在 **`{failed_step}`** 停止，报错信息如下：",
            "> ```text",
            f"> {error_msg or '(see terminal traceback)'}",
            "> ```",
            "> 请优先查看下方 **第 2 节** 与对应的 `data/*_prep.xlsx` 置顶 `ERROR` 行，按步骤修复后重跑。",
            "",
        ])

    if notes:
        for n in notes:
            icon = "⚠️" if n.get("severity") == "warn" else ("💡" if n.get("severity") == "suggest" else "✅")
            lines.append(f"- {icon} **Step {n.get('stage', '')} · {n.get('title', '')}**：{n.get('detail', '')}")
    else:
        lines.append(f"- 已完成 {scope_label} 全部预定步骤。")

    # Section 2: Priority Review Items with Current Handling / If Ignored / Where to Review / Solution / If Solved
    attn_items = [x for x in prep_items if x["needs_attention"]]
    lines.extend([
        "",
        "---",
        "",
        "## 2. 重点审阅与影响评估（Priority Review & Impact Analysis）",
        "",
    ])

    if not attn_items:
        lines.append("✅ 本次涉及的所有前置诊断表均为 **0 ERROR / 0 WARN / 0 SUGGEST**，无需额外干预。")
    else:
        lines.append(
            "下表针对每一项需要关注的诊断结果，清晰说明：**目前系统是如何处理的**、**不处理会怎样**、**去哪里审阅**、**如何解决**以及**解决后的效果**："
        )
        lines.append("")
        card_idx = 0
        for item in attn_items:
            # 按唯一 flag 类型归并卡片，避免同表重复 20 条同类型行刷屏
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
                count_badge = f"（共 {len(entries)} 项）" if len(entries) > 1 else ""
                lines.append(f"### 2.{card_idx} {icon} {pb['title']} {count_badge}")
                lines.append("")
                sample_details = [e["detail"] for e in entries[:5] if e.get("detail")]
                detail_str = "；".join(f"`{d}`" for d in sample_details) if sample_details else f"`{flag_key}`"
                if flag_key == "WARN: UNMAPPED_MAJORS" and item.get("unmapped_majors_preview"):
                    detail_str = f"共 **{item['unmapped_majors_n']}** 个未映射专业（前几项：" + "；".join(item["unmapped_majors_preview"]) + "）"

                lines.extend([
                    "| 维度 | 详细说明 |",
                    "|---|---|",
                    f"| **诊断标志 & 检出项** | `{_md_escape(flag_key)}` — {_md_escape(detail_str)} |",
                    f"| **目前系统如何处理** | {_md_escape(pb['current_handling'])} |",
                    f"| **如果不处理会怎样** | {_md_escape(pb['if_ignored'])} |",
                    f"| **在哪里审阅** | {_md_escape(pb['where_to_review'])} |",
                    f"| **推荐解决方案 & 修改位置** | {_md_escape(pb['solution'])}（配置文件：`{_md_escape(item['edit_where'])}`） |",
                    f"| **解决后的影响** | {_md_escape(pb['if_solved'])} |",
                    "",
                ])
                # 附带具体诊断表给出的原始首条精准 suggestion（含模糊匹配列名等动态上下文）
                raw_sugg = entries[0].get("suggestion", "")
                if raw_sugg:
                    lines.append(f"> **来自 `{item['rel_path']}` 的具体建议**：{raw_sugg}")
                    lines.append("")
                # 若是 2.3 问卷内分组建议，直接给出可复制代码片段
                if item["filename"] == "2.3_0crosstab_gp_prep.xlsx" and item.get("suggested_group_cols"):
                    s_cols = item["suggested_group_cols"]
                    lines.extend([
                        "```python",
                        "# 复制到 src/0.setup/0_2population.py 即可启用问卷内交叉分组对比：",
                        f"GROUP_COLUMNS = {s_cols!r}",
                        f"# 若上述题只想作分组维度、不想在主报告里再单独出单题图，同时加入：",
                        f"# SKIP_QUESTIONS = {s_cols!r}",
                        '# （或直接设 GROUP_COLUMNS = "auto" 自动启用全部未与名册重复的高置信问卷人口题）',
                        "```",
                        "",
                    ])

    # Section 3: Complete Dynamic / Auto-Detection Audit Table
    lines.extend([
        "---",
        "",
        "## 3. 本次全部动态 / 自动识别明细（Dynamic & Auto-Detection Audit）",
        "",
    ])
    if notes:
        lines.extend([
            "如发现以下任意一项自动识别不符合预期，直接按最后一列定位到对应配置文件与变量覆盖即可：",
            "",
            "| 阶段 | 自动识别项 | 当前识别与生效结果 | 核查文件 | 如需修改（文件与变量） |",
            "|---|---|---|---|---|",
        ])
        for n in notes:
            rev = f"`{n['review_file']}`" if n.get("review_file") else "—"
            ed = f"`{n['edit_where']}`" if n.get("edit_where") else "—"
            lines.append(
                f"| Step {n.get('stage', '')} | **{_md_escape(n.get('title', ''))}** | {_md_escape(n.get('detail', ''))} | {_md_escape(rev)} | {_md_escape(ed)} |"
            )
    else:
        lines.append("本次运行未触发额外的动态自动识别项。")

    # Section 4: Diagnostic Workbooks Index
    lines.extend([
        "",
        "---",
        "",
        "## 4. 前置诊断核查表全量索引（`data/*_prep.xlsx`）",
        "",
    ])
    if prep_items:
        lines.extend([
            "| 核查文件 | 阶段 | 状态 | 检查内容 | 修改位置 |",
            "|---|---|---|---|---|",
        ])
        for item in prep_items:
            if item["n_err"]:
                st = f"❌ {item['n_err']} ERROR"
            elif item["n_warn"] or item["unmapped_majors_n"]:
                parts = []
                if item["n_warn"]:
                    parts.append(f"{item['n_warn']} WARN")
                if item["unmapped_majors_n"]:
                    parts.append(f"{item['unmapped_majors_n']} 未映射专业")
                st = "⚠️ " + " / ".join(parts)
            elif item["n_suggest"]:
                st = f"💡 {item['n_suggest']} SUGGEST"
            else:
                st = "✅ OK"
            lines.append(
                f"| `{item['rel_path']}` | Step {item['stage']} | {st} | {_md_escape(item['label'])} | `{_md_escape(item['edit_where'])}` |"
            )
    else:
        lines.append("（尚未生成前置诊断表）")

    # Section 5: Recommended Next Steps
    lines.extend([
        "",
        "---",
        "",
        "## 5. 建议下一步（Recommended Next Steps）",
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
    """将本次运行的动态识别记录持久化到 data/0_last_run_audit.json，供 survey status 随时查阅。"""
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


def _build_high_level_done_line(through: int, only_reg_prep: bool, notes: list[dict], project_dir: Path) -> str:
    if only_reg_prep:
        return "已完成 Step 12 学生级回归特征编码、降维诊断与宽表导出"
    stage_summaries = []
    if through >= 1:
        stage_summaries.append("Step 1 拆洗/分流/Recode")
    if through >= 2:
        stage_summaries.append("Step 2 名册识别合并与分组发现")
    if through >= 3:
        stage_summaries.append("Step 3 本年百分比统计")
    if through >= 4:
        stage_summaries.append("Step 4 历史对比")
    if through >= 7:
        stage_summaries.append("Step 5–7 排序/掩码/检验与 Tableau 宽表")
    if through >= 8 and (Path(project_dir) / "output" / "9.0_report_draft.ipynb").is_file():
        stage_summaries.append("Step 8 图表/siggroup 总图册与报告初稿")
    return " → ".join(stage_summaries)


def print_post_run_summary(
    project_dir: Path,
    p,
    through: int,
    only_reg_prep: bool,
    total_steps: int,
    elapsed_s: float,
) -> None:
    """生成详尽的 `output/execution_log.md`，并在终端仅打印精简高览、重点审阅项与下一步指引。"""
    notes = list(getattr(p, "run_notes", []) or [])
    max_stage = 12 if only_reg_prep else through
    prep_items = scan_prep_diagnostics(project_dir, max_stage=max_stage)
    save_last_run_audit(project_dir, through, only_reg_prep, total_steps, elapsed_s, notes)
    write_execution_log(project_dir, through, only_reg_prep, total_steps, elapsed_s, notes, prep_items)

    attn = [x for x in prep_items if x["needs_attention"]]
    clean_n = len(prep_items) - len(attn)
    done_line = _build_high_level_done_line(through, only_reg_prep, notes, project_dir)

    print(f"\n{'-' * 64}", flush=True)
    print(f"• 本次已完成：{done_line}", flush=True)
    print(
        f"• 完整执行日志：{EXECUTION_LOG_REL}（每次运行自动覆盖；含全部动态识别明细、当前处理方式、不处理/处理后的影响与修改方案）",
        flush=True,
    )
    if attn:
        print(f"• 重点建议审阅（共 {len(attn)} 项，其余 {clean_n} 份 *_prep.xlsx 全部通过）：", flush=True)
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
            top_lbl = f" ({item['top_flag']})" if item["top_flag"] else ""
            print(f"    {idx}. [{', '.join(badges)}] {item['rel_path']}{top_lbl}", flush=True)
        if len(attn) > 4:
            print(f"    ... 其余 {len(attn) - 4} 项详见 {EXECUTION_LOG_REL}", flush=True)
    else:
        print(f"• 诊断核查：全部 {len(prep_items)} 份 data/*_prep.xlsx 均通过（0 ERROR / 0 WARN），无异常项。", flush=True)

    next_tips = _recommend_next_step(through, only_reg_prep, prep_items, project_dir)
    print("• 建议下一步：", flush=True)
    for tip in next_tips[:2]:
        clean_tip = tip.replace("**", "").replace("`", "")
        print(f"    ▶ {clean_tip}", flush=True)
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
    """流水线中断时同步覆盖更新 `output/execution_log.md`，并在终端给出极简排错指向。"""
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
    print(f"  ▶ 完整排错日志与影响说明已写入：{EXECUTION_LOG_REL}", flush=True)
    if matched_preps:
        for item in matched_preps:
            print(f"  ▶ 请先打开诊断表：{item['rel_path']}（ERROR 已置顶并附 step-by-step suggestion）", flush=True)
            if item["top_flag"]:
                print(f"    - 置顶问题：{item['top_flag']}", flush=True)
            print(f"    - 修改位置：{item['edit_where']}", flush=True)
    else:
        print(f"  ▶ 请打开 {EXECUTION_LOG_REL} 或运行 `survey status` 查看已有 *_prep.xlsx 诊断汇总。", flush=True)
