from difflib import get_close_matches
import re
import pandas as pd
from helperfunction import (
    AUTO_SUGGEST_GROUP_COLUMNS,
    GROUP_COL_CANDIDATE_PATTERNS,
    MASK_N,
)

_ATTITUDE_ONLY_VALUES = {
    "agree",
    "disagree",
    "satisfied",
    "dissatisfied",
    "above expectations",
    "below expectations",
    "concerned",
    "not concerned",
    "interested",
    "not interested",
    "comfortable",
    "not comfortable",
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


def _norm_demo_name(name: str) -> str:
    s = str(name).strip()
    if s.casefold().startswith("demo_"):
        s = s[5:]
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "_", s.casefold()).strip("_")


def _is_checkbox_like(col: str, non_null: pd.Series) -> bool:
    if non_null.empty or ":" not in str(col):
        return False
    uniq = non_null.unique().tolist()
    if len(uniq) == 1:
        return True
    low = {str(v).strip().casefold() for v in uniq}
    if len(low) == 2 and ("no" in low or "unchecked" in low):
        left = str(col).split(":", 1)[0].strip().casefold()
        if left in low or "yes" in low:
            return True
    return False


def suggest_crosstab_groups(
    df: pd.DataFrame,
    id_col: str = "ppid",
    survey_key: str | None = None,
    skip=(),
    configured=(),
    min_n: int = MASK_N,
    patterns=GROUP_COL_CANDIDATE_PATTERNS,
) -> pd.DataFrame:
    """扫描 Step 1.5 + 名册合并后的问卷列，动态识别适合作为 GROUP_COLUMNS 交叉对比的问卷内背景/切面题。

    判定逻辑（兼顾精准与零误报）：
    1. 语义命中 GROUP_COL_CANDIDATE_PATTERNS（Tier 1 人口/身份/学籍，Tier 2 场景切面）；
    2. 分布过滤：排除多选勾选列、纯态度二元量表（Agree/Disagree、Satisfied/Dissatisfied 等）与连续数值列；
       要求类别数 2–8 且至少有 2 个亚组人数 >= min_n（默认 MASK_N=5）；
    3. 自动与 Step 2.1 名册已并入的 demo_* 列去重，避免重复建同名分组并提示是否加入 SKIP_QUESTIONS；
    4. 同时标出全表仅 1 个取值的常量列，提示按需加入 SKIP_QUESTIONS。
    """
    skip_set = {str(c) for c in (skip or ()) if c}
    configured_set = {str(c) for c in (configured or ()) if c}
    excluded_meta = {str(c) for c in (id_col, survey_key) if c}

    existing_demo_map: dict[str, str] = {}
    for c in df.columns:
        if str(c).startswith("demo_"):
            existing_demo_map[_norm_demo_name(c)] = str(c)

    rows = []

    # 先校验显式配置的 GROUP_COLUMNS 是否存在或与已有 demo_ 冲突（置顶标为 ERROR，确保报错前已写入 2.3_0crosstab_gp_prep.xlsx）
    col_list = [str(c) for c in df.columns]
    col_set = set(col_list)
    for cfg_col in configured or ():
        cfg_s = str(cfg_col)
        if cfg_s not in col_set:
            near = get_close_matches(cfg_s, [c for c in col_list if not c.startswith("demo_")], n=3, cutoff=0.45)
            rows.append({
                "column": cfg_s,
                "suggested_group_type": "configured_error",
                "confidence": "error",
                "n_subgroups": 0,
                "valid_subgroups_ge_mask_n": 0,
                "sample_counts": "",
                "covered_by_roster": "",
                "recommended_for_auto": False,
                "flag": "ERROR: MISSING_GROUP_COLUMN",
                "suggestion": (
                    f"Step 1 [OPEN]: data/1.5clear_q.csv to verify exact cleaned column name (closest: {near or col_list[:5]}). "
                    f"Step 2 [EDIT]: src/0.setup/0_2population.py -> update {cfg_s!r} in GROUP_COLUMNS. Step 3 [RERUN]: survey run --through 3."
                ),
                "_sev": -1,
            })
        elif f"demo_{cfg_s}" in col_set:
            rows.append({
                "column": cfg_s,
                "suggested_group_type": "configured_error",
                "confidence": "error",
                "n_subgroups": 0,
                "valid_subgroups_ge_mask_n": 0,
                "sample_counts": "",
                "covered_by_roster": f"demo_{cfg_s}",
                "recommended_for_auto": False,
                "flag": "ERROR: DUPLICATE_DEMO_COLUMN",
                "suggestion": (
                    f"Step 1 [OPEN]: data/2.3_0crosstab_gp_prep.xlsx (roster already provides demo_{cfg_s}). Step 2 [EDIT]: src/0.setup/0_2population.py -> remove {cfg_s!r} from GROUP_COLUMNS. Step 3 [RERUN]: survey run --through 3."
                ),
                "_sev": -1,
            })

    for col in df.columns:
        col_s = str(col)
        if col_s.startswith("demo_") or col_s in excluded_meta:
            continue

        s = df[col].dropna().astype("string").str.strip()
        s = s[s.ne("")]
        non_null_n = int(len(s))
        vc = s.value_counts()
        unique_n = int(len(vc))
        valid_ge_min = int((vc >= min_n).sum()) if unique_n else 0
        counts_preview = ", ".join(f"{k} (n={int(v)})" for k, v in vc.head(5).items())
        if unique_n > 5:
            counts_preview += f", ...(+{unique_n - 5})"

        if col_s in skip_set:
            continue

        # 检查是否命中问卷内分组候选语义
        hit_type = ""
        hit_tier = ""
        for canonical, tier, pat in patterns:
            if re.search(pat, col_s):
                hit_type = canonical
                hit_tier = tier
                break

        is_checkbox = _is_checkbox_like(col_s, s)
        val_low_set = {str(v).strip().casefold() for v in vc.index.tolist()}
        is_attitude = bool(val_low_set) and (val_low_set <= _ATTITUDE_ONLY_VALUES)
        is_continuous_num = (
            non_null_n >= 5
            and unique_n > 6
            and pd.to_numeric(s, errors="coerce").notna().mean() >= 0.90
        )

        # 已配置在 GROUP_COLUMNS 中
        if col_s in configured_set:
            rows.append({
                "column": col_s,
                "suggested_group_type": hit_type or _norm_demo_name(col_s),
                "confidence": hit_tier or "explicit",
                "n_subgroups": unique_n,
                "valid_subgroups_ge_mask_n": valid_ge_min,
                "sample_counts": counts_preview,
                "covered_by_roster": existing_demo_map.get(hit_type, ""),
                "recommended_for_auto": False,
                "flag": "OK (configured in GROUP_COLUMNS)",
                "suggestion": "Active in GROUP_COLUMNS. To use ONLY as a group (not a standalone chart): Step 1 [EDIT]: src/0.setup/0_2population.py -> add to SKIP_QUESTIONS.",
                "_sev": 3,
            })
            continue

        # 常量列（非勾选框且全表仅 1 个取值）-> 提示 SKIP_QUESTIONS
        if unique_n == 1 and not is_checkbox and non_null_n >= 5:
            rows.append({
                "column": col_s,
                "suggested_group_type": "constant_column",
                "confidence": "info",
                "n_subgroups": unique_n,
                "valid_subgroups_ge_mask_n": valid_ge_min,
                "sample_counts": counts_preview,
                "covered_by_roster": "",
                "recommended_for_auto": False,
                "flag": "INFO: CONSTANT_SKIP_CANDIDATE",
                "suggestion": f"Constant single-value column ({counts_preview}). Optional: Step 1 [EDIT]: src/0.setup/0_2population.py -> add {col_s!r} to SKIP_QUESTIONS.",
                "_sev": 2,
            })
            continue

        if not hit_type or is_checkbox or is_attitude or is_continuous_num:
            continue
        if unique_n < 2 or unique_n > 8:
            continue

        roster_demo = existing_demo_map.get(hit_type, "") or existing_demo_map.get(_norm_demo_name(col_s), "")
        if roster_demo:
            rows.append({
                "column": col_s,
                "suggested_group_type": hit_type,
                "confidence": hit_tier,
                "n_subgroups": unique_n,
                "valid_subgroups_ge_mask_n": valid_ge_min,
                "sample_counts": counts_preview,
                "covered_by_roster": roster_demo,
                "recommended_for_auto": False,
                "flag": "INFO: COVERED_BY_ROSTER",
                "suggestion": f"Already covered by roster column {roster_demo} (auto-skipped). Optional: Step 1 [EDIT]: src/0.setup/0_2population.py -> add {col_s!r} to SKIP_QUESTIONS.",
                "_sev": 2,
            })
        elif valid_ge_min < 2:
            rows.append({
                "column": col_s,
                "suggested_group_type": hit_type,
                "confidence": hit_tier,
                "n_subgroups": unique_n,
                "valid_subgroups_ge_mask_n": valid_ge_min,
                "sample_counts": counts_preview,
                "covered_by_roster": "",
                "recommended_for_auto": False,
                "flag": "INFO: TOO_SMALL_FOR_GROUP",
                "suggestion": f"Matched {hit_type}, but fewer than 2 subgroups meet MASK_N={min_n} ({counts_preview}); skipped for grouping.",
                "_sev": 2,
            })
        elif hit_tier == "high":
            rows.append({
                "column": col_s,
                "suggested_group_type": hit_type,
                "confidence": "high",
                "n_subgroups": unique_n,
                "valid_subgroups_ge_mask_n": valid_ge_min,
                "sample_counts": counts_preview,
                "covered_by_roster": "",
                "recommended_for_auto": True,
                "flag": "SUGGEST: GROUP_COLUMN (high)",
                "suggestion": (
                    f"Step 1 [OPEN]: data/2.3_0crosstab_gp_prep.xlsx. Step 2 [EDIT]: src/0.setup/0_2population.py -> set GROUP_COLUMNS = [{col_s!r}] (or 'auto'); add to SKIP_QUESTIONS if group-only. Step 3 [RERUN]: survey run --through 3."
                ),
                "_sev": 0,
            })
        else:
            rows.append({
                "column": col_s,
                "suggested_group_type": hit_type,
                "confidence": "medium",
                "n_subgroups": unique_n,
                "valid_subgroups_ge_mask_n": valid_ge_min,
                "sample_counts": counts_preview,
                "covered_by_roster": "",
                "recommended_for_auto": False,
                "flag": "SUGGEST: GROUP_COLUMN (medium)",
                "suggestion": (
                    f"Contextual grouping candidate ({hit_type}). Optional: Step 1 [EDIT]: src/0.setup/0_2population.py -> add {col_s!r} to GROUP_COLUMNS. Step 2 [RERUN]: survey run --through 3."
                ),
                "_sev": 1,
            })

    cols = [
        "column",
        "suggested_group_type",
        "confidence",
        "n_subgroups",
        "valid_subgroups_ge_mask_n",
        "sample_counts",
        "covered_by_roster",
        "recommended_for_auto",
        "flag",
        "suggestion",
    ]
    from helperfunction import annotate_prep_impacts
    if not rows:
        return pd.DataFrame(columns=[*cols, "impact_if_ignored", "impact_if_fixed"])
    return annotate_prep_impacts(
        pd.DataFrame(rows)
        .sort_values(["_sev", "column"], kind="stable")
        .drop(columns="_sev")
        .reset_index(drop=True),
        "2.3_0crosstab_gp_prep.xlsx",
    )


