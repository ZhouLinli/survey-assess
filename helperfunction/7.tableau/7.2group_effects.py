"""Stage 7.2: Subgroup Effect Sizes (Δpp + 95% Newcombe-Wilson CI, BH-FDR, OR, Optional G-Computation).

Computes publication-grade subgroup effect sizes for all comparable positive indicator items
across official demographic dimensions and exports `output/7.2group_effects.xlsx` with three sheets:
  1. `Group_Effects`     : Item-by-comparison metrics (`diff_pp`, 95% CI, `p_value`, `q_value_fdr`,
                           unadjusted & optional covariate-adjusted `OR` / `diff_pp_adj`, and `stability_flag`).
  2. `Executive_Summary` : Dimension-level rollup of comparable items, significant gaps, largest +/- gaps,
                           and `Unstable / Small n` counts.
  3. `Methods_Metadata`  : Audit record of active thresholds, reference-group rules, CI/OR estimators,
                           and covariate adjustment configuration.
"""
from datetime import datetime
import json
import math
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import warnings

import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.stats import chi2_contingency, fisher_exact

from helperfunction import (
    DEFAULT_GROUP_LABELS,
    FOREST_ADJUST_COVARIATES,
    FOREST_MAX_ABS_BETA,
    FOREST_MAX_SE,
    FOREST_MULTICLASS_MODE,
    FOREST_ORDINAL_REF,
    ROSTER_OFFICIAL_DEMOS,
    SIGGROUP_ALPHA,
    SIGGROUP_BLOCK_DEMO_CROSS,
    SIGGROUP_MIN_SUBGROUP_N,
    SIGGROUP_PRACTICAL_PP,
    SIGGROUP_SOURCE,
    SIGGROUP_USE_FDR,
    wilson_ci_bounds,
)

_Z_95 = 1.959963984540054

_ORDINAL_CLASS_LEVELS = (
    "first-year",
    "first year",
    "freshman",
    "sophomore",
    "junior",
    "senior",
    "graduate",
    "non-matriculant",
)

_ORDINAL_GROUP_KEYS = {
    "class",
    "class level",
    "class standing",
    "student level",
    "academic level",
    "grade level",
    "year in school",
}


def norm_dim_key(value) -> str:
    """Normalize a demographic / group_sec name (strips demo_ prefix, lowercases, collapses separators)."""
    s = str(value or "").strip()
    if s.casefold().startswith("demo_"):
        s = s[5:]
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", " ", s.casefold()).strip()


def load_roster_demo_metadata(project_dir: Path | None) -> list[str] | None:
    """Load Step 2.1 persisted roster demographic column names if available."""
    if not project_dir:
        return None
    meta_path = Path(project_dir) / "data" / "2.1_roster_demos.json"
    if not meta_path.is_file():
        return None
    try:
        payload = json.loads(meta_path.read_text(encoding="utf-8"))
        demos = payload.get("roster_demos")
        if isinstance(demos, list):
            return [str(x) for x in demos if str(x).strip()]
    except Exception:
        return None
    return None


def collect_official_roster_keys(
    roster_demos=None,
    official_demos=ROSTER_OFFICIAL_DEMOS,
    group_labels=None,
) -> set[str]:
    """Return normalized keys (raw names + display labels) for official Step 2.1 roster demographics."""
    labels = {**DEFAULT_GROUP_LABELS, **(group_labels or {})}
    label_by_norm = {norm_dim_key(k): v for k, v in labels.items()}
    base_list = list(roster_demos) if (roster_demos is not None and len(roster_demos) > 0) else list(official_demos or ROSTER_OFFICIAL_DEMOS)
    keys = set()
    for raw in base_list:
        nk = norm_dim_key(raw)
        if not nk:
            continue
        keys.add(nk)
        if nk in label_by_norm:
            keys.add(norm_dim_key(label_by_norm[nk]))
    return keys


def collect_all_demo_keys(
    table: pd.DataFrame | None = None,
    roster_demos=None,
    official_demos=ROSTER_OFFICIAL_DEMOS,
    group_labels=None,
) -> set[str]:
    """Return normalized keys for ALL demographic dimensions (used to block demo-by-demo mirror pairs)."""
    keys = collect_official_roster_keys(
        roster_demos=roster_demos,
        official_demos=official_demos,
        group_labels=group_labels,
    )
    labels = {**DEFAULT_GROUP_LABELS, **(group_labels or {})}
    for k, v in labels.items():
        keys.add(norm_dim_key(k))
        keys.add(norm_dim_key(v))
    if table is not None and not table.empty and "group_sec" in table.columns:
        for gsec in table["group_sec"].dropna().astype(str).unique():
            nk = norm_dim_key(gsec)
            if nk and nk not in {"overall", "year"}:
                keys.add(nk)
    keys.update({
        "class", "class level", "class standing",
        "gender", "gender identity", "sex",
        "res comm", "residency", "residency status", "housing status",
        "ethnicity", "race ethnicity", "race and ethnicity", "race",
        "school", "school college", "college",
        "first gen", "first gen status", "first generation", "first generation status",
        "international", "international status", "international student",
        "transfer", "transfer status", "transfer student",
        "pell", "pell status", "pell eligible",
        "athlete", "athlete status", "student athlete",
    })
    return {k for k in keys if k}


