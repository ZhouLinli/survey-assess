import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import pandas as pd
from helperfunction import USE_DEFAULT_RECODE, rename_values, load_local_recode_map, load_local_recode_overrides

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

    返回：(global_map_lower, by_question_norm_map, detail_rows)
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
            f"RECODE_MAP_FILE / local_overrides/recode_map 必须包含列 raw_value 与 new_value（当前列：{list(m.columns)}）"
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

        if q_str:
            q_norm = _norm_key(q_str)
            by_q_map.setdefault(q_norm, {})[raw_str.casefold()] = target
        else:
            global_map[raw_str.casefold()] = target

        detail_rows.append({
            "question_scope": q_str or "(global)",
            "raw_value": raw_str,
            "new_value": "(drop / NA)" if target is None else target,
        })

    return global_map, by_q_map, detail_rows


def _apply_exact_map_with_lock(
    values: pd.Series,
    locked: pd.Series,
    mapping_ci: dict[str, str | None],
) -> tuple[pd.Series, pd.Series]:
    """在尚未锁定的单元格上执行大小写不敏感的精确替换，并锁定已命中的单元格防止被后续低优先级正则覆盖。"""
    if not mapping_ci:
        return values, locked
    vals = values.copy()
    new_locked = locked.copy()
    valid_idx = vals.index[~new_locked & vals.notna()]
    for idx in valid_idx:
        k = str(vals.at[idx]).strip().casefold()
        if k in mapping_ci:
            target = mapping_ci[k]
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


