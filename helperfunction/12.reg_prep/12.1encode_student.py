"""第 12.1 步：生成学生级（每人一行）的数值化宽表与编码审计表。

设计原则：
1. 默认从 1.2quan.csv（重编码折叠前）读取，完整保留 4/5/6 级李克特量表方差，
   并复用 1.4/1.5/3.0_3 的题干清洗与 ID 去重规则，同时把 3.0_3SETUP.csv 中的名册/派生列合并回来。
   （若项目中无 1.2quan.csv 或设置 REG_USE_RAW_LIKERT=False，则直接读取 3.0_3SETUP.csv。）
2. 多选题（MULTI）自动汇总为可解释的计数特征 multi_cnt_<题名>（如参加社团数、使用校园服务数），
   避免把几十个稀疏 0/1 哑变量直接塞进相关性矩阵或 PCA 扭曲结构。
3. 所有编码映射、反向计分、缺失率与丢弃原因全部写入 data/12.1encoding_audit.csv，透明可核查。
"""
import re
import numpy as np
import pandas as pd

# 明确视为缺失（不计分）的无实质作答文案
MISSING_TOKENS = {
    "", "nan", "na", "n/a", "n/a, do not use", "not applicable", "does not apply",
    "unsure", "not sure", "don't know", "do not know", "prefer not to say",
    "prefer not to say.", "prefer not to answer", "decline to state",
    "<strong>not applicable</strong>", "other specify if you choose",
}

# 常见高校调研有序量表字典（值越大表示越积极 / 频率越高 / 程度越强）
# 按量表族分组，避免不同量表数字冲突
ORDINAL_FAMILIES = [
    # 满意度（5–6 级 / 4 级）
    {
        "extremely dissatisfied": 1, "very dissatisfied": 1, "dissatisfied": 2,
        "somewhat dissatisfied": 2, "neutral": 3, "neither satisfied nor dissatisfied": 3,
        "somewhat satisfied": 4, "satisfied": 4, "very satisfied": 5, "extremely satisfied": 5,
    },
    # 同意度（4–6 级）
    {
        "strongly disagree": 1, "disagree": 2, "somewhat disagree": 2,
        "neutral": 3, "neither agree nor disagree": 3,
        "somewhat agree": 4, "agree": 4, "strongly agree": 5, "highly agree": 5,
    },
    # 重要性（4–5 级）
    {
        "not at all important": 1, "extremely unimportant": 1, "not important": 1, "unimportant": 2,
        "slightly important": 2, "moderately important": 3, "somewhat important": 3,
        "important": 4, "very important": 4, "extremely important": 5,
    },
    # 质量评价（4 级）
    {"poor": 1, "fair": 2, "good": 3, "very good": 4, "excellent": 4},
    # 程度 / 投入度（4 级）
    {"not at all": 1, "very little": 1, "a little": 2, "some": 2, "quite a bit": 3, "very much": 4, "a great deal": 4},
    # 可能性 / 意愿（4–5 级）
    {
        "definitely not": 1, "not at all likely": 1, "very unlikely": 1, "unlikely": 2, "probably not": 2,
        "neutral": 3, "possibly": 3, "somewhat likely": 4, "probably": 4, "likely": 4,
        "very likely": 5, "most likely": 5, "definitely": 5, "yes, definitely": 5,
    },
    # 频率（常见 5 级 / 4 级）
    {
        "never": 1, "never true": 1, "rarely or never": 1, "rarely": 2,
        "once per year": 2, "once per semester": 2, "once per month": 3, "monthly": 3,
        "sometimes": 3, "sometimes true": 3, "multiple times per month": 4,
        "a few times per week": 4, "weekly": 4, "often": 4, "often true": 4,
        "at least once per week": 4, "at least once per day": 5, "daily": 5, "always": 5,
    },
    # 清晰度
    {"not clear to understand": 1, "not clear": 1, "somewhat clear": 2, "clear to understand": 3, "very clear to understand": 4},
    # 舒适度
    {"very uncomfortable": 1, "uncomfortable": 2, "neutral": 3, "comfortable": 4, "very comfortable": 5},
    # 信心 / 确定性
    {"not at all confident": 1, "not very confident": 2, "somewhat confident": 3, "very confident": 4},
    {"not sure at all": 1, "still exploring": 2, "somewhat certain": 3, "very certain": 4},
    # 期望比较
    {
        "much worse than i expected": 1, "worse than i expected": 2, "below expectations": 2,
        "about what i expected": 3, "met expectations": 3,
        "better than i expected": 4, "above expectations": 4, "much better than i expected": 5,
    },
    # 担忧程度（数值越高 = 越担忧，可按需加入 REG_REVERSE_ITEMS）
    {
        "not concerned at all": 1, "no concern at all": 1, "not concerned": 1, "a small concern": 2,
        "slight concerned": 2, "somewhat concerned": 2, "a moderate concern": 3,
        "very concerned": 4, "a big concern": 4, "concerned": 4, "extremely concerned": 5, "a very big concern": 5,
    },
    # 食品安全（越高越安全）
    {"very low security": 1, "low security": 2, "marginal security": 3, "high security": 4},
    # 相对趋势
    {"get worse": 1, "stay the same": 2, "improve": 3},
    # 相对吸引力 / 影响力
    {"not influential": 1, "somewhat influential": 2, "very influential": 3},
    {"less appealing": 1, "no change": 2, "somewhat more appealing": 3, "much more appealing": 4},
    # 二分类（是 / 否）
    {"no": 0, "n": 0, "false": 0, "yes": 1, "y": 1, "true": 1},
]