def is_demo_cross_question(question, orig_question, demo_norm_keys: set[str]) -> bool:
    """Return True if a question itself represents a demographic dimension (blocking A-by-B / B-by-A mirrors)."""
    for cand in (question, orig_question):
        if pd.isna(cand):
            continue
        nk = norm_dim_key(cand)
        if nk and nk in demo_norm_keys:
            return True
    return False


def newcombe_wilson_diff_ci(k1: float, n1: float, k0: float, n0: float, z: float = _Z_95) -> tuple[float, float, float]:
    """Compute percentage-point difference Δpp = 100*(p1 - p0) and Newcombe-Wilson 95% CI."""
    if n1 <= 0 or n0 <= 0 or k1 < 0 or k0 < 0 or k1 > n1 or k0 > n0:
        return np.nan, np.nan, np.nan
    p1 = float(k1) / float(n1)
    p0 = float(k0) / float(n0)
    l1, u1 = wilson_ci_bounds(float(k1), float(n1), z=z)
    l0, u0 = wilson_ci_bounds(float(k0), float(n0), z=z)
    diff = p1 - p0
    d_lo = math.sqrt((p1 - l1) ** 2 + (u0 - p0) ** 2)
    d_hi = math.sqrt((u1 - p1) ** 2 + (p0 - l0) ** 2)
    ci_lo = max(-1.0, diff - d_lo)
    ci_hi = min(1.0, diff + d_hi)
    return round(diff * 100.0, 2), round(ci_lo * 100.0, 2), round(ci_hi * 100.0, 2)


def haldane_odds_ratio_ci(k1: float, n1: float, k0: float, n0: float, z: float = _Z_95) -> tuple[float, float, float, bool]:
    """Compute 2x2 Odds Ratio and log-OR 95% CI with Haldane-Anscombe (+0.5) correction for zero cells."""
    if n1 <= 0 or n0 <= 0 or k1 < 0 or k0 < 0 or k1 > n1 or k0 > n0:
        return np.nan, np.nan, np.nan, False
    a, b, c, d = float(k1), float(n1 - k1), float(k0), float(n0 - k0)
    haldane = bool(min(a, b, c, d) == 0.0)
    if haldane:
        a += 0.5; b += 0.5; c += 0.5; d += 0.5
    or_val = (a * d) / (b * c)
    se_log = math.sqrt(1.0 / a + 1.0 / b + 1.0 / c + 1.0 / d)
    log_or = math.log(or_val)
    return (
        round(or_val, 3),
        round(math.exp(max(-20.0, log_or - z * se_log)), 3),
        round(math.exp(min(20.0, log_or + z * se_log)), 3),
        haldane,
    )


def bh_fdr_adjust(p_values) -> np.ndarray:
    """Benjamini-Hochberg FDR adjustment returning q-values in [0, 1] (preserving NaN entries)."""
    arr = np.asarray(p_values, dtype=float)
    q = np.full(arr.shape, np.nan, dtype=float)
    valid = np.isfinite(arr)
    m = int(valid.sum())
    if m == 0:
        return q
    pv = arr[valid]
    order = np.argsort(pv, kind="mergesort")
    ranked = pv[order]
    ranks = np.arange(1, m + 1, dtype=float)
    adj = np.clip(np.minimum.accumulate((ranked * (m / ranks))[::-1])[::-1], 0.0, 1.0)
    out_valid = np.empty(m, dtype=float)
    out_valid[order] = adj
    q[valid] = out_valid
    return q


def _two_by_two_pvalue(k1: float, n1: float, k0: float, n0: float) -> float:
    obs = np.array([[k1, n1 - k1], [k0, n0 - k0]], dtype=float)
    if (obs < 0).any() or (obs.sum(axis=0) == 0).any() or (obs.sum(axis=1) == 0).any():
        return 1.0
    if not (obs < 5).any():
        _, chi_p, _, expected = chi2_contingency(obs, correction=False)
        if not (expected < 5).any():
            return float(chi_p)
    return float(fisher_exact(obs.astype(int), alternative="two-sided").pvalue)


def _is_ordinal_dimension(group_sec: str, details: list[str]) -> bool:
    if norm_dim_key(group_sec) in _ORDINAL_GROUP_KEYS:
        return True
    lows = {str(d).strip().casefold() for d in details}
    return sum(1 for lvl in _ORDINAL_CLASS_LEVELS if lvl in lows) >= 2


