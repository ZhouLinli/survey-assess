import html
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import pandas as pd
from helperfunction import (
    DEFAULT_NA_PATTERNS,
    USE_AUTO_NA,
    USE_DEFAULT_RECODE,
    load_local_recode_map,
    load_local_recode_overrides,
    rename_values,
)

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_COMPILED_NA_PATTERNS = tuple(re.compile(p, re.I) for p in DEFAULT_NA_PATTERNS)

_BINARY_TARGETS = {
    "yes",
    "no",
    "agree",
    "disagree",
    "satisfied",
    "dissatisfied",
    "concerned",
    "not concerned",
    "interested",
    "not interested",
    "comfortable",
    "not comfortable",
    "above expectations",
    "below expectations",
    "important",
    "not important",
    "likely",
    "not likely",
    "confident",
    "not confident",
    "certain",
    "not certain",
    "more appealing",
    "not more appealing",
    "more likely",
    "not more likely",
}

_SCALE_CUE_RE = re.compile(
    r"(?i)^(?:"
    r"(?:strongly|somewhat|moderately|slightly|very|extremely|completely|totally|mostly|fairly|not\s+at\s+all|not\s+very)\s+"
    r"(?:agree|disagree|satisfied|dissatisfied|likely|unlikely|important|unimportant|confident|certain|concerned|comfortable|uncomfortable|interested|helpful|effective|prepared|clear|valuable|engaging|familiar|positive|negative|welcoming|supportive|accessible|easy|difficult|useful|accurate|fair|true)"
    r"|(?:definitely|probably)(?:\s+not)?"
    r"|(?:always|almost\s+always|often|very\s+often|frequently|sometimes|occasionally|seldom|rarely|almost\s+never|never)"
    r"|(?:excellent|very\s+good|good|acceptable|average|fair|poor|very\s+poor)"
    r"|(?:neither\s+agree\s+nor\s+disagree|neither\s+satisfied\s+nor\s+dissatisfied|neutral|unsure|not\s+sure|undecided)"
    r"|(?:to\s+a\s+(?:great|large|moderate|small|limited)\s+extent|not\s+at\s+all)"
    r"|(?:much\s+better|better|about\s+the\s+same|worse|much\s+worse)(?:\s+than\s+(?:i\s+)?expected)?"
    r")$"
)

_NON_SCALE_STEM_RE = re.compile(
    r"(?i)^\s*(?:how\s+many|what\s+(?:is\s+your\s+)?(?:major|gender|race|ethnicity|class|year|age|zip|income|gpa|housing|residency)|which\s+(?:school|college|major|semester|term|year))"
)

_NUMERIC_RANGE_VAL_RE = re.compile(
    r"(?i)^(?:\$?\d[\d,]*(?:\.\d+)?(?:\s*[-–—to]+\s*\$?\d[\d,]*(?:\.\d+)?)?\+?|\d+\s*(?:or\s+more|or\s+fewer|courses?|hours?|days?|weeks?|months?|years?|times?|credits?|faculty|staff|people|students?)|more\s+than\s+\d+|less\s+than\s+\d+|fewer\s+than\s+\d+|none|zero)$"
)

_DROP_TOKENS = {"<drop>", "<na>", "drop", "exclude"}


def clean_cell_html(val) -> str | None:
    """剥离问卷单元格中的 HTML 标签（如 <strong>Not Applicable</strong>）并还原 HTML 实体与空白。"""
    if pd.isna(val):
        return None
    s = html.unescape(str(val)).replace("\xa0", " ")
    if "<" in s and ">" in s:
        s = _HTML_TAG_RE.sub(" ", s)
    s = re.sub(r"\s+", " ", s).strip()
    if not s or s.lower() == "nan":
        return None
    return s


def is_auto_na_value(val, keep_values=()) -> bool:
    """判断单个取值是否为应移出分母的非实质选项（Not Applicable / N/A / Prefer not to say / Don't know 等）。
    自动剥离 HTML 标签；保留实质性回答（None / No / Never / 0 / 5 点量表 Neutral）与 keep_values 豁免项。
    """
    cleaned = clean_cell_html(val)
    if cleaned is None:
        return False
    if len(cleaned) > 200:
        return False
    keep_norm = {
        clean_cell_html(k).casefold()
        for k in (keep_values or ())
        if clean_cell_html(k) is not None
    }
    if cleaned.casefold() in keep_norm:
        return False
    # 明确保护实质性零/否定/中间选项
    if cleaned.casefold() in {"none", "no", "never", "0", "neutral", "neither agree nor disagree", "neither satisfied nor dissatisfied"}:
        return False
    return any(pat.match(cleaned) for pat in _COMPILED_NA_PATTERNS)


