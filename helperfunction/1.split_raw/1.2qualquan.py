import re
import pandas as pd
from helperfunction import MAX_ANSWER_LENGTH, QUAL_MAX_FIXED_OPTIONS

# 1) 题干开头命中即判为开放题（保留向后兼容）
QUAL_PATTERNS = (
    "^Comments",
    "^Comment or Example",
    "^What, if any,",
    "^In what situations",
    "^Please type",
    "^Feedback",
    r"(?i)^Other\s*-\s*Write\s*In",
)

# 2) 题干任意位置命中自由填写/自述语气（即便只有 1–5 人作答也能精准识别）
QUAL_CONTAINS_PATTERNS = (
    r"\(\s*(?:please\s*)?specify\s*\)",
    r"\bplease\s+(?:specify|explain|describe|elaborate|share|list|comment|tell\s+us|provide\s+(?:details|examples|comments))\b",
    r"(?:prefer\s+to\s+)?self[\s-]*describe",
    r"other\s*[-–—:(]\s*(?:write[\s-]*in|please\s*specify|specify)",
    r"\bwrite[\s-]*in\b",
    r"\b(?:additional|other|general|final)\s+comments?\b",
    r"\banything\s+else\b",
    r"\bwhy\s+or\s+why\s+not\b",
    r"(?:请说明|请具体说明|请注明|请填写|补充说明|其他[（(]请)",
)

_ALWAYS_WRITEIN_RE = re.compile(
    r"::|\bwrite[\s-]*in\b|\bplease\s+specify\b|\(\s*(?:please\s*)?specify\s*\)|请(?:具体)?说明|请注明",
    re.IGNORECASE,
)


def _is_pure_checkbox_column(col: str, non_null: pd.Series) -> bool:
    """判断单冒号列是否仅为固定勾选框（所有非空值完全等于冒号前选项文本或 Yes/No），避免误把勾选率列移入 qual。"""
    if non_null.empty or _ALWAYS_WRITEIN_RE.search(col):
        return False
    uniq = non_null.unique().tolist()
    if len(uniq) > 2:
        return False
    low_set = {str(v).strip().lower() for v in uniq}
    if low_set <= {"yes", "no", "y", "n", "true", "false"}:
        return True
    if len(uniq) == 1 and ":" in col:
        from helperfunction import split_option_question
        split_res = split_option_question(col)
        prefix = (split_res[0] if split_res else col.split(":", 1)[0]).strip().lower()
        if str(uniq[0]).strip().lower() == prefix:
            return True
    return False