def _select_comparisons(
    sub_df: pd.DataFrame,
    group_sec: str,
    multiclass_mode: str = FOREST_MULTICLASS_MODE,
    ordinal_ref: str = FOREST_ORDINAL_REF,
) -> list[tuple[str, str, str]]:
    grp_n = (
        sub_df.groupby("group_detail", sort=False)
        .agg(
            max_n=("total_n", "max"),
            ord_num=("group_detail_num", "min") if "group_detail_num" in sub_df.columns else ("total_n", "size"),
        )
        .reset_index()
    )
    grp_n = grp_n.dropna(subset=["group_detail"]).copy()
    details = grp_n["group_detail"].astype(str).tolist()
    if len(details) < 2:
        return []

    if len(details) == 2:
        ordered = grp_n.sort_values(["max_n", "ord_num", "group_detail"], ascending=[False, True, True])
        return [("binary_vs_largest", str(ordered.iloc[1]["group_detail"]), str(ordered.iloc[0]["group_detail"]))]

    mode = str(multiclass_mode or "auto").strip().lower()
    is_ord = _is_ordinal_dimension(group_sec, details)

    if mode == "one_vs_rest" or (mode == "auto" and not is_ord):
        ordered = grp_n.sort_values(["max_n", "group_detail"], ascending=[False, True])
        return [("one_vs_rest", str(d), "All Other") for d in ordered["group_detail"].astype(str)]

    if str(ordinal_ref).strip().lower() == "largest":
        ordered = grp_n.sort_values(["max_n", "ord_num", "group_detail"], ascending=[False, True, True])
        ref = str(ordered.iloc[0]["group_detail"])
        others = [str(d) for d in grp_n.sort_values(["ord_num", "group_detail"])["group_detail"] if str(d) != ref]
    else:
        def _ord_key(row):
            low = str(row["group_detail"]).strip().casefold()
            if low in _ORDINAL_CLASS_LEVELS:
                return (0, _ORDINAL_CLASS_LEVELS.index(low), str(row["group_detail"]))
            return (1, float(row["ord_num"]) if pd.notna(row["ord_num"]) else 999.0, str(row["group_detail"]))

        grp_n["_okey"] = grp_n.apply(_ord_key, axis=1)
        ordered = grp_n.sort_values("_okey")
        ref = str(ordered.iloc[0]["group_detail"])
        others = [str(d) for d in ordered.iloc[1:]["group_detail"].astype(str)]
    return [("ordinal_vs_ref", tgt, ref) for tgt in others]


def _resolve_student_demo_col(student_df: pd.DataFrame, group_sec: str, group_labels: dict) -> str | None:
    target_norm = norm_dim_key(group_sec)
    reverse_labels = {norm_dim_key(v): norm_dim_key(k) for k, v in group_labels.items()}
    cand_norms = {target_norm}
    if target_norm in reverse_labels:
        cand_norms.add(reverse_labels[target_norm])
    for col in student_df.columns:
        if str(col).startswith("demo_") and norm_dim_key(col) in cand_norms:
            return str(col)
    for col in student_df.columns:
        if norm_dim_key(col) in cand_norms:
            return str(col)
    return None


def _extract_student_binary_outcome(student_df: pd.DataFrame, orig_question: str, orig_answer: str, question_display: str) -> pd.Series | None:
    q_norms = {norm_dim_key(orig_question), norm_dim_key(question_display)}
    ans_clean = str(orig_answer or "").strip()
    ans_low = ans_clean.casefold()

    matched_col = None
    for col in student_df.columns:
        if not str(col).startswith("demo_") and norm_dim_key(col) in q_norms:
            matched_col = str(col)
            break

    if matched_col is not None:
        s = student_df[matched_col].astype("string").str.strip()
        s = s.mask(s.eq("") | s.str.lower().eq("nan"))
        valid = s.notna()
        if valid.sum() < 2:
            return None
        if ans_low in q_norms or ans_low == "yes":
            y = s.str.casefold().isin({"yes", "y", "1", "true", ans_low}).astype(float)
        else:
            y = s.str.casefold().eq(ans_low).astype(float)
        return y.where(valid)

    for col in student_df.columns:
        if ":" not in str(col):
            continue
        left, right = str(col).split(":", 1)
        if norm_dim_key(right) in q_norms and (
            norm_dim_key(left) == norm_dim_key(ans_clean) or ans_low.endswith(norm_dim_key(left))
        ):
            s = student_df[col].astype("string").str.strip()
            s = s.mask(s.eq("") | s.str.lower().eq("nan"))
            sibling_cols = [c for c in student_df.columns if ":" in str(c) and norm_dim_key(str(c).split(":", 1)[1]) in q_norms]
            answered = student_df[sibling_cols].notna().any(axis=1)
            is_sel = s.notna() & ~s.str.casefold().str.startswith("no")
            return is_sel.astype(float).where(answered)
    return None


