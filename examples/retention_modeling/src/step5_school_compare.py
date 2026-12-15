"""第 5 步：分学院（或核心亚组）留存率对比——原始率 + 协变量标准化调整率 + 问卷维度均分。"""
import numpy as np
import pandas as pd
import statsmodels.api as sm
from .step2_eda_missing import wilson_ci


def compare_schools(df: pd.DataFrame, survey_meta: dict, cfg) -> pd.DataFrame:
    """按 SCHOOL_COL 计算各学院原始留存率（含 Wilson 95% 区间）、控制基线后的标准化留存率、问卷回收率及核心维度均分。"""
    school_col = getattr(cfg, "SCHOOL_COL", None)
    if not school_col or school_col not in df.columns:
        return pd.DataFrame()

    mask_n = int(getattr(cfg, "MASK_N", 5))
    valid = df.loc[df[cfg.TARGET_COL].notna() & df[school_col].notna()].copy()
    valid[school_col] = valid[school_col].astype("string").str.strip()
    schools = sorted(valid[school_col].unique().tolist())
    if len(schools) < 2:
        return pd.DataFrame()

    # 拟合用于标准化（G-computation）的调整模型：控制数值基线与除学院外的其他分类基线
    ctrl_num = [c for c in getattr(cfg, "BASELINE_NUMERIC_COLS", []) if c in valid.columns and valid[c].nunique(dropna=True) > 1]
    ctrl_cat = [c for c in getattr(cfg, "BASELINE_CAT_COLS", []) if c in valid.columns and c != school_col and valid[c].nunique(dropna=True) > 1]
    surv_dims = [c for c in survey_meta.get("survey_feature_cols", []) if "_dim_" in c or "_auto_dim_" in c][:4]

    adj_rates = {}
    try:
        mod_df = valid[[cfg.TARGET_COL, school_col, *ctrl_num, *ctrl_cat]].copy()
        for c in ctrl_num:
            mod_df[c] = pd.to_numeric(mod_df[c], errors="coerce")
            mod_df[c] = mod_df[c].fillna(mod_df[c].median())
        for c in ctrl_cat:
            mod_df[c] = mod_df[c].astype("string").fillna("Missing")
        # 仅纳入达到 mask_n 的学院参与标准化回归，避免极小学院分离
        counts_s = mod_df[school_col].value_counts()
        eligible_schools = counts_s[counts_s >= mask_n].index.tolist()
        mod_sub = mod_df.loc[mod_df[school_col].isin(eligible_schools)].copy()
        if len(eligible_schools) >= 2 and mod_sub[cfg.TARGET_COL].nunique() == 2:
            mod_sub[school_col] = pd.Categorical(mod_sub[school_col], categories=eligible_schools)
            X_parts = [pd.get_dummies(mod_sub[school_col], prefix=school_col, drop_first=True, dtype=float)]
            for c in ctrl_num:
                X_parts.append(mod_sub[[c]].astype(float))
            for c in ctrl_cat:
                X_parts.append(pd.get_dummies(mod_sub[c], prefix=c, drop_first=True, dtype=float))
            X_fit = sm.add_constant(pd.concat(X_parts, axis=1), has_constant="add")
            y_fit = mod_sub[cfg.TARGET_COL].astype(float)
            fit = sm.GLM(y_fit, X_fit, family=sm.families.Binomial()).fit(maxiter=100)
            if fit.converged and np.isfinite(fit.params).all():
                # G-computation：把全部参考样本依次设为各学院，取平均预测留存率
                for s in eligible_schools:
                    X_cf = X_fit.copy()
                    for col in [c for c in X_cf.columns if c.startswith(f"{school_col}_")]:
                        X_cf[col] = 1.0 if col == f"{school_col}_{s}" else 0.0
                    adj_rates[s] = float(fit.predict(X_cf).mean())
    except Exception:
        adj_rates = {}

    overall_ret = float(valid[cfg.TARGET_COL].mean())
    rows = []
    for s in schools:
        part = valid.loc[valid[school_col] == s]
        n = len(part)
        masked = n < mask_n
        k = float(part[cfg.TARGET_COL].sum())
        raw_rate = k / n if n else np.nan
        lo, hi = wilson_ci(k, n) if not masked else (np.nan, np.nan)
        adj_r = adj_rates.get(s, np.nan) if not masked else np.nan
        resp_rate = float(part["any_survey_responded"].mean()) if not masked else np.nan

        row = {
            school_col: s,
            "n_students": n,
            "privacy_status": f"masked (n<{mask_n})" if masked else "shown",
            "raw_retention_rate": np.nan if masked else round(raw_rate, 4),
            "wilson_ci_95": "masked" if masked else f"{lo:.1%}–{hi:.1%}",
            "adjusted_retention_rate": np.nan if masked or pd.isna(adj_r) else round(adj_r, 4),
            "adj_minus_overall_pp": np.nan if masked or pd.isna(adj_r) else round((adj_r - overall_ret) * 100.0, 2),
            "survey_response_rate": np.nan if masked else round(resp_rate, 4),
        }
        # 附加核心基线与前 4 个问卷维度均分（同样遵循 n >= mask_n）
        for bcol in ctrl_num[:2]:
            s_val = pd.to_numeric(part[bcol], errors="coerce")
            row[f"mean_{bcol}"] = np.nan if masked or s_val.notna().sum() < mask_n else round(float(s_val.mean()), 3)
        for dcol in surv_dims:
            s_val = pd.to_numeric(part[dcol], errors="coerce")
            row[f"mean_{dcol}"] = np.nan if masked or s_val.notna().sum() < mask_n else round(float(s_val.mean()), 3)
        rows.append(row)

    out = pd.DataFrame(rows).sort_values("adjusted_retention_rate", ascending=False, na_position="last")
    return out