def classify_qual_column(
    col: str,
    series: pd.Series,
    forced=(),
    protected=(),
    patterns=(),
    max_length=MAX_ANSWER_LENGTH,
    max_fixed_options=QUAL_MAX_FIXED_OPTIONS,
) -> tuple[bool, str, dict]:
    """综合判断单列应归入开放题（qual）还是定量题（quan），返回 (is_qual, reason, stats)。

    判定层级：
    1. protected / QUANT_COLUMNS：强制留在 quan；
    2. forced (QUAL_COLUMNS)：强制归入 qual；
    3. 题干语气与平台特征（QUAL_PATTERNS + QUAL_CONTAINS_PATTERNS + Alchemer 双冒号 `::` 自述/填写列）：
       即便回答人数很少（<10），也能准确识别 `Please specify` / `self-describe` / `Write In` 等自由填写列；
       （若无 `::`/`Write In` 且所有值仅为固定勾选标签，则自动保留为定量勾选列）；
    4. 长文本规则：存在超过 max_length（默认 100）字符的回答；
    5. 任意自由文本分布规则（排除纯数值列）：
       - 不同取值超过 max_fixed_options（默认 10 个）且非固定重复下拉选项（唯一率 >= 35% 或平均词数 >= 4 或平均字符 >= 30）；
       - 或小样本多词句（>=2 人作答、唯一率 >= 80%，且平均词数 >= 4.5 或最长回答 >= 50 字符）。
    """
    s = series.dropna().astype("string").str.strip()
    s = s[s.ne("")]
    non_null_n = int(len(s))
    unique_n = int(s.nunique()) if non_null_n else 0
    unique_ratio = round(unique_n / non_null_n, 3) if non_null_n else 0.0
    max_len = int(s.str.len().max()) if non_null_n else 0
    avg_len = round(float(s.str.len().mean()), 1) if non_null_n else 0.0
    avg_words = round(float(s.str.split().str.len().mean()), 2) if non_null_n else 0.0
    samples = " | ".join(s.unique()[:3].tolist())[:100]
    stats = {
        "non_null_n": non_null_n,
        "unique_n": unique_n,
        "unique_ratio": unique_ratio,
        "avg_words": avg_words,
        "avg_len": avg_len,
        "max_len": max_len,
        "sample_values": samples,
    }

    if col in protected:
        return False, "protected_or_quant", stats
    if col in forced:
        return True, "forced:QUAL_COLUMNS", stats

    # 规则 3A：前缀正则（内置 + 项目自定义 QUAL_PATTERNS）
    starts = (*QUAL_PATTERNS, *patterns)
    for expr in starts:
        if re.match(expr, col):
            return True, f"header_prefix:{expr}", stats

    # 规则 3B：题干/选项含自由填写/自述语气、Please specify 或 Alchemer 双冒号 write-in
    if "::" in col:
        return True, "header_writein:double_colon(::)", stats
    for expr in QUAL_CONTAINS_PATTERNS:
        if re.search(expr, col, flags=re.IGNORECASE):
            if _is_pure_checkbox_column(col, s):
                return False, "quan_checkbox_exempt", stats
            return True, f"header_phrase:{expr}", stats
    # 若单选项勾选列的唯一非空值本身含 "please specify"（如 "Other (please specify)"），同样归入 qual
    if unique_n == 1 and _ALWAYS_WRITEIN_RE.search(str(s.iloc[0])):
        return True, "option_value:please_specify", stats

    if non_null_n == 0:
        return False, "empty_quan", stats

    # 规则 4：超长文本
    if max_len > max_length:
        return True, f"value_long_text(max_len={max_len}>{max_length})", stats

    # 排除纯数值列（连续数值题应留给 3.0numeric_candidates / NUMERIC，不当开放题）
    is_numeric = pd.to_numeric(s, errors="coerce").notna().mean() >= 0.85
    if is_numeric:
        return False, "numeric_kept_in_quan", stats

    # 规则 5A：非数值列且不同取值超过 max_fixed_options（默认 10），呈现任意自由填写特征
    if unique_n > max_fixed_options and (unique_ratio >= 0.35 or avg_words >= 4.0 or avg_len >= 30.0):
        return True, f"value_free_text(unique={unique_n}>{max_fixed_options}, ratio={unique_ratio:.0%})", stats

    # 规则 5B：小样本自由填写句（作答人少于 10 但几乎每人一句多词文本）
    if non_null_n >= 2 and unique_ratio >= 0.80 and (avg_words >= 4.5 or max_len >= 50):
        return True, f"value_small_n_sentences(n={non_null_n}, avg_words={avg_words}, max_len={max_len})", stats

    return False, "closed_option_quan", stats


def diagnose_qualquan(
    df,
    forced=(),
    protected=(),
    patterns=(),
    max_length=MAX_ANSWER_LENGTH,
    max_fixed_options=QUAL_MAX_FIXED_OPTIONS,
):
    """生成 data/1.2_0qualquan_prep.xlsx 核查表，透明展示每列归入 qual / quan 的依据与覆盖建议。"""
    rows = []
    for idx, col in enumerate(df.columns, start=1):
        is_qual, reason, stats = classify_qual_column(
            col,
            df[col],
            forced=forced,
            protected=protected,
            patterns=patterns,
            max_length=max_length,
            max_fixed_options=max_fixed_options,
        )
        decision = "qual" if is_qual else ("protected" if reason == "protected_or_quant" else "quan")
        flag = "OK"
        suggestion = ""
        sev = 2
        if is_qual and not reason.startswith("forced:"):
            flag = "INFO: AUTO_QUAL"
            suggestion = f"Auto-routed to data/1.2qual.csv (reason: {reason}). If this is a closed-ended item: Step 1 [EDIT]: src/0.setup/0_1.2name_qual.py -> add {col!r} to QUANT_COLUMNS. Step 2 [RERUN]: survey run --through 1."
            sev = 1
        elif not is_qual and reason == "closed_option_quan" and stats["unique_n"] > max_fixed_options:
            flag = "WARN: HIGH_CARDINALITY_QUAN"
            suggestion = (
                f"Step 1 [OPEN]: data/1.2_0qualquan_prep.xlsx ({stats['unique_n']} unique values, {stats['unique_ratio']:.0%} unique ratio; kept in quant). "
                f"Step 2 [EDIT]: If free-text, open src/0.setup/0_1.2name_qual.py -> add {col!r} to QUAL_COLUMNS. "
                "Step 3 [RERUN]: survey run --through 1."
            )
            sev = 0
        rows.append({
            "col_index": idx,
            "column": col,
            "decision": decision,
            "reason": reason,
            **stats,
            "flag": flag,
            "suggestion": suggestion,
            "_sev": sev,
        })
    from helperfunction import annotate_prep_impacts
    if not rows:
        return pd.DataFrame(columns=["col_index", "column", "decision", "reason", "flag", "suggestion", "impact_if_ignored", "impact_if_fixed"])
    return annotate_prep_impacts(
        pd.DataFrame(rows).sort_values(["_sev", "decision", "col_index"], kind="stable").drop(columns="_sev"),
        "1.2_0qualquan_prep.xlsx",
    )