def _fit_gcomp_adjusted_effect(
    student_df: pd.DataFrame, y: pd.Series, demo_col: str,
    target_group: str, ref_group: str, comparison_mode: str,
    covariate_cols: list[str], min_subgroup_n: int,
    max_abs_beta: float, max_se: float,
) -> dict:
    try:
        import statsmodels.api as sm
    except ImportError as exc:
        raise ImportError(
            'Covariate-adjusted G-computation (FOREST_ADJUST_COVARIATES) requires statsmodels. Install via: pip install "survey-assess[modeling]"'
        ) from exc

    result = {
        "diff_pp_adj": np.nan, "ci_low_pp_adj": np.nan, "ci_high_pp_adj": np.nan,
        "or_adj": np.nan, "or_adj_ci_low": np.nan, "or_adj_ci_high": np.nan,
        "p_value_adj": np.nan, "covariates_used": "", "adj_unstable": False, "adj_reason": "",
    }

    g_raw = student_df[demo_col].astype("string").str.strip()
    if comparison_mode == "one_vs_rest":
        in_scope = g_raw.notna() & g_raw.ne("") & y.notna()
        t_ind = (g_raw.loc[in_scope] == str(target_group)).astype(float)
    else:
        in_scope = g_raw.isin([str(target_group), str(ref_group)]) & y.notna()
        t_ind = (g_raw.loc[in_scope] == str(target_group)).astype(float)

    y_sub = y.loc[in_scope].astype(float)
    if int((t_ind == 1.0).sum()) < min_subgroup_n or int((t_ind == 0.0).sum()) < min_subgroup_n or y_sub.nunique() < 2:
        result["adj_unstable"] = True
        result["adj_reason"] = "Small n or single outcome"
        return result

    cov_used = []
    X_parts = [t_ind.rename("_target_ind")]
    sub_df = student_df.loc[in_scope]
    for c in covariate_cols:
        if c == demo_col or c not in sub_df.columns:
            continue
        cs = sub_df[c].astype("string").str.strip().fillna("Missing")
        if cs.nunique() < 2:
            continue
        vc = cs.value_counts()
        rare = vc[vc < 5].index.tolist()
        if rare and (len(vc) - len(rare)) >= 1:
            cs = cs.where(~cs.isin(rare), "Other_Small")
            if cs.nunique() < 2:
                continue
        dummies = pd.get_dummies(cs, prefix=c, drop_first=True, dtype=float)
        if not dummies.empty:
            X_parts.append(dummies)
            cov_used.append(c.removeprefix("demo_"))

    if not cov_used:
        result["adj_reason"] = "No varying covariates"
        return result

    X = pd.concat(X_parts, axis=1)
    X = X.loc[:, X.nunique() > 1]
    if "_target_ind" not in X.columns:
        result["adj_unstable"] = True
        return result

    kept = ["_target_ind"]
    for col in X.columns:
        if col == "_target_ind":
            continue
        if np.linalg.matrix_rank(X[kept + [col]].to_numpy(dtype=float)) > len(kept):
            kept.append(col)
    X = sm.add_constant(X[kept], has_constant="add")

    with warnings.catch_warnings(record=True) as wlist:
        warnings.simplefilter("always")
        try:
            fit = sm.GLM(y_sub, X, family=sm.families.Binomial()).fit(maxiter=100, tol=1e-10)
        except Exception as exc:
            result["adj_unstable"] = True
            result["adj_reason"] = f"GLM failed: {exc}"
            return result

    warn_txt = " | ".join(str(w.message) for w in wlist).lower()
    params, bse = fit.params, fit.bse
    beta_t, se_t = float(params["_target_ind"]), float(bse["_target_ind"])
    result["covariates_used"] = ", ".join(cov_used)
    if (
        (not fit.converged)
        or not (np.isfinite(params).all() and np.isfinite(bse).all())
        or ("separation" in warn_txt)
        or ("converg" in warn_txt)
        or (np.abs(params).max() > max_abs_beta)
        or (se_t > max_se)
    ):
        result["adj_unstable"] = True
        result["adj_reason"] = "Separation / unstable GLM"
        return result

    beta_vec = params.to_numpy(dtype=float)
    cov_mat = fit.cov_params().to_numpy(dtype=float)
    X1, X0 = X.copy(), X.copy()
    X1["_target_ind"] = 1.0
    X0["_target_ind"] = 0.0
    A1, A0 = X1.to_numpy(dtype=float), X0.to_numpy(dtype=float)
    p1, p0 = expit(A1 @ beta_vec), expit(A0 @ beta_vec)
    diff = float(np.mean(p1 - p0))
    g_diff = (p1[:, None] * (1.0 - p1[:, None]) * A1).mean(axis=0) - (p0[:, None] * (1.0 - p0[:, None]) * A0).mean(axis=0)
    se_diff = math.sqrt(max(0.0, float(g_diff @ cov_mat @ g_diff)))

    result.update({
        "diff_pp_adj": round(diff * 100.0, 2),
        "ci_low_pp_adj": round(max(-100.0, (diff - _Z_95 * se_diff) * 100.0), 2),
        "ci_high_pp_adj": round(min(100.0, (diff + _Z_95 * se_diff) * 100.0), 2),
        "or_adj": round(math.exp(beta_t), 3),
        "or_adj_ci_low": round(math.exp(beta_t - _Z_95 * se_t), 3),
        "or_adj_ci_high": round(math.exp(beta_t + _Z_95 * se_t), 3),
        "p_value_adj": round(float(fit.pvalues["_target_ind"]), 6),
        "adj_unstable": False,
        "adj_reason": "",
    })
    return result