def _clean_text_token(val):
    from helperfunction import clean_cell_html, is_auto_na_value

    s = clean_cell_html(val)
    if s is None:
        return None
    if s.lower() in MISSING_TOKENS or is_auto_na_value(s):
        return None
    return s


def _encode_series(series, col_name, custom_map=None, numeric_cols=()):
    """尝试将一列问卷作答编码为浮点数值；返回 (Series, method_str, mapping_note, scale_bounds)。"""
    cleaned = series.map(_clean_text_token)
    non_null = cleaned.dropna()
    if non_null.empty:
        return pd.Series(np.nan, index=series.index, dtype=float), "empty", "all missing", None

    # 1) 项目自定义精确映射优先（支持 {col: {...}} 或全局 {...}）
    col_map = None
    if isinstance(custom_map, dict):
        if col_name in custom_map and isinstance(custom_map[col_name], dict):
            col_map = {str(k).strip().lower(): v for k, v in custom_map[col_name].items()}
        elif custom_map and not any(isinstance(v, dict) for v in custom_map.values()):
            col_map = {str(k).strip().lower(): v for k, v in custom_map.items()}

    if col_map:
        lower_s = cleaned.map(lambda x: x.lower() if isinstance(x, str) else x)
        if non_null.str.lower().isin(col_map).mean() >= 0.85:
            encoded = lower_s.map(col_map).astype(float)
            vals = [v for v in col_map.values() if pd.notna(v)]
            bounds = (float(min(vals)), float(max(vals))) if vals else None
            return encoded, "custom_map", f"custom({len(col_map)} levels)", bounds

    # 2) 纯数值列或可解析数值文本（含 "4 - Agree" 前导数字）
    if col_name in numeric_cols:
        encoded = pd.to_numeric(cleaned, errors="coerce").astype(float)
        return encoded, "numeric", "declared NUMERIC", None

    direct_num = pd.to_numeric(non_null, errors="coerce")
    if direct_num.notna().mean() >= 0.90:
        encoded = pd.to_numeric(cleaned, errors="coerce").astype(float)
        lo, hi = float(encoded.min()), float(encoded.max())
        return encoded, "numeric_auto", f"numeric [{lo:g}, {hi:g}]", (lo, hi)

    # 检查形如 "1 - Strongly Disagree", "5: Very Satisfied" 的前导数字量表
    leading = non_null.str.extract(r"^(\d+(?:\.\d+)?)\s*[-:.–]\s*\S", expand=False)
    if leading.notna().mean() >= 0.90:
        extracted = cleaned.str.extract(r"^(\d+(?:\.\d+)?)\s*[-:.–]\s*\S", expand=False)
        encoded = pd.to_numeric(extracted, errors="coerce").astype(float)
        lo, hi = float(encoded.min()), float(encoded.max())
        return encoded, "ordinal_leading_num", f"leading number [{lo:g}, {hi:g}]", (lo, hi)

    # 3) 匹配内置有序量表族
    uniq_lower = set(non_null.str.lower().unique())
    best_family = None
    best_cov = 0.0
    for fam in ORDINAL_FAMILIES:
        cov = non_null.str.lower().isin(fam).mean()
        if cov > best_cov:
            best_cov = cov
            best_family = fam
    if best_family is not None and best_cov >= 0.85:
        lower_s = cleaned.map(lambda x: x.lower() if isinstance(x, str) else x)
        encoded = lower_s.map(best_family).astype(float)
        # 压缩为连续整数或保留原始相对顺序，记录观察到的范围
        matched_vals = sorted({best_family[u] for u in uniq_lower if u in best_family})
        bounds = (float(min(matched_vals)), float(max(matched_vals))) if matched_vals else None
        note = ", ".join(f"{u}={best_family[u]}" for u in sorted(uniq_lower) if u in best_family)[:140]
        return encoded, "ordinal_builtin", note, bounds

    return pd.Series(np.nan, index=series.index, dtype=float), "unmapped_nominal", f"nominal({len(uniq_lower)} levels)", None