def crosstab_gp(df, columns):
    """
    输入问卷及需要同时作为分组分析的问题。输出额外的 demo_ 列及去除完全重复行后的表。原题保留，可在 SKIP_QUESTIONS 排除。

    调用位置：template_alchemer/src/2.add_var/2.3crosstab_gp.py。
    """
    out = df.copy()
    for column in columns or ():
        if column not in out.columns:
            near = get_close_matches(str(column), list(out.columns), n=3, cutoff=0.45)
            hint = f"Closest header(s): {near}" if near else "Check headers in data/1.5clear_q.csv"
            raise ValueError(
                f"Column {column!r} in GROUP_COLUMNS not found. Open data/2.3_0crosstab_gp_prep.xlsx and update GROUP_COLUMNS in src/0.setup/0_2population.py (use cleaned Step 1.5 names). {hint}"
            )
        target = "demo_" + column
        if target in out:
            raise ValueError(f"Grouping column already exists: {target}")
        out[target] = out[column]
    return out.drop_duplicates()


def run_crosstab_gp(p):
    """由项目 src/2.add_var/2.3crosstab_gp.py 调用。p 为本次项目状态。
    自动扫描问卷内可作分组的候选列，导出 data/2.3_0crosstab_gp_prep.xlsx 并在终端打印可复制的配置建议；
    支持 GROUP_COLUMNS = "auto" 自动启用所有未与名册重复的高置信候选列。
    """
    raw_cfg = getattr(p, "GROUP_COLUMNS", [])
    is_auto_mode = isinstance(raw_cfg, str) and raw_cfg.strip().lower() == "auto"
    explicit_cols = [] if is_auto_mode else list(raw_cfg or [])
    auto_suggest = getattr(p, "AUTO_SUGGEST_GROUP_COLUMNS", AUTO_SUGGEST_GROUP_COLUMNS)
    min_n = getattr(p, "MASK_N", MASK_N)

    prep_df = None
    if auto_suggest or is_auto_mode or explicit_cols:
        prep_df = suggest_crosstab_groups(
            p.df,
            id_col=getattr(p, "ID", "ppid"),
            survey_key=getattr(p, "SURVEY_KEY", None),
            skip=getattr(p, "SKIP_QUESTIONS", ()),
            configured=explicit_cols,
            min_n=min_n,
        )
        p.crosstab_prep = p.record("2.3_0crosstab_gp_prep.xlsx", prep_df)

    if is_auto_mode:
        active_cols = (
            prep_df.loc[prep_df["recommended_for_auto"], "column"].tolist()
            if prep_df is not None and not prep_df.empty
            else []
        )
        p.active_group_columns = active_cols
        if active_cols:
            print(f" [GROUP_COLUMNS='auto' enabled: {', '.join(active_cols)}]", end="", flush=True)
    else:
        active_cols = explicit_cols
        p.active_group_columns = active_cols

    p.df = p.record("2.3crosstab_gp.csv", crosstab_gp(p.df, active_cols))

    # 终端仅做精简 1 行提示，完整分组建议、代码片段与影响说明写入 data/2.3_0crosstab_gp_prep.xlsx 与 output/execution_log.md
    if auto_suggest and prep_df is not None and not prep_df.empty and not is_auto_mode:
        suggested = prep_df.loc[prep_df["flag"].str.startswith("SUGGEST:")]
        covered = prep_df.loc[prep_df["flag"] == "INFO: COVERED_BY_ROSTER"]
        if not suggested.empty:
            merged_suggestion = list(dict.fromkeys([*explicit_cols, *suggested["column"].tolist()]))
            cov_note = (
                f"; skipped roster dup(s): {', '.join(covered['covered_by_roster'].tolist())}"
                if not covered.empty
                else ""
            )
            print(
                f" [Found {len(suggested)} in-survey group candidate(s) -> data/2.3_0crosstab_gp_prep.xlsx; "
                f"copy to src/0.setup/0_2population.py: GROUP_COLUMNS = {merged_suggestion!r}{cov_note}]",
                end="",
                flush=True,
            )

    if hasattr(p, "add_note") and prep_df is not None:
        sugg_cols = prep_df.loc[prep_df["flag"].str.startswith("SUGGEST:"), "column"].tolist() if not prep_df.empty else []
        cov_cols = prep_df.loc[prep_df["flag"].eq("INFO: COVERED_BY_ROSTER"), "column"].tolist() if not prep_df.empty else []
        if is_auto_mode:
            detail = f"GROUP_COLUMNS='auto' auto-enabled {active_cols}" if active_cols else "GROUP_COLUMNS='auto' found no additional high-confidence in-survey demographic columns"
            sev = "info"
        elif sugg_cols:
            detail = f"Suggested {len(sugg_cols)} in-survey grouping column(s): {sugg_cols} (not yet enabled; skipped roster-covered {cov_cols})"
            sev = "suggest"
        elif active_cols:
            detail = f"Enabled configured in-survey grouping column(s): {active_cols}"
            sev = "info"
        else:
            detail = ""
            sev = "info"
        if detail:
            p.add_note(
                "2.3",
                "In-Survey Grouping Columns (GROUP_COLUMNS)",
                detail,
                review_file="data/2.3_0crosstab_gp_prep.xlsx",
                edit_where="src/0.setup/0_2population.py (GROUP_COLUMNS / SKIP_QUESTIONS)",
                severity=sev,
            )