def compute_group_effects(
    table: pd.DataFrame,
    *,
    siggroup_source: str = SIGGROUP_SOURCE,
    roster_demos=None,
    official_demos=ROSTER_OFFICIAL_DEMOS,
    block_demo_cross: bool = SIGGROUP_BLOCK_DEMO_CROSS,
    min_subgroup_n: int = SIGGROUP_MIN_SUBGROUP_N,
    alpha: float = SIGGROUP_ALPHA,
    practical_pp: float = SIGGROUP_PRACTICAL_PP,
    use_fdr: bool = SIGGROUP_USE_FDR,
    multiclass_mode: str = FOREST_MULTICLASS_MODE,
    ordinal_ref: str = FOREST_ORDINAL_REF,
    adjust_covariates=FOREST_ADJUST_COVARIATES,
    student_df: pd.DataFrame | None = None,
    group_labels: dict | None = None,
    max_abs_beta: float = FOREST_MAX_ABS_BETA,
    max_se: float = FOREST_MAX_SE,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    effect_cols = [
        "demo_var", "comparison_mode", "target_group", "target_n", "ref_group", "ref_n",
        "section", "question_id", "question_label", "positive_label",
        "target_count", "target_pct", "ref_count", "ref_pct",
        "diff_pp", "ci_low_pp", "ci_high_pp", "p_value", "q_value_fdr",
        "or_unadj", "or_unadj_ci_low", "or_unadj_ci_high", "haldane_applied",
        "adjusted_enabled", "covariates_used",
        "diff_pp_adj", "ci_low_pp_adj", "ci_high_pp_adj",
        "or_adj", "or_adj_ci_low", "or_adj_ci_high",
        "is_stat_sig", "is_practical_sig", "meets_both_rule", "stability_flag",
    ]
    merged_labels = {**DEFAULT_GROUP_LABELS, **(group_labels or {})}
    source_mode = str(siggroup_source or "roster_only").strip().lower()
    official_keys = collect_official_roster_keys(roster_demos=roster_demos, official_demos=official_demos, group_labels=merged_labels)
    all_demo_keys = collect_all_demo_keys(table=table, roster_demos=roster_demos, official_demos=official_demos, group_labels=merged_labels)

    adj_enabled = bool(adjust_covariates) and (student_df is not None) and (not student_df.empty)
    explicit_covs = list(adjust_covariates) if isinstance(adjust_covariates, (list, tuple, set)) else None

    if table is None or table.empty or "group_sec" not in table.columns:
        return (
            pd.DataFrame(columns=effect_cols),
            pd.DataFrame(columns=[
                "demo_var", "comparison_mode", "n_comparisons", "n_items_evaluated",
                "n_meets_both", "n_fdr_sig", "n_unstable_small_n", "largest_pos_gap", "largest_neg_gap",
            ]),
            _build_methods_metadata(source_mode, block_demo_cross, min_subgroup_n, alpha, practical_pp, use_fdr, multiclass_mode, ordinal_ref, adjust_covariates, adj_enabled, 0),
        )

    df = table.copy()
    is_num = df["question_type"].astype("string").str.strip().str.casefold().isin({"num sum", "num_sum"}).fillna(False) if "question_type" in df.columns else pd.Series(False, index=df.index)
    unmasked = df["percent_txt"].astype("string").ne("masked").fillna(True) if "percent_txt" in df.columns else pd.Series(True, index=df.index)
    valid = df.loc[(~is_num) & unmasked & df["count"].notna() & df["total_n"].notna()].copy()

    raw_secs = [str(s) for s in valid["group_sec"].dropna().astype(str).unique().tolist() if norm_dim_key(s) not in {"", "overall", "year"}]
    eligible_secs = [s for s in raw_secs if norm_dim_key(s) in official_keys] if source_mode == "roster_only" else raw_secs

    rows, skipped_mirrors = [], 0
    for gsec in eligible_secs:
        sec_df = valid.loc[valid["group_sec"].astype(str).eq(gsec)].copy()
        if sec_df.empty:
            continue
        comparisons = _select_comparisons(sec_df, gsec, multiclass_mode=multiclass_mode, ordinal_ref=ordinal_ref)
        if not comparisons:
            continue

        demo_col_student, cov_cols_student = None, []
        if adj_enabled:
            demo_col_student = _resolve_student_demo_col(student_df, gsec, merged_labels)
            if demo_col_student is not None:
                if explicit_covs is not None:
                    for c in explicit_covs:
                        if c in student_df.columns: cov_cols_student.append(c)
                        elif f"demo_{c}" in student_df.columns: cov_cols_student.append(f"demo_{c}")
                else:
                    cov_cols_student = [str(col) for col in student_df.columns if str(col).startswith("demo_") and col != demo_col_student and norm_dim_key(col) in official_keys]

        q_id_col = "ORIGIONAL_question" if "ORIGIONAL_question" in sec_df.columns else "question"
        a_id_col = "original_answer" if "original_answer" in sec_df.columns else "answer"
        group_keys = [q_id_col, a_id_col]
        if "subanswer" in sec_df.columns:
            sec_df["_sub_key"] = sec_df["subanswer"].fillna("").astype(str)
            group_keys.append("_sub_key")

        for grp_vals, item_df in sec_df.groupby(group_keys, sort=False):
            orig_q, orig_a = str(grp_vals[0]), str(grp_vals[1])
            sub_a = str(grp_vals[2]) if len(grp_vals) > 2 else ""
            q_disp, a_disp = str(item_df["question"].iloc[0]), str(item_df["answer"].iloc[0])

            if block_demo_cross and is_demo_cross_question(q_disp, orig_q, all_demo_keys):
                skipped_mirrors += 1
                continue

            sec_label = ""
            if "subsec_txt" in item_df.columns and item_df["subsec_txt"].notna().any():
                raw_subsec = str(item_df["subsec_txt"].dropna().iloc[0])
                sec_label = raw_subsec.split(".", 1)[0].strip() if "." in raw_subsec else raw_subsec

            if sub_a:
                item_label, pos_label = f"{q_disp}: {sub_a}", a_disp
            elif norm_dim_key(a_disp) == norm_dim_key(q_disp):
                item_label, pos_label = q_disp, "Yes"
            elif item_df["question_type"].astype(str).str.casefold().eq("multiselect question").any():
                item_label, pos_label = f"{q_disp} — {a_disp}", a_disp
            else:
                item_label, pos_label = f"{q_disp} ({a_disp})", a_disp

            by_det = {}
            for _, r in item_df.iterrows():
                det = str(r["group_detail"])
                if det not in by_det:
                    by_det[det] = (float(r["count"]), float(r["total_n"]))

            y_student = _extract_student_binary_outcome(student_df, orig_q, orig_a, q_disp) if (adj_enabled and demo_col_student and cov_cols_student) else None

            for comp_mode, tgt, ref in comparisons:
                if tgt not in by_det:
                    continue
                k1, n1 = by_det[tgt]
                if comp_mode == "one_vs_rest":
                    others = [(k, n) for d, (k, n) in by_det.items() if d != tgt]
                    if not others:
                        continue
                    k0, n0 = sum(k for k, _ in others), sum(n for _, n in others)
                else:
                    if ref not in by_det:
                        continue
                    k0, n0 = by_det[ref]

                if n1 <= 0 or n0 <= 0 or not (0 <= k1 <= n1 and 0 <= k0 <= n0):
                    continue

                diff_pp, ci_lo, ci_hi = newcombe_wilson_diff_ci(k1, n1, k0, n0)
                pval = _two_by_two_pvalue(k1, n1, k0, n0)
                or_u, or_u_lo, or_u_hi, haldane = haldane_odds_ratio_ci(k1, n1, k0, n0)
                small_n = (n1 < min_subgroup_n) or (n0 < min_subgroup_n)
                zero_var = (k1 == 0 and k0 == 0) or (k1 == n1 and k0 == n0)
                unstable_flag = "Unstable / Small n" if (small_n or zero_var) else "Stable"

                adj_res = {
                    "diff_pp_adj": np.nan, "ci_low_pp_adj": np.nan, "ci_high_pp_adj": np.nan,
                    "or_adj": np.nan, "or_adj_ci_low": np.nan, "or_adj_ci_high": np.nan,
                    "covariates_used": "", "adj_unstable": False,
                }
                if y_student is not None and not small_n:
                    adj_res = _fit_gcomp_adjusted_effect(
                        student_df=student_df, y=y_student, demo_col=demo_col_student,
                        target_group=tgt, ref_group=ref, comparison_mode=comp_mode,
                        covariate_cols=cov_cols_student, min_subgroup_n=min_subgroup_n,
                        max_abs_beta=max_abs_beta, max_se=max_se,
                    )
                    if adj_res.get("adj_unstable"):
                        unstable_flag = "Unstable / Small n"

                rows.append({
                    "demo_var": gsec, "comparison_mode": comp_mode,
                    "target_group": tgt, "target_n": int(round(n1)),
                    "ref_group": ref, "ref_n": int(round(n0)),
                    "section": sec_label, "question_id": orig_q,
                    "question_label": item_label, "positive_label": pos_label,
                    "target_count": int(round(k1)), "target_pct": round(k1 / n1 * 100.0, 2),
                    "ref_count": int(round(k0)), "ref_pct": round(k0 / n0 * 100.0, 2),
                    "diff_pp": diff_pp, "ci_low_pp": ci_lo, "ci_high_pp": ci_hi,
                    "p_value": round(pval, 6), "q_value_fdr": np.nan,
                    "or_unadj": or_u, "or_unadj_ci_low": or_u_lo, "or_unadj_ci_high": or_u_hi,
                    "haldane_applied": haldane,
                    "adjusted_enabled": bool(adj_enabled and y_student is not None),
                    "covariates_used": adj_res["covariates_used"],
                    "diff_pp_adj": adj_res["diff_pp_adj"],
                    "ci_low_pp_adj": adj_res["ci_low_pp_adj"],
                    "ci_high_pp_adj": adj_res["ci_high_pp_adj"],
                    "or_adj": adj_res["or_adj"],
                    "or_adj_ci_low": adj_res["or_adj_ci_low"],
                    "or_adj_ci_high": adj_res["or_adj_ci_high"],
                    "is_stat_sig": False, "is_practical_sig": False,
                    "meets_both_rule": False, "stability_flag": unstable_flag,
                })

    effects_df = pd.DataFrame(rows, columns=effect_cols)
    if not effects_df.empty:
        for (_, _, _), sub in effects_df.groupby(["demo_var", "target_group", "ref_group"], sort=False):
            effects_df.loc[sub.index, "q_value_fdr"] = np.round(bh_fdr_adjust(sub["p_value"].to_numpy(dtype=float)), 6)
        stat_col = "q_value_fdr" if use_fdr else "p_value"
        effects_df["is_stat_sig"] = effects_df[stat_col].lt(alpha).fillna(False)
        effects_df["is_practical_sig"] = effects_df["diff_pp"].abs().ge(practical_pp).fillna(False)
        effects_df["meets_both_rule"] = effects_df["is_stat_sig"] & effects_df["is_practical_sig"] & effects_df["stability_flag"].eq("Stable")
        effects_df = (
            effects_df.assign(_abs_diff=effects_df["diff_pp"].abs().fillna(-1.0))
            .sort_values(["demo_var", "target_group", "_abs_diff", "question_label"], ascending=[True, True, False, True], kind="stable")
            .drop(columns="_abs_diff").reset_index(drop=True)
        )

    sum_rows = []
    if not effects_df.empty:
        for demo_var, g in effects_df.groupby("demo_var", sort=False):
            stable = g.loc[g["stability_flag"].eq("Stable")]
            pos = stable.loc[stable["diff_pp"].gt(0)].sort_values("diff_pp", ascending=False)
            neg = stable.loc[stable["diff_pp"].lt(0)].sort_values("diff_pp", ascending=True)
            sum_rows.append({
                "demo_var": demo_var,
                "comparison_mode": str(g["comparison_mode"].iloc[0]),
                "n_comparisons": int(g[["target_group", "ref_group"]].drop_duplicates().shape[0]),
                "n_items_evaluated": int(len(g)),
                "n_meets_both": int(g["meets_both_rule"].sum()),
                "n_fdr_sig": int(g["q_value_fdr"].lt(alpha).fillna(False).sum()),
                "n_unstable_small_n": int(g["stability_flag"].ne("Stable").sum()),
                "largest_pos_gap": f"{pos.iloc[0]['question_label']} ({pos.iloc[0]['target_group']} vs {pos.iloc[0]['ref_group']}: {pos.iloc[0]['diff_pp']:+.1f}pp)" if not pos.empty else "None",
                "largest_neg_gap": f"{neg.iloc[0]['question_label']} ({neg.iloc[0]['target_group']} vs {neg.iloc[0]['ref_group']}: {neg.iloc[0]['diff_pp']:+.1f}pp)" if not neg.empty else "None",
            })
    summary_df = pd.DataFrame(sum_rows, columns=[
        "demo_var", "comparison_mode", "n_comparisons", "n_items_evaluated",
        "n_meets_both", "n_fdr_sig", "n_unstable_small_n", "largest_pos_gap", "largest_neg_gap",
    ])
    meta_df = _build_methods_metadata(source_mode, block_demo_cross, min_subgroup_n, alpha, practical_pp, use_fdr, multiclass_mode, ordinal_ref, adjust_covariates, adj_enabled, skipped_mirrors)
    return effects_df, summary_df, meta_df


def _build_methods_metadata(source_mode, block_demo_cross, min_subgroup_n, alpha, practical_pp, use_fdr, multiclass_mode, ordinal_ref, adjust_covariates, adj_enabled, skipped_mirrors) -> pd.DataFrame:
    return pd.DataFrame([
        {"parameter": "generated_at", "value": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "description": "Timestamp of Stage 7.2 effect size export"},
        {"parameter": "SIGGROUP_SOURCE", "value": str(source_mode), "description": "'roster_only' restricts to Step 2.1 official roster demographics; 'all' includes all demo_* dimensions"},
        {"parameter": "SIGGROUP_BLOCK_DEMO_CROSS", "value": str(bool(block_demo_cross)), "description": f"Blocked {skipped_mirrors} demo-by-demo mirror item(s)"},
        {"parameter": "SIGGROUP_MIN_SUBGROUP_N", "value": str(int(min_subgroup_n)), "description": "Minimum subgroup n for stable effect estimates and siggroup charts (Tableau MASK_N=5 unchanged)"},
        {"parameter": "SIGGROUP_ALPHA", "value": str(float(alpha)), "description": "Statistical significance alpha threshold"},
        {"parameter": "SIGGROUP_PRACTICAL_PP", "value": f"{float(practical_pp):g}pp", "description": "Minimum practical difference threshold in percentage points"},
        {"parameter": "SIGGROUP_USE_FDR", "value": str(bool(use_fdr)), "description": "When True, Benjamini-Hochberg FDR q < alpha is used for significance flags (both p and q always exported)"},
        {"parameter": "FOREST_MULTICLASS_MODE", "value": str(multiclass_mode), "description": f"Reference rule: binary->largest n, ordinal->'{ordinal_ref}', nominal->One-vs-Rest"},
        {"parameter": "FOREST_ADJUST_COVARIATES", "value": str(adjust_covariates), "description": f"Covariate-adjusted G-computation active={adj_enabled}"},
        {"parameter": "unadjusted_ci_method", "value": "Newcombe-Wilson 95% CI", "description": "Score-based confidence interval for difference of two independent proportions"},
        {"parameter": "odds_ratio_method", "value": "Haldane-Anscombe (+0.5) log-OR 95% CI", "description": "Applies +0.5 continuity correction whenever any 2x2 cell count is zero"},
    ])


def export_group_effects_workbook(path: Path, effects_df: pd.DataFrame, summary_df: pd.DataFrame, metadata_df: pd.DataFrame) -> Path:
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".xlsx", delete=False) as f:
        temp = Path(f.name)
    try:
        with pd.ExcelWriter(temp, engine="openpyxl") as writer:
            header_fill = PatternFill(start_color="13294B", end_color="13294B", fill_type="solid")
            header_font = Font(color="FFFFFF", bold=True)
            for name, frame in [("Group_Effects", effects_df), ("Executive_Summary", summary_df), ("Methods_Metadata", metadata_df)]:
                frame.to_excel(writer, sheet_name=name[:31], index=False)
                ws = writer.sheets[name[:31]]
                ws.freeze_panes = "A2"
                for col_idx, col_name in enumerate(frame.columns, start=1):
                    cell = ws.cell(row=1, column=col_idx)
                    cell.fill = header_fill; cell.font = header_font
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                    sample_len = max([len(str(col_name))] + [len(str(v)) for v in frame[col_name].head(25).tolist()])
                    ws.column_dimensions[get_column_letter(col_idx)].width = min(max(sample_len + 3, 12), 46)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return path