def split_qualquan(
    df,
    forced=(),
    protected=(),
    patterns=(),
    max_length=MAX_ANSWER_LENGTH,
    max_fixed_options=QUAL_MAX_FIXED_OPTIONS,
):
    """
    输入问卷表、指定开放题、必须保留的定量列、额外题干正则、最大字符长度及固定选项数上限。
    结合题干自由填写语气（Please specify / self-describe / Write In / ::）与取值分布特征自动拆分 (qual, quan)。
    qual 各列独立上移，仅供阅读评论，不能按行与问卷重新合并。

    调用位置：template_alchemer/src/1.split_raw/1.2qualquan.py。
    """
    missing = set(forced) - set(df)
    if missing or set(forced).intersection(protected):
        raise ValueError(f"Check QUAL_COLUMNS vs. protected/QUANT_COLUMNS config (missing or overlapping): {missing or set(forced).intersection(protected)}")
    columns = []
    for col in df:
        is_qual, _, _ = classify_qual_column(
            col,
            df[col],
            forced=forced,
            protected=protected,
            patterns=patterns,
            max_length=max_length,
            max_fixed_options=max_fixed_options,
        )
        if is_qual:
            columns.append(col)
    qual = pd.DataFrame({c: df[c].dropna().loc[lambda s: s.ne("")].reset_index(drop=True) for c in columns})
    return qual, df.drop(columns=columns).copy()


def run_split_qualquan(p):
    """由项目 src/1.split_raw/1.2qualquan.py 调用。p 为本次项目状态。"""
    from helperfunction import raw_protected_columns
    p.protect = list(dict.fromkeys(c for c in [p.ID, p.SURVEY_KEY, *p.PROTECTED, *p.NUMERIC] if c))
    p.protect.extend(raw_protected_columns(p.df, p.protect, p.COLUMN_RENAME))
    max_fixed = getattr(p, "QUAL_MAX_FIXED_OPTIONS", QUAL_MAX_FIXED_OPTIONS)
    protected_all = [*p.protect, *p.QUANT_COLUMNS]

    diag = diagnose_qualquan(p.df, p.QUAL_COLUMNS, protected_all, p.QUAL_PATTERNS, p.MAX_ANSWER_LENGTH, max_fixed)
    p.record("1.2_0qualquan_prep.xlsx", diag)

    qual, p.df = split_qualquan(p.df, p.QUAL_COLUMNS, protected_all, p.QUAL_PATTERNS, p.MAX_ANSWER_LENGTH, max_fixed)
    p.record("1.2qual.csv", qual)
    p.record("1.2quan.csv", p.df)
    from helperfunction import numeric_candidates
    p.record("3.0numeric_candidates.csv", numeric_candidates(p.df, p.protect))

    if hasattr(p, "add_note"):
        auto_qual = diag.loc[diag["flag"].eq("INFO: AUTO_QUAL"), "column"].tolist()
        if auto_qual:
            preview = ", ".join(repr(c) for c in auto_qual[:4]) + (f" ({len(auto_qual)} total)" if len(auto_qual) > 4 else "")
            p.add_note(
                "1.2",
                "Open-Ended / Please-Specify Auto-Routing",
                f"Auto-routed {len(auto_qual)} column(s) to data/1.2qual.csv ({preview}); {p.df.shape[1]} quantitative columns remaining",
                review_file="data/1.2_0qualquan_prep.xlsx",
                edit_where="src/0.setup/0_1.2name_qual.py (QUANT_COLUMNS / QUAL_COLUMNS)",
            )