def _norm_key(text: str) -> str:
    s = str(text).replace("\xa0", " ").strip().lower()
    s = re.sub(r"[^\w\u4e00-\u9fff]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _column_stem_candidates(col: str) -> set[str]:
    """生成列名的归一化候选键（兼容原始列名、Alchemer `选项:题干` 与第 1.5 步清理后题干）。"""
    c = str(col).strip()
    cands = {_norm_key(c)}
    if ":" in c:
        left, right = c.split(":", 1)
        if left.strip():
            cands.add(_norm_key(left))
        if right.strip():
            cands.add(_norm_key(right))
        try:
            from helperfunction import split_option_question
            res = split_option_question(c)
            if res and res[1]:
                cands.add(_norm_key(res[1]))
        except Exception:
            pass
    return {x for x in cands if x}


def _is_non_likert_numeric(values: pd.Series, max_unique: int = 10, max_scale_val: float = 10.0) -> bool:
    """判断一列是否为非李克特量表的连续数值或数字型 ID（如 Response ID 1–200、邮编、年份、工时等）。"""
    non_null = values.dropna()
    if non_null.empty:
        return False
    nums = pd.to_numeric(non_null, errors="coerce")
    if nums.notna().mean() < 0.80:
        return False
    valid_nums = nums.dropna()
    if valid_nums.empty:
        return False
    if int(valid_nums.nunique()) > int(max_unique):
        return True
    if float(valid_nums.max()) > float(max_scale_val) or float(valid_nums.min()) < 0.0:
        return True
    return False


_COUNT_STEM_RE = re.compile(
    r"(?i)(?:\bhow\s+many\b|\bnumber\s+of\b|\bcount\s+of\b|\bhow\s+much\b|\bhow\s+long\b|\bcredits?\b|\bhours?\s+per\b)"
)
_BARE_INT_RE = re.compile(r"^\d+(?:\.0+)?$")
_COUNT_BUCKET_LABEL_RE = re.compile(
    r"(?i)^(?:"
    r"none|zero|"
    r"\d+(?:\.\d+)?\s*(?:or\s+more|or\s+fewer|or\s+less|\+)|"
    r"(?:more|less|fewer)\s+than\s+\d+(?:\.\d+)?|"
    r"(?:under|over|at\s+least|up\s+to)\s+\d+(?:\.\d+)?|"
    r"\d+(?:\.\d+)?\s*[-–—]\s*\d+(?:\.\d+)?(?:\s+\w+)?|"
    r"\d+(?:\.\d+)?\s+to\s+\d+(?:\.\d+)?(?:\s+\w+)?|"
    r"\d+(?:\.\d+)?\s*(?:courses?|hours?|days?|weeks?|months?|years?|times?|credits?|faculty|staff|people|students?|friends?|mentors?|advisors?|meetings?|events?)"
    r")$"
)


def _is_count_or_bucket_column(col: str, values: pd.Series) -> bool:
    """判断一列是否为计数/数量分段分布题（如 None / 1 / 2 / 3 / 4 or more、0 / 1-2 / 3-5 / 6+、How many...）。
    此类题项绝不应被盲目折叠为 Yes/No 二元标签（否则 1/2/3 会变成 No 并被 3.5 过滤消失）。
    """
    non_null = values.dropna().astype("string").str.strip()
    non_null = non_null[non_null.ne("")]
    if non_null.empty:
        return False
    uniq = non_null.unique().tolist()
    bare_ints = []
    bucket_hits = 0
    for v in uniq:
        s = str(v).strip()
        if _BARE_INT_RE.match(s):
            bare_ints.append(int(float(s)))
        elif _COUNT_BUCKET_LABEL_RE.match(s):
            bucket_hits += 1

    if _COUNT_STEM_RE.search(str(col)) and (len(bare_ints) + bucket_hits) >= max(1, int(len(uniq) * 0.6)):
        return True
    if bare_ints and bucket_hits >= 1:
        return True
    if bare_ints and 0 in bare_ints and len(bare_ints) == len(uniq):
        return True
    return False


def _is_pure_likert_numeric_column(col: str, values: pd.Series) -> bool:
    """仅当整列非空取值 100% 为 1–6 纯整数、非计数题且跨度 >= 4 时，才判定为纯数字李克特量表（1-3->No, 4-6->Yes）。"""
    if _is_count_or_bucket_column(col, values):
        return False
    non_null = values.dropna().astype("string").str.strip()
    non_null = non_null[non_null.ne("")]
    if non_null.empty:
        return False
    uniq = non_null.unique().tolist()
    if len(uniq) < 2:
        return False
    nums = []
    for v in uniq:
        s = str(v).strip()
        if not _BARE_INT_RE.match(s):
            return False
        iv = int(float(s))
        if iv < 1 or iv > 6:
            return False
        nums.append(iv)
    return max(nums) >= 4


def _is_checkbox_col(col: str, raw_non_null: pd.Series) -> bool:
    if raw_non_null.empty:
        return False
    uniq = raw_non_null.unique().tolist()
    if len(uniq) != 1:
        return False
    val = str(uniq[0]).strip().lower()
    if ":" in str(col):
        left = str(col).split(":", 1)[0].strip().lower()
        if val == left:
            return True
    return False


def load_recode_map_table(df: pd.DataFrame) -> tuple[dict[str, str | None], dict[str, dict[str, str | None]], list[dict]]:
    """解析重编码映射表（Excel / CSV），支持列：
    - 必需列：raw_value, new_value
    - 可选列：question（留空表示全局规则；填列名或清洗后题干表示仅作用于该题）
    - 其他辅助列（如 notes / reason）自动忽略。
    new_value 留空（或 <DROP>）表示将该选项置为空值（剔除）。
    """
    if df is None or df.empty:
        return {}, {}, []
    m = df.copy()
    m.columns = [str(c).strip() for c in m.columns]
    col_lookup = {c.lower(): c for c in m.columns}

    raw_col = col_lookup.get("raw_value") or col_lookup.get("raw") or col_lookup.get("old_value")
    new_col = col_lookup.get("new_value") or col_lookup.get("new") or col_lookup.get("target_value")
    q_col = col_lookup.get("question") or col_lookup.get("column")
    if not raw_col or not new_col:
        raise ValueError(
            f"RECODE_MAP_FILE / local_overrides/recode_map must contain `raw_value` and `new_value` columns (found: {list(m.columns)})."
        )

    global_map: dict[str, str | None] = {}
    by_q_map: dict[str, dict[str, str | None]] = {}
    detail_rows: list[dict] = []

    for _, row in m.iterrows():
        raw_v = row[raw_col]
        if pd.isna(raw_v):
            continue
        raw_str = str(raw_v).strip()
        if not raw_str or raw_str.lower() == "nan":
            continue

        new_v = row[new_col]
        if pd.isna(new_v):
            target = None
        else:
            ns = str(new_v).strip()
            target = None if (not ns or ns.lower() == "nan" or ns.lower() in _DROP_TOKENS) else ns

        q_str = ""
        if q_col is not None and pd.notna(row[q_col]):
            qs = str(row[q_col]).strip()
            if qs and qs.lower() not in {"nan", "*", "all", "(global)", "global"}:
                q_str = qs

        # 同时注册原文与去 HTML 后的键，确保兼容带标签和不带标签的写法
        raw_keys = {raw_str.casefold()}
        cleaned_r = clean_cell_html(raw_str)
        if cleaned_r:
            raw_keys.add(cleaned_r.casefold())

        if q_str:
            q_norm = _norm_key(q_str)
            bucket = by_q_map.setdefault(q_norm, {})
            for rk in raw_keys:
                bucket[rk] = target
        else:
            for rk in raw_keys:
                global_map[rk] = target

        detail_rows.append({
            "question_scope": q_str or "(global)",
            "raw_value": raw_str,
            "new_value": "(drop / NA)" if target is None else target,
        })

    return global_map, by_q_map, detail_rows


def _apply_exact_map_with_lock(
    values: pd.Series,
    raw_values: pd.Series,
    locked: pd.Series,
    mapping_ci: dict[str, str | None],
) -> tuple[pd.Series, pd.Series]:
    """在尚未锁定的单元格上执行大小写不敏感精确替换（同时匹配去 HTML 文本与原文），命中后锁定。"""
    if not mapping_ci:
        return values, locked
    vals = values.copy()
    new_locked = locked.copy()
    valid_idx = vals.index[~new_locked & vals.notna()]
    for idx in valid_idx:
        k_clean = str(vals.at[idx]).strip().casefold()
        k_raw = str(raw_values.at[idx]).strip().casefold() if pd.notna(raw_values.at[idx]) else k_clean
        hit_key = k_clean if k_clean in mapping_ci else (k_raw if k_raw in mapping_ci else None)
        if hit_key is not None:
            target = mapping_ci[hit_key]
            vals.at[idx] = pd.NA if target is None else target
            new_locked.at[idx] = True
    return vals, new_locked


def _format_val_counts(series: pd.Series, limit: int = 12) -> str:
    vc = series.dropna().astype(str).str.strip()
    vc = vc[vc.ne("")].value_counts()
    if vc.empty:
        return ""
    items = [f"{k} ({int(v)})" for k, v in vc.head(limit).items()]
    if len(vc) > limit:
        items.append(f"...(+{len(vc) - limit})")
    return "; ".join(items)


def _format_change_map(raw_s: pd.Series, rec_s: pd.Series, auto_na_mask: pd.Series) -> tuple[str, int]:
    """统计每个原始取值的重编码结果，区分 (auto-NA) 与普通 (dropped)，返回 (可读映射摘要, 变化取值数)。"""
    pair_df = pd.DataFrame({"raw": raw_s, "rec": rec_s, "auto_na": auto_na_mask})
    pair_df = pair_df.loc[pair_df["raw"].notna()].copy()
    if pair_df.empty:
        return "", 0
    parts = []
    changed_n = 0
    for raw_val, sub in pair_df.groupby("raw", sort=False):
        targets = sub["rec"].dropna().astype(str).unique().tolist()
        if not targets:
            tag = "(auto-NA)" if sub["auto_na"].all() else "(dropped)"
            parts.append(f"{raw_val} -> {tag}")
            changed_n += 1
        elif len(targets) == 1 and targets[0] == str(raw_val):
            parts.append(f"{raw_val} -> [UNCHANGED]")
        else:
            t_str = "/".join(targets)
            parts.append(f"{raw_val} -> {t_str}")
            if t_str != str(raw_val):
                changed_n += 1
    return "; ".join(parts), changed_n


def build_ai_recode_prompt(audit_df: pd.DataFrame) -> str:
    """根据 1.3_0recode_prep.xlsx 的 ERROR / WARN 行生成可直接上传或粘贴给 AI 的提示词，
    要求 AI 直接输出可下载的 recode_patch.xlsx（并附简要 Python 字典备选）。"""
    flagged = audit_df.loc[audit_df["flag"].astype(str).str.startswith(("ERROR:", "WARN:"))].copy()
    blocks = []
    for _, row in flagged.iterrows():
        blocks.append(
            f"- Column: {row['column']}\n"
            f"  Flag: {row['flag']}\n"
            f"  Raw values: {row['raw_unique_values']}\n"
            f"  After current recode: {row['recoded_unique_values']}\n"
            f"  Current mapping: {row['value_mapping']}"
        )
    body = "\n".join(blocks)
    return (
        "Task: Review the flagged survey columns below (incomplete binary recodes or uncollapsed ordinal/Likert scales) "
        "and generate a ready-to-download Excel file named `recode_patch.xlsx` so I can drop it directly into `data/` "
        "(or `local_overrides/recode_map.xlsx` to apply permanently across all projects).\n\n"
        "Output format (REQUIRED):\n"
        "- Generate and provide a downloadable Excel file named `recode_patch.xlsx` (first sheet).\n"
        "  (If your environment cannot export `.xlsx`, provide a downloadable `recode_patch.csv` instead.)\n"
        "- Required exact column headers: `question`, `raw_value`, `new_value`, `notes`.\n"
        "  - `question`: leave BLANK if the rule is universal across surveys (e.g., `Acceptable -> No`, `Very helpful -> Yes`); "
        "fill the EXACT `Column` string verbatim if the rule only applies to that specific question.\n"
        "  - `raw_value`: copy the exact raw option string verbatim (do NOT include counts like `(12)`).\n"
        "  - `new_value`: target binary/collapsed label (e.g., `Yes`, `No`, `Agree`, `Disagree`, `Satisfied`, `Dissatisfied`). "
        "Leave `new_value` COMPLETELY BLANK to drop/exclude non-substantive options (e.g., `Not applicable`, `Unsure`, `Prefer not to say`).\n"
        "  - `notes`: brief rationale for human review (`survey-assess` ignores extra columns automatically).\n"
        "- In chat, also print (1) a short summary of any columns that should NOT be collapsed to binary (e.g., standalone count/frequency/demographic items — omit those from `recode_patch.xlsx`), "
        "and (2) a concise Python `RECODE` / `RECODE_BY_QUESTION` snippet as an alternative if only 1–3 values need fixing.\n\n"
        "Strict rules:\n"
        "1. Only include options that genuinely need recoding or dropping; omit non-scale count/categorical questions.\n"
        "2. Keep binary conventions consistent (e.g., Top-2-Box positive -> `Yes`/`Agree`/`Satisfied`; non-applicable/unsure -> BLANK).\n"
        "3. Copy `raw_value` and any non-blank `question` STRICTLY verbatim.\n\n"
        f"=== Flagged columns from Stage 1.3 ({len(flagged)} columns) ===\n{body}\n"
    )


def recode_value_with_audit(
    df,
    protected=(),
    excluded=(),
    overrides=None,
    use_defaults=USE_DEFAULT_RECODE,
    earlier_profile=None,
    exact_by_question=None,
    recode_map_df=None,
    recode_map_label=None,
    local_recode_map_df=None,
    local_recode_map_label=None,
    max_unique_for_numeric_recode: int = 10,
    use_auto_na: bool = USE_AUTO_NA,
    na_keep_values=(),
):
    """执行自适应 HTML 清洗 + 4 层优先级重编码 + 自适应非实质选项转 NA，并生成三页签审计表：
    1. 非保护列先剥离单元格 HTML 标签（如 `<strong>Not Applicable</strong>` → `Not Applicable`）；
    2. 按优先级应用精确映射（命中锁定不被下层正则覆盖）：
       `RECODE_BY_QUESTION` > 项目 `RECODE_MAP_FILE` > 机构持久化 `local_overrides/recode_map.xlsx`；
    3. 自适应非实质选项转 `NA`（移出分母 `total_n`）：命中 `DEFAULT_NA_PATTERNS`（`Not Applicable`、`N/A`、
       `Does not apply`、`Prefer not to say`、`Don't know`、`Unsure`、`No opinion` 等）且不在 `NA_KEEP_VALUES` 时置空；
       保留 `"None"` / `"No"` / `"Never"` / `"0"` 及 5 点量表 `"Neutral"` 在分母中；
    4. 对剩余非 `RECODE_EXCLUDE`、非数值保护单元格执行正则规则（项目 `RECODE` > `FIS_RULES` + `local_overrides` + `RECODE_PROFILE`）。

    返回：(recoded_df, audit_df, sources_df, rules_detail_df)
    """
    out = df.copy()
    protected_set = set(protected or ())
    excluded_set = set(excluded or ())
    na_keep_values = tuple(na_keep_values or ())

    defaults = rename_values(earlier_profile) if use_defaults else {}
    overrides = overrides or {}
    rules = {**overrides, **{k: v for k, v in defaults.items() if k not in overrides}}

    proj_global_map, proj_q_map, proj_map_rows = load_recode_map_table(recode_map_df)
    inst_global_map, inst_q_map, inst_map_rows = load_recode_map_table(local_recode_map_df)

    ebq_exact: dict[str, dict[str, str | None]] = {}
    ebq_norm: dict[str, dict[str, str | None]] = {}
    for qk, qdict in (exact_by_question or {}).items():
        ci = {}
        for k, v in (qdict or {}).items():
            ci[str(k).strip().casefold()] = v
            ck = clean_cell_html(k)
            if ck:
                ci[ck.casefold()] = v
        ebq_exact[str(qk)] = ci
        ebq_norm[_norm_key(str(qk))] = ci

    audit_rows = []
    for col in out.columns:
        raw_vals = out[col].astype("string").str.strip()
        raw_vals = raw_vals.mask(raw_vals.str.fullmatch(r"(?i)nan|", na=False))
        raw_non_null = raw_vals.dropna()
        raw_u = int(raw_non_null.nunique())

        if col in protected_set:
            audit_rows.append({
                "column": col,
                "role": "protected",
                "raw_n_unique": raw_u,
                "recoded_n_unique": raw_u,
                "dropped_to_na_n": 0,
                "raw_unique_values": _format_val_counts(raw_vals),
                "recoded_unique_values": _format_val_counts(raw_vals),
                "value_mapping": "(skipped: protected)",
                "flag": "OK (protected)",
                "suggestion": "",
                "_sev": 3,
            })
            continue

        # 剥离单元格 HTML 标签与实体（例如 <strong>Not Applicable</strong> -> Not Applicable）
        cleaned_list = [clean_cell_html(v) for v in raw_vals]
        values = pd.Series([pd.NA if v is None else v for v in cleaned_list], index=raw_vals.index, dtype="string")
        locked = pd.Series(False, index=values.index)
        auto_na_mask = pd.Series(False, index=values.index)
        col_stems = _column_stem_candidates(col)

        if col in excluded_set:
            # RECODE_EXCLUDE 保留原始量表层级，但仍自动剔除 Not Applicable / N/A 等非实质作答以防污染分母
            if use_auto_na:
                for idx in values.index[values.notna()]:
                    if is_auto_na_value(values.at[idx], keep_values=na_keep_values):
                        values.at[idx] = pd.NA
                        auto_na_mask.at[idx] = True
            out[col] = values
            rec_u = int(values.dropna().nunique())
            na_dropped = int(auto_na_mask.sum())
            change_str, _ = _format_change_map(raw_vals, values, auto_na_mask)
            audit_rows.append({
                "column": col,
                "role": "excluded",
                "raw_n_unique": raw_u,
                "recoded_n_unique": rec_u,
                "dropped_to_na_n": na_dropped,
                "raw_unique_values": _format_val_counts(raw_vals),
                "recoded_unique_values": _format_val_counts(values),
                "value_mapping": change_str if na_dropped else "(skipped: RECODE_EXCLUDE)",
                "flag": "OK (excluded)",
                "suggestion": "",
                "_sev": 3,
            })
            continue

        # Priority 1: RECODE_BY_QUESTION
        if col in ebq_exact:
            values, locked = _apply_exact_map_with_lock(values, raw_vals, locked, ebq_exact[col])
        else:
            for st in col_stems:
                if st in ebq_norm:
                    values, locked = _apply_exact_map_with_lock(values, raw_vals, locked, ebq_norm[st])

        # Priority 2: Project RECODE_MAP_FILE (question-specific, then global)
        for st in col_stems:
            if st in proj_q_map:
                values, locked = _apply_exact_map_with_lock(values, raw_vals, locked, proj_q_map[st])
        values, locked = _apply_exact_map_with_lock(values, raw_vals, locked, proj_global_map)

        # Priority 3: Institutional persistent local_overrides/recode_map.xlsx/.csv
        for st in col_stems:
            if st in inst_q_map:
                values, locked = _apply_exact_map_with_lock(values, raw_vals, locked, inst_q_map[st])
        values, locked = _apply_exact_map_with_lock(values, raw_vals, locked, inst_global_map)

        # 豁免列表 NA_KEEP_VALUES：锁定这些单元格，确保既不被 Auto-NA 也不被下层 FIS_RULES 置空
        keep_norm = {
            clean_cell_html(k).casefold()
            for k in na_keep_values
            if clean_cell_html(k) is not None
        }
        if keep_norm:
            for idx in values.index[~locked & values.notna()]:
                if str(values.at[idx]).strip().casefold() in keep_norm:
                    locked.at[idx] = True

        # Adaptive Auto-NA (strips Not Applicable / N/A / Prefer not to say / Don't know from denominator)
        if use_auto_na:
            for idx in values.index[~locked & values.notna()]:
                if is_auto_na_value(values.at[idx], keep_values=na_keep_values):
                    values.at[idx] = pd.NA
                    locked.at[idx] = True
                    auto_na_mask.at[idx] = True

        # Priority 4: Numeric guard + Count/Bucket distribution guard + Pure 1-6 Likert + Regex rules
        is_num_guarded = bool(
            max_unique_for_numeric_recode and _is_non_likert_numeric(values, max_unique=max_unique_for_numeric_recode)
        )
        is_count_guarded = (not is_num_guarded) and _is_count_or_bucket_column(col, values)
        if (not is_num_guarded) and (not is_count_guarded):
            unlocked_idx = values.index[~locked & values.notna()]
            if len(unlocked_idx) > 0:
                if use_defaults and _is_pure_likert_numeric_column(col, values):
                    sub_vals = values.loc[unlocked_idx].map(
                        lambda v: "Yes" if int(float(str(v).strip())) >= 4 else "No"
                    )
                    values.loc[unlocked_idx] = sub_vals
                else:
                    sub_vals = values.loc[unlocked_idx].copy()
                    for pattern, replacement in rules.items():
                        if replacement is None:
                            missing_pattern = re.compile(pattern, re.I)
                            sub_vals = sub_vals.mask(
                                sub_vals.map(lambda value: bool(missing_pattern.search(value)) if isinstance(value, str) else False)
                            )
                        else:
                            sub_vals = sub_vals.str.replace(pattern, replacement, flags=re.I, regex=True)
                    values.loc[unlocked_idx] = sub_vals

        out[col] = values

        rec_non_null = values.dropna()
        rec_vals_list = [str(v).strip() for v in rec_non_null.unique().tolist() if str(v).strip()]
        rec_low = {v.casefold() for v in rec_vals_list}
        rec_u = len(rec_vals_list)
        na_dropped = int((raw_vals.notna() & values.isna()).sum())
        change_str, changed_n = _format_change_map(raw_vals, values, auto_na_mask)

        if is_num_guarded:
            role, flag, suggestion, sev = "numeric_guarded", "OK (numeric guarded)", "", 3
        elif is_count_guarded:
            role, flag, suggestion, sev = "count_distribution", "OK (non-scale)", "", 2
        elif _is_checkbox_col(col, raw_non_null):
            role, flag, suggestion, sev = "checkbox", "OK (checkbox)", "", 3
        elif rec_u == 0:
            role, flag, suggestion, sev = "empty_after_recode", "OK (all dropped/empty)", "", 3
        elif rec_low <= _BINARY_TARGETS and rec_u <= 2:
            role, flag, suggestion, sev = "recoded_binary", "OK (binary)", "", 3
        else:
            has_bin = bool(rec_low & _BINARY_TARGETS)
            locked_targets_low = {
                str(v).strip().casefold()
                for v in values.loc[locked].dropna().unique().tolist()
                if str(v).strip()
            }
            non_bin_vals = [
                v for v in rec_vals_list
                if v.casefold() not in _BINARY_TARGETS and v.casefold() not in locked_targets_low
            ]
            scale_hits = [v for v in rec_vals_list if _SCALE_CUE_RE.match(v) and v.casefold() not in locked_targets_low]
            non_bin_scale_hits = [v for v in non_bin_vals if _SCALE_CUE_RE.match(v)]
            all_num_or_range = all(bool(_NUMERIC_RANGE_VAL_RE.match(v)) for v in rec_vals_list)
            is_non_scale_stem = bool(_NON_SCALE_STEM_RE.search(str(col)))

            if has_bin and non_bin_vals and (changed_n > 0 or bool(non_bin_scale_hits)):
                role = "partial_binary"
                flag = "ERROR: PARTIAL_BINARY_RECODE"
                suggestion = (
                    f"Step 1 [OPEN]: data/1.3_0recode_prep.xlsx (unrecoded residual values: {non_bin_vals}; prompt ready at data/1.3_0ai_recode_prompt.txt). "
                    "Step 2 [EDIT]: Drop data/recode_patch.xlsx into data/ (auto-detected by RECODE_MAP_FILE='auto'; or add to local_overrides/recode_map.xlsx; or add column to RECODE_EXCLUDE). "
                    "Step 3 [RERUN]: survey run --through 1."
                )
                sev = 0
            elif (not all_num_or_range) and (not is_non_scale_stem) and (
                len(scale_hits) >= 2 or (rec_u >= 3 and len(scale_hits) >= 1)
            ):
                role = "scale_candidate"
                flag = "WARN: UNCOLLAPSED_SCALE"
                suggestion = (
                    f"Step 1 [OPEN]: data/1.3_0recode_prep.xlsx (detected uncollapsed scale labels: {scale_hits}). "
                    "Step 2 [EDIT]: Collapse via data/1.3_0ai_recode_prompt.txt -> drop data/recode_patch.xlsx into data/ (auto-detected by RECODE_MAP_FILE='auto'), or add column to RECODE_EXCLUDE in src/0.setup/0_1.3recode_options.py. "
                    "Step 3 [RERUN]: survey run --through 1."
                )
                sev = 1
            else:
                role = "recoded_other" if changed_n > 0 else "categorical_or_count"
                flag = "OK (recoded)" if changed_n > 0 else "OK (non-scale)"
                suggestion = ""
                sev = 2

        audit_rows.append({
            "column": col,
            "role": role,
            "raw_n_unique": raw_u,
            "recoded_n_unique": rec_u,
            "dropped_to_na_n": na_dropped,
            "raw_unique_values": _format_val_counts(raw_vals),
            "recoded_unique_values": _format_val_counts(values),
            "value_mapping": change_str,
            "flag": flag,
            "suggestion": suggestion,
            "_sev": sev,
        })

    from helperfunction import annotate_prep_impacts
    if audit_rows:
        audit_df = annotate_prep_impacts(
            pd.DataFrame(audit_rows)
            .sort_values(["_sev", "column"], kind="stable")
            .drop(columns="_sev")
            .reset_index(drop=True),
            "1.3_0recode_prep.xlsx",
        )
    else:
        audit_df = pd.DataFrame(columns=[
            "column", "role", "raw_n_unique", "recoded_n_unique", "dropped_to_na_n",
            "raw_unique_values", "recoded_unique_values", "value_mapping", "flag",
            "suggestion", "impact_if_ignored", "impact_if_fixed",
        ])

    from helperfunction import FIS_RULES, EARLIER_ADDITIONS
    local_regex, local_profiles = load_local_recode_overrides()
    profile_rules = {}
    if earlier_profile:
        all_profs = {**EARLIER_ADDITIONS, **local_profiles}
        profile_rules = all_profs.get(earlier_profile, {})

    sources_rows = [
        {
            "priority": "0 (Pre-clean)",
            "layer": "HTML Strip + Adaptive Auto-NA",
            "location": "helperfunction/0.setup/0_1.3recode_options.py",
            "active": bool(use_auto_na),
            "rule_count": len(DEFAULT_NA_PATTERNS) if use_auto_na else 0,
            "notes": f"Strips HTML tags and converts non-substantive values (Not Applicable/N/A/Prefer not to say/Not used) to NA (exemptions NA_KEEP_VALUES={list(na_keep_values)})",
        },
        {
            "priority": "1 (Highest)",
            "layer": "Project RECODE_BY_QUESTION",
            "location": "src/0.setup/0_1.3recode_options.py",
            "active": bool(exact_by_question),
            "rule_count": sum(len(v or {}) for v in (exact_by_question or {}).values()),
            "notes": "Per-question exact overrides (inherited via --template)",
        },
        {
            "priority": "2",
            "layer": "Project RECODE_MAP_FILE",
            "location": str(recode_map_label or "(not set)"),
            "active": bool(proj_map_rows),
            "rule_count": len(proj_map_rows),
            "notes": "Project-level Excel/CSV patch map (e.g., data/recode_patch.xlsx)",
        },
        {
            "priority": "3",
            "layer": "Institutional local_overrides/recode_map",
            "location": str(local_recode_map_label or "(not present)"),
            "active": bool(inst_map_rows),
            "rule_count": len(inst_map_rows),
            "notes": "Persistent institutional map (gitignored; auto-loaded across all local projects)",
        },
        {
            "priority": "4a",
            "layer": "Project RECODE (regex)",
            "location": "src/0.setup/0_1.3recode_options.py",
            "active": bool(overrides),
            "rule_count": len(overrides),
            "notes": "Project-level regex overrides (inherited via --template)",
        },
        {
            "priority": "4b",
            "layer": "Shared FIS_RULES (defaults)",
            "location": "helperfunction/0.setup/0_1.3recode_options.py",
            "active": bool(use_defaults),
            "rule_count": len(FIS_RULES) if use_defaults else 0,
            "notes": f"USE_DEFAULT_RECODE={bool(use_defaults)}",
        },
        {
            "priority": "4c",
            "layer": "Institutional local_overrides/recode_rules.py",
            "location": "local_overrides/recode_rules.py",
            "active": bool(use_defaults and local_regex),
            "rule_count": len(local_regex) if use_defaults else 0,
            "notes": f"Private institutional regex rules ({len(local_profiles)} custom profile(s))",
        },
        {
            "priority": "4d",
            "layer": f"RECODE_PROFILE ({earlier_profile or 'None'})",
            "location": "helperfunction / local_overrides",
            "active": bool(use_defaults and earlier_profile),
            "rule_count": len(profile_rules) if use_defaults else 0,
            "notes": "Optional named historical recode profile",
        },
    ]
    sources_df = pd.DataFrame(sources_rows)

    detail_list = []
    if use_auto_na:
        for pat in DEFAULT_NA_PATTERNS:
            detail_list.append({
                "layer": "0. Adaptive Auto-NA",
                "question_scope": "(global after HTML strip)",
                "pattern_or_raw": str(pat),
                "target_value": "(auto-NA / excluded from denominator)",
            })
    for qk, qdict in (exact_by_question or {}).items():
        for rv, nv in (qdict or {}).items():
            detail_list.append({
                "layer": "1. RECODE_BY_QUESTION",
                "question_scope": str(qk),
                "pattern_or_raw": str(rv),
                "target_value": "(drop / NA)" if nv is None else str(nv),
            })
    for r in proj_map_rows:
        detail_list.append({
            "layer": "2. RECODE_MAP_FILE",
            "question_scope": r["question_scope"],
            "pattern_or_raw": r["raw_value"],
            "target_value": r["new_value"],
        })
    for r in inst_map_rows:
        detail_list.append({
            "layer": "3. local_overrides/recode_map",
            "question_scope": r["question_scope"],
            "pattern_or_raw": r["raw_value"],
            "target_value": r["new_value"],
        })
    for pat, rep in rules.items():
        detail_list.append({
            "layer": "4. Regex Rules (Project/Shared/Local/Profile)",
            "question_scope": "(global regex)",
            "pattern_or_raw": str(pat),
            "target_value": "(drop / NA)" if rep is None else str(rep),
        })
    rules_detail_df = pd.DataFrame(
        detail_list, columns=["layer", "question_scope", "pattern_or_raw", "target_value"]
    )
    return out, audit_df, sources_df, rules_detail_df


def recode_value(
    df,
    protected=(),
    overrides=None,
    use_defaults=USE_DEFAULT_RECODE,
    earlier_profile=None,
    exact_by_question=None,
    max_unique_for_numeric_recode: int = 10,
    recode_map_df=None,
    local_recode_map_df=None,
    use_auto_na: bool = USE_AUTO_NA,
    na_keep_values=(),
):
    """兼容原有直接调用接口：返回重编码后的 DataFrame。"""
    recoded, _, _, _ = recode_value_with_audit(
        df,
        protected=protected,
        overrides=overrides,
        use_defaults=use_defaults,
        earlier_profile=earlier_profile,
        exact_by_question=exact_by_question,
        recode_map_df=recode_map_df,
        local_recode_map_df=local_recode_map_df,
        max_unique_for_numeric_recode=max_unique_for_numeric_recode,
        use_auto_na=use_auto_na,
        na_keep_values=na_keep_values,
    )
    return recoded


def _save_multi_sheet_excel(path: Path, sheets: dict[str, pd.DataFrame]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".xlsx", delete=False) as f:
        temp = Path(f.name)
    try:
        with pd.ExcelWriter(temp, engine="openpyxl") as writer:
            for name, frame in sheets.items():
                frame.to_excel(writer, sheet_name=name[:31], index=False)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def discover_auto_recode_map_file(
    project_dir: Path,
    raw_file: str | None = None,
    exclude_files=(),
) -> str | None:
    """When RECODE_MAP_FILE == 'auto', auto-discover a drop-in recode patch table in data/ (e.g. recode_patch.xlsx).

    Matches recode_patch* / recode_map* / recode_rules* (.xlsx/.xls/.xlsm/.csv),
    strictly ignoring pipeline-numbered files (e.g. 1.3_0recode_prep.xlsx), lockfiles, raw_file, rosters, history, and qa_map*.
    """
    data_dir = Path(project_dir) / "data"
    if not data_dir.is_dir():
        return None
    excluded = {
        Path(str(f)).name.lower()
        for f in (raw_file, *(exclude_files or ()))
        if f and str(f).strip().lower() != "auto"
    }
    candidates = []
    for item in sorted(data_dir.iterdir()):
        if not item.is_file() or item.suffix.lower() not in {".xlsx", ".xls", ".xlsm", ".csv"}:
            continue
        low = item.name.lower()
        if low in excluded or low.startswith(("~$", ".")) or re.match(r"^\d+\.\d+", low):
            continue
        if re.search(r"(?:^|[_\-\s])(?:pop|population|roster|hist(?:ory|orical)?|qa[_\-\s]?map|map[_\-\s]?qa|major[_\-\s]?to[_\-\s]?school)", low):
            continue
        if re.search(r"(?:^|[_\-\s])(?:recode[_\-\s]?patch|recode[_\-\s]?map|recode[_\-\s]?rules)", low):
            candidates.append(item.name)
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        raise ValueError(
            f"RECODE_MAP_FILE='auto' found multiple candidate recode map files in data/: {candidates}. "
            "Keep only one recode patch file in data/ or set an explicit RECODE_MAP_FILE filename (or None) in src/0.setup/0_1.3recode_options.py."
        )
    return None


def run_recode_value(p):
    """Pipeline runner for Step 1.3: supports RECODE_MAP_FILE='auto' drop-in discovery and logs recode audit."""
    map_file = getattr(p, "RECODE_MAP_FILE", None)
    auto_detected_recode_map = False
    if isinstance(map_file, str) and map_file.strip().lower() == "auto":
        map_file = discover_auto_recode_map_file(
            p.PROJECT,
            raw_file=getattr(p, "RAW_FILE", None),
            exclude_files=(
                getattr(p, "POP_FILE", None),
                getattr(p, "HISTORY_FILE", None),
                getattr(p, "QA_MAP_FILE", None),
                getattr(p, "LOOKUP_FILE", None),
            ),
        )
        p.RECODE_MAP_FILE = map_file
        auto_detected_recode_map = bool(map_file)
        if map_file:
            print(f" [Auto-detected recode map: {map_file}]", end="", flush=True)
    proj_map_df = p.read(map_file, preserve_answers=True) if map_file else None
    inst_map_df, inst_map_path = load_local_recode_map()

    recoded, audit_df, sources_df, rules_detail_df = recode_value_with_audit(
        p.df,
        protected=p.protect,
        excluded=p.RECODE_EXCLUDE,
        overrides=p.RECODE,
        use_defaults=p.USE_DEFAULT_RECODE,
        earlier_profile=p.RECODE_PROFILE,
        exact_by_question=getattr(p, "RECODE_BY_QUESTION", None),
        recode_map_df=proj_map_df,
        recode_map_label=map_file,
        local_recode_map_df=inst_map_df,
        local_recode_map_label=inst_map_path,
        max_unique_for_numeric_recode=getattr(p, "RECODE_MAX_UNIQUE", 10),
        use_auto_na=getattr(p, "USE_AUTO_NA", USE_AUTO_NA),
        na_keep_values=getattr(p, "NA_KEEP_VALUES", ()),
    )

    prep_path = p.PROJECT / "data" / "1.3_0recode_prep.xlsx"
    _save_multi_sheet_excel(
        prep_path,
        {
            "Column_Recode_Audit": audit_df,
            "Active_Rule_Sources": sources_df,
            "Active_Rules_Detail": rules_detail_df,
        },
    )
    p.recode_audit = audit_df

    n_err = int(audit_df["flag"].astype(str).str.startswith("ERROR:").sum())
    n_warn = int(audit_df["flag"].astype(str).str.startswith("WARN:").sum())
    n_auto_na = int(audit_df["dropped_to_na_n"].sum()) if "dropped_to_na_n" in audit_df.columns else 0
    if n_err or n_warn:
        prompt_txt = build_ai_recode_prompt(audit_df)
        (p.PROJECT / "data" / "1.3_0ai_recode_prompt.txt").write_text(prompt_txt, encoding="utf-8")
        print(
            f" [Recode audit: {n_err} ERROR / {n_warn} WARN, Auto-NA={n_auto_na} cell(s) -> data/1.3_0recode_prep.xlsx & data/1.3_0ai_recode_prompt.txt]",
            end="",
            flush=True,
        )

    if hasattr(p, "add_note"):
        cnt_cols = audit_df.loc[audit_df["role"].eq("count_distribution"), "column"].tolist()
        parts = []
        if map_file:
            parts.append(f"Loaded project recode map data/{map_file}" + (" (auto-detected)" if auto_detected_recode_map else ""))
        parts.append(f"Auto-NA excluded {n_auto_na} non-substantive cell(s) from denominators")
        if cnt_cols:
            preview = ", ".join(repr(c) for c in cnt_cols[:3]) + (f" ({len(cnt_cols)} total)" if len(cnt_cols) > 3 else "")
            parts.append(f"Protected {len(cnt_cols)} count/bucket item(s) from binary collapse ({preview})")
        if n_err or n_warn:
            parts.append(f"Flagged {n_err} ERROR / {n_warn} WARN (wrote data/1.3_0ai_recode_prompt.txt)")
        p.add_note(
            "1.3",
            "Recode & Auto-NA Denominator Audit",
            "; ".join(parts),
            review_file="data/1.3_0recode_prep.xlsx",
            edit_where="src/0.setup/0_1.3recode_options.py (RECODE_MAP_FILE / RECODE_EXCLUDE / NA_KEEP_VALUES) or local_overrides/recode_map.xlsx",
            severity="warn" if (n_err or n_warn) else "info",
        )

    p.df = p.record("1.3recode_value.csv", recoded)