def _safe_feature_name(prefix, text):
    slug = re.sub(r"[^0-9A-Za-z]+", "_", str(text)).strip("_").lower()
    slug = re.sub(r"_+", "_", slug)[:45]
    return f"{prefix}_{slug}" if slug else f"{prefix}_item"


def load_student_base(p, use_raw_likert=True):
    """读取去重后的学生级底表。优先保留未折叠的原始李克特量表，并补回名册与派生字段。"""
    dedup_path = p.PROJECT / "data" / "3.0_3SETUP.csv"
    raw_quan_path = p.PROJECT / "data" / "1.2quan.csv"

    dedup_df = p.read("3.0_3SETUP.csv", preserve_answers=True) if dedup_path.is_file() else None

    if use_raw_likert and raw_quan_path.is_file():
        from helperfunction import clean_colname_pattern, clarify_q, dedup_respondents
        raw_df = p.read("1.2quan.csv", preserve_answers=True)
        protect = list(dict.fromkeys(c for c in [p.ID, p.SURVEY_KEY, *p.PROTECTED, *p.NUMERIC] if c))
        raw_df = clean_colname_pattern(raw_df, p.COLUMN_RENAME, protect)
        raw_df = clarify_q(raw_df, p.LOGIC_PATTERNS)
        raw_df = dedup_respondents(raw_df, p.ID, p.DEDUP_KEEP)
        raw_df[p.ID] = raw_df[p.ID].astype("string").str.strip()

        if dedup_df is not None:
            dedup_df[p.ID] = dedup_df[p.ID].astype("string").str.strip()
            # 仅从 3.0_3SETUP.csv 补充 raw_df 中没有的新增列（如 demo_*、派生变量等）
            extra_cols = [c for c in dedup_df.columns if c not in raw_df.columns]
            if extra_cols:
                raw_df = raw_df.merge(
                    dedup_df[[p.ID, *extra_cols]].drop_duplicates(subset=p.ID),
                    on=p.ID,
                    how="left",
                    validate="one_to_one",
                )
        return raw_df, "1.2quan (pre-recode Likert preserved)"

    if dedup_df is not None:
        dedup_df[p.ID] = dedup_df[p.ID].astype("string").str.strip()
        return dedup_df, "3.0_3SETUP (post-recode)"

    raise FileNotFoundError(
        "Neither data/3.0_3SETUP.csv nor data/1.2quan.csv was found. Run at least through Stage 3 first (`survey run --through 3`)."
    )