def _format_change_map(raw_s: pd.Series, rec_s: pd.Series) -> tuple[str, int]:
    """统计每个原始取值的重编码结果，返回 (可读映射摘要, 发生变化的唯一取值数)。"""
    pair_df = pd.DataFrame({"raw": raw_s, "rec": rec_s})
    pair_df = pair_df.loc[pair_df["raw"].notna()].copy()
    if pair_df.empty:
        return "", 0
    parts = []
    changed_n = 0
    for raw_val, sub in pair_df.groupby("raw", sort=False):
        targets = sub["rec"].dropna().astype(str).unique().tolist()
        if not targets:
            parts.append(f"{raw_val} -> (dropped)")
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
        "Leave `new_value` COMPLETELY BLANK to drop/exclude non-substantive options (e.g., `Not applicable`, `Neutral`, `Unsure`, `Prefer not to say`).\n"
        "  - `notes`: brief rationale for human review (`survey-assess` ignores extra columns automatically).\n"
        "- In chat, also print (1) a short summary of any columns that should NOT be collapsed to binary (e.g., standalone count/frequency/demographic items — omit those from `recode_patch.xlsx`), "
        "and (2) a concise Python `RECODE` / `RECODE_BY_QUESTION` snippet as an alternative if only 1–3 values need fixing.\n\n"
        "Strict rules:\n"
        "1. Only include options that genuinely need recoding or dropping; omit non-scale count/categorical questions.\n"
        "2. Keep binary conventions consistent (e.g., Top-2-Box positive -> `Yes`/`Agree`/`Satisfied`; neutral/unsure/N/A -> BLANK).\n"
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
):
    """执行 4 层优先级重编码并同步生成完整审计表：
    优先级（从高到低，高优先级命中后锁定该单元格不被低优先级覆盖）：
    1. 项目 `RECODE_BY_QUESTION`（按列精确替换）
    2. 项目 `RECODE_MAP_FILE`（如 `data/recode_patch.xlsx`，按列优先再全局）
    3. 机构持久化 `local_overrides/recode_map.xlsx` / `.csv`（按列优先再全局，对本机所有项目自动生效）
    4. 正则规则（项目 `RECODE` > `FIS_RULES` + `local_overrides/recode_rules.py` + `RECODE_PROFILE`）

    返回：(recoded_df, audit_df, sources_df, rules_detail_df)
    """
    out = df.copy()
    protected_set = set(protected or ())
    excluded_set = set(excluded or ())
    skip_set = protected_set | excluded_set

    defaults = rename_values(earlier_profile) if use_defaults else {}
    overrides = overrides or {}
    rules = {**overrides, **{k: v for k, v in defaults.items() if k not in overrides}}

    proj_global_map, proj_q_map, proj_map_rows = load_recode_map_table(recode_map_df)
    inst_global_map, inst_q_map, inst_map_rows = load_recode_map_table(local_recode_map_df)

    # 汇总按列 exact_by_question（支持精确列名或归一化题干）
    ebq_exact: dict[str, dict[str, str | None]] = {}
    ebq_norm: dict[str, dict[str, str | None]] = {}
    for qk, qdict in (exact_by_question or {}).items():
        ci = {str(k).strip().casefold(): v for k, v in (qdict or {}).items()}
        ebq_exact[str(qk)] = ci
        ebq_norm[_norm_key(str(qk))] = ci

    audit_rows = []
    for col in out.columns:
        raw_vals = out[col].astype("string").str.strip()
        raw_vals = raw_vals.mask(raw_vals.str.fullmatch(r"(?i)nan|", na=False))
        raw_non_null = raw_vals.dropna()
        raw_u = int(raw_non_null.nunique())

        if col in skip_set:
            role = "protected" if col in protected_set else "excluded"
            audit_rows.append({
                "column": col,
                "role": role,
                "raw_n_unique": raw_u,
                "recoded_n_unique": raw_u,
                "raw_unique_values": _format_val_counts(raw_vals),
                "recoded_unique_values": _format_val_counts(raw_vals),
                "value_mapping": "(skipped: protected/RECODE_EXCLUDE)",
                "flag": f"OK ({role})",
                "suggestion": "",
                "_sev": 3,
            })
            continue

        values = raw_vals.copy()
        locked = pd.Series(False, index=values.index)
        col_stems = _column_stem_candidates(col)

        # Priority 1: RECODE_BY_QUESTION
        if col in ebq_exact:
            values, locked = _apply_exact_map_with_lock(values, locked, ebq_exact[col])
        else:
            for st in col_stems:
                if st in ebq_norm:
                    values, locked = _apply_exact_map_with_lock(values, locked, ebq_norm[st])

        # Priority 2: Project RECODE_MAP_FILE (question-specific, then global)
        for st in col_stems:
            if st in proj_q_map:
                values, locked = _apply_exact_map_with_lock(values, locked, proj_q_map[st])
        values, locked = _apply_exact_map_with_lock(values, locked, proj_global_map)

        # Priority 3: Institutional persistent local_overrides/recode_map.xlsx/.csv (question-specific, then global)
        for st in col_stems:
            if st in inst_q_map:
                values, locked = _apply_exact_map_with_lock(values, locked, inst_q_map[st])
        values, locked = _apply_exact_map_with_lock(values, locked, inst_global_map)

        # Priority 4: Numeric guard + Regex rules on unlocked cells only
        is_num_guarded = bool(
            max_unique_for_numeric_recode and _is_non_likert_numeric(raw_vals, max_unique=max_unique_for_numeric_recode)
        )
        if not is_num_guarded:
            unlocked_idx = values.index[~locked & values.notna()]
            if len(unlocked_idx) > 0:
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
        change_str, changed_n = _format_change_map(raw_vals, values)

        # 智能判定列角色与漏重编码预警
        if is_num_guarded:
            role, flag, suggestion, sev = "numeric_guarded", "OK (numeric guarded)", "", 3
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
            # 已被用户显式映射锁定的目标值属于刻意保留，不算遗漏残值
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
                    f"该列已含二元标签但仍残留未重编码值 {non_bin_vals}。"
                    "请把 data/1.3_0ai_recode_prompt.txt 传给 AI 生成 data/recode_patch.xlsx（或写入 local_overrides/recode_map.xlsx 永久生效），"
                    "在 0_1.3recode_options.py 设 RECODE_MAP_FILE = 'recode_patch.xlsx'；若特意保留原多级标签请加入 RECODE_EXCLUDE。"
                )
                sev = 0
            elif (not all_num_or_range) and (not is_non_scale_stem) and (
                len(scale_hits) >= 2 or (rec_u >= 3 and len(scale_hits) >= 1)
            ):
                role = "scale_candidate"
                flag = "WARN: UNCOLLAPSED_SCALE"
                suggestion = (
                    f"检测到疑似未合并的序数/态度量表取值（命中 {scale_hits}）。"
                    "如需统一折叠为二元指标，请将 data/1.3_0ai_recode_prompt.txt 传给 AI 生成 data/recode_patch.xlsx；"
                    "若刻意保留原多级分布请加入 RECODE_EXCLUDE。"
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
            "raw_unique_values": _format_val_counts(raw_vals),
            "recoded_unique_values": _format_val_counts(values),
            "value_mapping": change_str,
            "flag": flag,
            "suggestion": suggestion,
            "_sev": sev,
        })

    audit_df = (
        pd.DataFrame(audit_rows)
        .sort_values(["_sev", "column"], kind="stable")
        .drop(columns="_sev")
        .reset_index(drop=True)
    )

    # 规则来源总览表（Sheet 2）与明细表（Sheet 3）
    from helperfunction import FIS_RULES, EARLIER_ADDITIONS
    local_regex, local_profiles = load_local_recode_overrides()
    profile_rules = {}
    if earlier_profile:
        all_profs = {**EARLIER_ADDITIONS, **local_profiles}
        profile_rules = all_profs.get(earlier_profile, {})

    sources_rows = [
        {
            "priority": "1 (Highest)",
            "layer": "Project RECODE_BY_QUESTION",
            "location": "src/0.setup/0_1.3recode_options.py",
            "active": bool(exact_by_question),
            "rule_count": sum(len(v or {}) for v in (exact_by_question or {}).values()),
            "notes": "单项目按题精确替换（--template 自动继承）",
        },
        {
            "priority": "2",
            "layer": "Project RECODE_MAP_FILE",
            "location": str(recode_map_label or "(not set)"),
            "active": bool(proj_map_rows),
            "rule_count": len(proj_map_rows),
            "notes": "单项目 Excel/CSV 补丁表（如 data/recode_patch.xlsx）",
        },
        {
            "priority": "3",
            "layer": "Institutional local_overrides/recode_map",
            "location": str(local_recode_map_label or "(not present)"),
            "active": bool(inst_map_rows),
            "rule_count": len(inst_map_rows),
            "notes": "机构持久化映射表（gitignored，对本机全部新旧项目自动生效）",
        },
        {
            "priority": "4a",
            "layer": "Project RECODE (regex)",
            "location": "src/0.setup/0_1.3recode_options.py",
            "active": bool(overrides),
            "rule_count": len(overrides),
            "notes": "单项目正则覆写（--template 自动继承）",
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
            "notes": f"机构私有正则库（含 {len(local_profiles)} 个私有 profile）",
        },
        {
            "priority": "4d",
            "layer": f"RECODE_PROFILE ({earlier_profile or 'None'})",
            "location": "helperfunction / local_overrides",
            "active": bool(use_defaults and earlier_profile),
            "rule_count": len(profile_rules) if use_defaults else 0,
            "notes": "可选历史问卷预设规则集",
        },
    ]
    sources_df = pd.DataFrame(sources_rows)

    detail_list = []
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


def run_recode_value(p):
    """由项目 src/1.split_raw/1.3recode_value.py 调用。p 为本次项目状态。
    自动输出：
    - data/1.3_0recode_prep.xlsx（含 Column_Recode_Audit、Active_Rule_Sources、Active_Rules_Detail）
    - 如检测到残缺二元重编码或疑似未合并量表，自动生成 data/1.3_0ai_recode_prompt.txt
    - data/1.3recode_value.csv
    """
    map_file = getattr(p, "RECODE_MAP_FILE", None)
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
    if n_err or n_warn:
        prompt_txt = build_ai_recode_prompt(audit_df)
        (p.PROJECT / "data" / "1.3_0ai_recode_prompt.txt").write_text(prompt_txt, encoding="utf-8")
        print(
            f" [Recode 审计: {n_err} ERROR / {n_warn} WARN -> 详见 data/1.3_0recode_prep.xlsx 与 data/1.3_0ai_recode_prompt.txt]",
            end="",
            flush=True,
        )

    p.df = p.record("1.3recode_value.csv", recoded)