def _load_student_df_for_effects(p) -> pd.DataFrame | None:
    df = getattr(p, "df", None)
    if isinstance(df, pd.DataFrame) and not df.empty:
        return df
    proj = getattr(p, "PROJECT", None)
    if proj is None:
        return None
    for fname in ("3.0_3SETUP.csv", "2.3crosstab_gp.csv", "2.1_2merge_gp.csv"):
        cand = Path(proj) / "data" / fname
        if cand.is_file():
            try:
                return pd.read_csv(cand, dtype=str, keep_default_na=True, na_values=[""])
            except Exception:
                continue
    return None


def run_group_effects(p):
    from helperfunction import USE_DEFAULT_GROUP_LABELS

    use_defaults = getattr(p, "USE_DEFAULT_GROUP_LABELS", USE_DEFAULT_GROUP_LABELS)
    merged_labels = {**(dict(DEFAULT_GROUP_LABELS) if use_defaults else {}), **(getattr(p, "GROUP_LABELS", None) or {})}
    roster_demos = getattr(p, "roster_demo_cols", None)
    if roster_demos is None:
        roster_demos = load_roster_demo_metadata(getattr(p, "PROJECT", None))
    adjust_covs = getattr(p, "FOREST_ADJUST_COVARIATES", FOREST_ADJUST_COVARIATES)
    student_df = _load_student_df_for_effects(p) if adjust_covs else None

    effects_df, summary_df, metadata_df = compute_group_effects(
        p.table,
        siggroup_source=getattr(p, "SIGGROUP_SOURCE", SIGGROUP_SOURCE),
        roster_demos=roster_demos,
        official_demos=getattr(p, "ROSTER_OFFICIAL_DEMOS", ROSTER_OFFICIAL_DEMOS),
        block_demo_cross=getattr(p, "SIGGROUP_BLOCK_DEMO_CROSS", SIGGROUP_BLOCK_DEMO_CROSS),
        min_subgroup_n=int(getattr(p, "SIGGROUP_MIN_SUBGROUP_N", SIGGROUP_MIN_SUBGROUP_N)),
        alpha=float(getattr(p, "SIGGROUP_ALPHA", SIGGROUP_ALPHA)),
        practical_pp=float(getattr(p, "SIGGROUP_PRACTICAL_PP", SIGGROUP_PRACTICAL_PP)),
        use_fdr=bool(getattr(p, "SIGGROUP_USE_FDR", SIGGROUP_USE_FDR)),
        multiclass_mode=getattr(p, "FOREST_MULTICLASS_MODE", FOREST_MULTICLASS_MODE),
        ordinal_ref=getattr(p, "FOREST_ORDINAL_REF", FOREST_ORDINAL_REF),
        adjust_covariates=adjust_covs,
        student_df=student_df,
        group_labels=merged_labels,
        max_abs_beta=float(getattr(p, "FOREST_MAX_ABS_BETA", FOREST_MAX_ABS_BETA)),
        max_se=float(getattr(p, "FOREST_MAX_SE", FOREST_MAX_SE)),
    )

    export_group_effects_workbook(Path(p.output) / "7.2group_effects.xlsx", effects_df, summary_df, metadata_df)
    p.group_effects = effects_df
    p.group_effects_summary = summary_df

    n_dims = int(summary_df["demo_var"].nunique()) if not summary_df.empty else 0
    n_both = int(effects_df["meets_both_rule"].sum()) if not effects_df.empty else 0
    n_unstable = int(effects_df["stability_flag"].ne("Stable").sum()) if not effects_df.empty else 0
    print(f" [Exported output/7.2group_effects.xlsx: {len(effects_df)} comparison row(s) across {n_dims} dimension(s), {n_both} meeting both rules, {n_unstable} unstable/small-n]", end="", flush=True)

    if hasattr(p, "add_note"):
        p.add_note(
            "7.2",
            "Subgroup Effect Sizes (Δpp + 95% Newcombe-Wilson CI & OR)",
            f"Evaluated {len(effects_df)} item comparisons across {n_dims} dimension(s) (source={getattr(p, 'SIGGROUP_SOURCE', SIGGROUP_SOURCE)}, min_n={getattr(p, 'SIGGROUP_MIN_SUBGROUP_N', SIGGROUP_MIN_SUBGROUP_N)}, adjusted={bool(adjust_covs)}); {n_both} met both p<{getattr(p, 'SIGGROUP_ALPHA', SIGGROUP_ALPHA):g} & >={getattr(p, 'SIGGROUP_PRACTICAL_PP', SIGGROUP_PRACTICAL_PP):g}pp, {n_unstable} flagged Unstable / Small n",
            review_file="output/7.2group_effects.xlsx",
            edit_where="src/0.setup/0_7tableau.py (SIGGROUP_SOURCE / SIGGROUP_MIN_SUBGROUP_N / SIGGROUP_USE_FDR / FOREST_ADJUST_COVARIATES)",
        )