def encode_student_responses(
    df,
    id_col,
    year,
    survey_key=None,
    extra_keys=(),
    multi=None,
    numeric=(),
    skip_cols=(),
    include_demo=False,
    scale_map=None,
    reverse_items=(),
    include_cols=(),
    exclude_cols=(),
    min_nonnull_ratio=0.30,
):
    """将去重学生级问卷转为可做相关性/PCA/回归合成的数值宽表与编码审计表。"""
    multi = multi or {}
    multi_option_cols = {c for cols in multi.values() for c in cols}
    key_cols = list(dict.fromkeys(c for c in [id_col, survey_key, *extra_keys] if c and c in df.columns))
    demo_cols = [c for c in df.columns if c.startswith("demo_") and c not in key_cols]

    base = pd.DataFrame(index=df.index)
    for k in key_cols:
        base[k] = df[k].astype("string").str.strip()
    base["survey_year"] = int(year)

    # 识别候选问卷题项（排除键列、demo_*、跳过元数据与多选原始子列）
    excluded_meta = set(key_cols) | set(demo_cols) | set(skip_cols) | set(exclude_cols)
    candidate_cols = [c for c in df.columns if c not in excluded_meta and c not in multi_option_cols]
    if include_cols:
        candidate_cols = [c for c in include_cols if c in df.columns and c not in key_cols]

    # 计算学生级问卷参与度特征（在过滤低方差列前统计，真实反映完成度）
    engagement_cols = [c for c in df.columns if c not in set(key_cols) | set(demo_cols) | set(skip_cols)]
    if engagement_cols:
        nonempty = df[engagement_cols].apply(lambda col: col.map(_clean_text_token).notna())
        base["survey_answered_n"] = nonempty.sum(axis=1).astype(int)
        base["survey_completion_rate"] = (base["survey_answered_n"] / len(engagement_cols)).round(4)
    else:
        base["survey_answered_n"] = 0
        base["survey_completion_rate"] = np.nan

    # 多选题汇总为可解释计数（如参与社团数 / 使用服务数）
    multi_count_cols = []
    audit_rows = []
    for q_name, opt_cols in multi.items():
        present_opts = [c for c in opt_cols if c in df.columns]
        if not present_opts:
            continue
        feat_name = _safe_feature_name("multi_cnt", q_name)
        # 仅在学生至少作答/选中，或者对全部学生计勾选数（若全空则记 0 还是 NaN？按行至少有作答其余视为 0；整份问卷有效回答者未勾选记 0）
        selected = df[present_opts].apply(
            lambda col: col.map(
                lambda v: False if _clean_text_token(v) is None else str(v).strip().lower() not in {"no", "n", "0", "false"}
            )
        )
        base[feat_name] = selected.sum(axis=1).astype(float)
        multi_count_cols.append(feat_name)
        audit_rows.append({
            "column": feat_name,
            "source_column": ", ".join(present_opts),
            "role": "multi_count",
            "encoding_method": "multi_select_count",
            "reverse_coded": False,
            "non_null_n": int(base[feat_name].notna().sum()),
            "non_null_pct": round(float(base[feat_name].notna().mean()) * 100, 1),
            "mean": round(float(base[feat_name].mean()), 3),
            "sd": round(float(base[feat_name].std(ddof=1)), 3) if len(base) > 1 else np.nan,
            "status": "kept_summary",
            "note": f"count of selected options across {len(present_opts)} items in {q_name}",
        })

    # 逐列编码常规单选 / 量表 / 数值题
    encoded_item_cols = []
    reverse_set = set(reverse_items or ())
    for col in candidate_cols:
        series, method, note, bounds = _encode_series(df[col], col, scale_map, numeric)
        non_null_n = int(series.notna().sum())
        non_null_ratio = non_null_n / len(df) if len(df) else 0.0
        uniq_n = int(series.nunique(dropna=True))

        is_reversed = False
        if col in reverse_set and non_null_n > 0:
            lo, hi = bounds if bounds is not None else (float(series.min()), float(series.max()))
            series = (lo + hi) - series
            is_reversed = True
            note = f"[REVERSED {lo:g}..{hi:g}] " + note

        status = "kept_for_reduction"
        if method in {"empty", "unmapped_nominal"}:
            status = f"dropped:{method}"
        elif non_null_ratio < min_nonnull_ratio:
            status = f"dropped:low_response(<{min_nonnull_ratio:.0%})"
        elif uniq_n <= 1:
            status = "dropped:zero_variance"

        audit_rows.append({
            "column": col,
            "source_column": col,
            "role": "numeric" if col in numeric else "item",
            "encoding_method": method,
            "reverse_coded": is_reversed,
            "non_null_n": non_null_n,
            "non_null_pct": round(non_null_ratio * 100, 1),
            "mean": round(float(series.mean()), 3) if non_null_n else np.nan,
            "sd": round(float(series.std(ddof=1)), 3) if non_null_n > 1 else np.nan,
            "status": status,
            "note": note,
        })

        if status == "kept_for_reduction":
            base[col] = series
            encoded_item_cols.append(col)

    if include_demo and demo_cols:
        for dc in demo_cols:
            base[dc] = df[dc]

    audit_df = pd.DataFrame(audit_rows)
    meta = {
        "key_cols": key_cols,
        "engagement_cols": ["survey_year", "survey_answered_n", "survey_completion_rate"],
        "multi_count_cols": multi_count_cols,
        "encoded_item_cols": encoded_item_cols,
        "demo_cols": demo_cols if include_demo else [],
    }
    return base, audit_df, meta


def run_encode_student(p):
    """由第 12 步管线调用：生成学生级数值化宽表 data/12.1student_encoded.csv 与编码审计表。"""
    use_raw = getattr(p, "REG_USE_RAW_LIKERT", True)
    student_df, source_label = load_student_base(p, use_raw_likert=use_raw)

    skip = list(dict.fromkeys(c for c in [*getattr(p, "SKIP_QUESTIONS", []), *getattr(p, "PROTECTED", [])] if c))
    encoded_df, audit_df, meta = encode_student_responses(
        student_df,
        id_col=p.ID,
        year=p.YEAR,
        survey_key=getattr(p, "SURVEY_KEY", None),
        extra_keys=getattr(p, "REG_EXTRA_KEYS", ()),
        multi=getattr(p, "MULTI", {}),
        numeric=getattr(p, "NUMERIC", ()),
        skip_cols=skip,
        include_demo=getattr(p, "REG_INCLUDE_DEMO", False),
        scale_map=getattr(p, "REG_SCALE_MAP", {}),
        reverse_items=getattr(p, "REG_REVERSE_ITEMS", ()),
        include_cols=getattr(p, "REG_INCLUDE_COLS", ()),
        exclude_cols=getattr(p, "REG_EXCLUDE_COLS", ()),
        min_nonnull_ratio=getattr(p, "REG_MIN_NONNULL_RATIO", 0.30),
    )
    meta["source_label"] = source_label
    p.reg_encoded = p.record("12.1student_encoded.csv", encoded_df)
    p.reg_audit = p.record("12.1encoding_audit.csv", audit_df)
    p.reg_meta = meta
