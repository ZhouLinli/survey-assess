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
                    f"Step 1: 打开 data/1.5clear_q.csv 核对清理后的准确列名（最相近列：{near or col_list[:5]}）；"
                    f"Step 2: 打开 src/0.setup/0_2population.py 修改 GROUP_COLUMNS 中的 {cfg_s!r} 后重跑。"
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
                    f"Step 1: 名册已存在 demo_{cfg_s}；Step 2: 打开 src/0.setup/0_2population.py 从 GROUP_COLUMNS 中移除 {cfg_s!r} 后重跑。"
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
                "suggestion": "已在 GROUP_COLUMNS 中启用；如只想作分组不想单独作为问卷题出图，将其同步加入 SKIP_QUESTIONS。",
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
                "suggestion": f"该列所有有效作答均为同一取值（{counts_preview}），无组间差异；如无需作为题目展示，可加入 src/0.setup/0_2population.py 的 SKIP_QUESTIONS。",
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
                "suggestion": f"名册已并入 {roster_demo}，无需重复加入 GROUP_COLUMNS；若仅采用名册口径且不想重复出题，可将该列加入 src/0.setup/0_2population.py 的 SKIP_QUESTIONS。",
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
                "suggestion": f"命中 {hit_type} 但达到 MASK_N={min_n} 的亚组不足 2 个（{counts_preview}），暂不建议作分组对比。",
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
                    f"建议加入 src/0.setup/0_2population.py 的 GROUP_COLUMNS（如 GROUP_COLUMNS = [{col_s!r}]），"
                    "或设 GROUP_COLUMNS = 'auto' 自动启用；如只想作分组不单独出题，同时加入 SKIP_QUESTIONS。"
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
                    f"常见场景切面候选（{hit_type}）；如需按此列做分组对比，加入 src/0.setup/0_2population.py 的 GROUP_COLUMNS。"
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
    if not rows:
        return pd.DataFrame(columns=cols)
    return (
        pd.DataFrame(rows)
        .sort_values(["_sev", "column"], kind="stable")
        .drop(columns="_sev")
        .reset_index(drop=True)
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
            hint = f"最相近列名：{near}" if near else "请核对 data/1.5clear_q.csv 表头"
            raise ValueError(
                f"GROUP_COLUMNS 中的列 {column!r} 不存在；请打开 data/2.3_0crosstab_gp_prep.xlsx 查看置顶 ERROR 与 suggestion，"
                f"并在 src/0.setup/0_2population.py 更正 GROUP_COLUMNS（需填 Step 1.5 清理后的列名）。{hint}"
            )
        target = "demo_" + column
        if target in out:
            raise ValueError(f"已有分组列 {target}")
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
            print(f" [GROUP_COLUMNS='auto' 已自动启用: {', '.join(active_cols)}]", end="", flush=True)
    else:
        active_cols = explicit_cols
        p.active_group_columns = active_cols

    p.df = p.record("2.3crosstab_gp.csv", crosstab_gp(p.df, active_cols))

    # 终端打印精简、可直接复制粘贴到 src/0.setup/0_2population.py 的建议
    if auto_suggest and prep_df is not None and not prep_df.empty and not is_auto_mode:
        suggested = prep_df.loc[prep_df["flag"].str.startswith("SUGGEST:")]
        covered = prep_df.loc[prep_df["flag"] == "INFO: COVERED_BY_ROSTER"]
        constants = prep_df.loc[prep_df["flag"] == "INFO: CONSTANT_SKIP_CANDIDATE"]
        if not suggested.empty or not covered.empty or not constants.empty:
            print("\n  [2.3 问卷内分组建议 -> 详见 data/2.3_0crosstab_gp_prep.xlsx]")
            if not suggested.empty:
                print(f"    发现 {len(suggested)} 个候选分组列（名册中未覆盖，且均有 >=2 个有效亚组）：")
                for _, r in suggested.iterrows():
                    print(
                        f"      • {r['column']!r} -> {r['n_subgroups']} 组 ({r['sample_counts']}) "
                        f"[命中: {r['suggested_group_type']}, {r['confidence']}]"
                    )
            if not covered.empty:
                print(f"    已跳过 {len(covered)} 个与名册重复的问卷自填列：")
                for _, r in covered.iterrows():
                    print(
                        f"      • {r['column']!r} -> 名册已有 {r['covered_by_roster']}（如需仅用名册口径，可加入 SKIP_QUESTIONS）"
                    )
            if not constants.empty:
                const_cols = constants["column"].tolist()
                print(f"    发现单值常量列（可加入 SKIP_QUESTIONS）：{const_cols}")
            if not suggested.empty:
                merged_suggestion = list(dict.fromkeys([*explicit_cols, *suggested["column"].tolist()]))
                high_only = suggested.loc[suggested["confidence"] == "high", "column"].tolist()
                print("    ▶ 如需采纳，请复制到 src/0.setup/0_2population.py：")
                print(f"      GROUP_COLUMNS = {merged_suggestion!r}")
                if high_only:
                    print(f"      # 如只想作分组、不想再单独作为一道问卷题出图，同时加入：SKIP_QUESTIONS = {high_only!r}")
                    print('      # 或直接设 GROUP_COLUMNS = "auto" 自动启用全部未与名册重复的高置信候选列')

    if hasattr(p, "add_note") and prep_df is not None:
        sugg_cols = prep_df.loc[prep_df["flag"].str.startswith("SUGGEST:"), "column"].tolist() if not prep_df.empty else []
        cov_cols = prep_df.loc[prep_df["flag"].eq("INFO: COVERED_BY_ROSTER"), "column"].tolist() if not prep_df.empty else []
        if is_auto_mode:
            detail = f"GROUP_COLUMNS='auto' 已自动启用 {active_cols}" if active_cols else "GROUP_COLUMNS='auto' 未发现需新增的高置信问卷人口列"
            sev = "info"
        elif sugg_cols:
            detail = f"发现 {len(sugg_cols)} 个问卷内候选分组列 {sugg_cols}（未启用，已跳过名册重复列 {cov_cols}）"
            sev = "suggest"
        elif active_cols:
            detail = f"已按配置启用问卷内分组列 {active_cols}"
            sev = "info"
        else:
            detail = ""
            sev = "info"
        if detail:
            p.add_note(
                "2.3",
                "问卷内分组列（GROUP_COLUMNS）",
                detail,
                review_file="data/2.3_0crosstab_gp_prep.xlsx",
                edit_where="src/0.setup/0_2population.py (GROUP_COLUMNS / SKIP_QUESTIONS)",
                severity=sev,
            )
