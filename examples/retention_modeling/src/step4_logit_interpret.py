"""Step 4: Interpretable logistic regression (OR, 95% CI, AME pp, VIF)."""
import warnings
import numpy as np
import pandas as pd
import statsmodels.api as sm


def _compute_vif_matrix(X_no_const: pd.DataFrame) -> dict[str, float]:
    cols = list(X_no_const.columns)
    if len(cols) < 2:
        return {c: 1.0 for c in cols}
    arr = X_no_const.to_numpy(dtype=float)
    stds = arr.std(axis=0, ddof=0)
    ok = stds > 1e-10
    valid_cols = [c for c, flag in zip(cols, ok) if flag]
    if len(valid_cols) < 2:
        return {c: 1.0 for c in cols}
    Z = (arr[:, ok] - arr[:, ok].mean(axis=0)) / stds[ok]
    corr = np.corrcoef(Z, rowvar=False)
    corr = np.nan_to_num(corr, nan=0.0)
    np.fill_diagonal(corr, 1.0)
    inv = np.linalg.pinv(corr + np.eye(len(valid_cols)) * 1e-8)
    vifs = np.diag(inv)
    return {c: round(float(min(max(v, 1.0), 999.0)), 2) for c, v in zip(valid_cols, vifs)}


def fit_interpretable_logit(
    df: pd.DataFrame,
    target_col: str,
    num_cols: list[str],
    cat_cols: list[str],
    missing_ind_min_rate: float = 0.05,
) -> tuple[pd.DataFrame, dict, object | None, pd.DataFrame | None]:
    """Fit interpretable binomial GLM with OR, 95% CI, AME, and VIF."""
    sub = df.loc[df[target_col].notna()].copy()
    use_num = [c for c in num_cols if c in sub.columns and sub[c].nunique(dropna=True) > 1]
    use_cat = [c for c in cat_cols if c in sub.columns and sub[c].nunique(dropna=True) > 1]

    if not use_num and not use_cat:
        return pd.DataFrame(), {"usable": False, "reason": "No usable predictors"}, None, None

    X_parts = []
    for c in use_num:
        s = pd.to_numeric(sub[c], errors="coerce")
        miss_rate = float(s.isna().mean())
        if miss_rate >= missing_ind_min_rate and s.notna().any():
            X_parts.append(s.fillna(s.median()).rename(c))
            X_parts.append(s.isna().astype(float).rename(f"{c}_missing"))
        else:
            X_parts.append(s.rename(c))

    folded_notes = []
    for c in use_cat:
        s = sub[c].astype("string").str.strip()
        s = s.fillna("Missing") if s.isna().mean() >= missing_ind_min_rate else s
        # Collapse rare levels
        y_tmp = sub[target_col]
        vc = s.value_counts(dropna=True)
        rare_levels = []
        for lvl, cnt in vc.items():
            lvl_y = y_tmp.loc[s == lvl].dropna()
            if cnt < 10 or lvl_y.nunique() < 2:
                rare_levels.append(lvl)
        if rare_levels and len(vc) - len(rare_levels) >= 1:
            s = s.where(~s.isin(rare_levels), "Other_Small")
            folded_notes.append(f"{c}:{rare_levels}->Other_Small")
            # Merge tiny Other_Small
            os_y = y_tmp.loc[s == "Other_Small"].dropna()
            if len(os_y) < 10 or os_y.nunique() < 2:
                ref_lvl = vc.drop(labels=rare_levels, errors="ignore").index[0]
                s = s.where(s != "Other_Small", ref_lvl)
        dummies = pd.get_dummies(s, prefix=c, drop_first=True, dtype=float)
        if not dummies.empty:
            X_parts.append(dummies)

    X = pd.concat(X_parts, axis=1)
    y = sub[target_col].astype(float)
    valid_mask = X.notna().all(axis=1) & y.notna()
    X = X.loc[valid_mask].copy()
    y = y.loc[valid_mask].copy()

    # Drop constants
    X = X.loc[:, X.nunique() > 1]
    if len(y) < 20 or y.nunique() < 2 or X.empty:
        return pd.DataFrame(), {"usable": False, "reason": "Insufficient sample size or single outcome value", "n_obs": len(y)}, None, None

    # Ensure full rank
    kept_cols = []
    for col in X.columns:
        cand = X[kept_cols + [col]].to_numpy(dtype=float)
        if np.linalg.matrix_rank(cand) > len(kept_cols):
            kept_cols.append(col)
    X = X[kept_cols]

    vifs = _compute_vif_matrix(X)
    X_const = sm.add_constant(X, has_constant="add")

    with warnings.catch_warnings(record=True) as wlist:
        warnings.simplefilter("always")
        model = sm.GLM(y, X_const, family=sm.families.Binomial())
        fit = model.fit(maxiter=100, tol=1e-10)

    warn_txt = " | ".join(str(w.message) for w in wlist)
    finite = bool(np.isfinite(fit.params).all() and np.isfinite(fit.bse).all())
    sep_alert = "separation" in warn_txt.lower() or "converg" in warn_txt.lower()
    num_alert = bool(np.abs(fit.params).max() > 10 or fit.bse.max() > 10)
    usable = bool(fit.converged and finite and not sep_alert and not num_alert)

    # AME in percentage points
    pred_p = fit.predict(X_const).to_numpy()
    avg_slope_factor = float(np.mean(pred_p * (1.0 - pred_p)))

    rows = []
    conf = fit.conf_int(alpha=0.05)
    for term in fit.params.index:
        beta = float(fit.params[term])
        se = float(fit.bse[term])
        lo = float(conf.loc[term, 0])
        hi = float(conf.loc[term, 1])
        pval = float(fit.pvalues[term])
        is_const = term == "const"
        ame_pp = np.nan if is_const else round(avg_slope_factor * beta * 100.0, 2)
        sig = "***" if pval < 0.001 else ("**" if pval < 0.01 else ("*" if pval < 0.05 else ""))
        rows.append({
            "term": term,
            "beta": round(beta, 4),
            "se": round(se, 4),
            "odds_ratio": np.nan if is_const else round(float(np.exp(np.clip(beta, -20, 20))), 3),
            "or_ci_lower": np.nan if is_const else round(float(np.exp(np.clip(lo, -20, 20))), 3),
            "or_ci_upper": np.nan if is_const else round(float(np.exp(np.clip(hi, -20, 20))), 3),
            "ame_pp": ame_pp,
            "p_value": round(pval, 5),
            "sig": sig,
            "vif": np.nan if is_const else vifs.get(term, np.nan),
            "plain_interpretation": (
                "Intercept" if is_const else (
                    f"Holding other predictors constant, +1 unit associates with {ame_pp:+.1f} pp in retention probability (OR={np.exp(np.clip(beta,-20,20)):.2f})"
                )
            ),
        })

    # Pseudo-R2 (McFadden)
    null_p = float(y.mean())
    null_ll = float(np.sum(y * np.log(null_p) + (1 - y) * np.log(1 - null_p)))
    mcfadden_r2 = 1.0 - float(fit.llf) / null_ll if null_ll != 0 else np.nan

    diag = {
        "n_obs": len(y),
        "n_retained": int(y.sum()),
        "retention_rate": round(float(y.mean()), 4),
        "converged": bool(fit.converged),
        "usable": usable,
        "mcfadden_r2": round(mcfadden_r2, 4) if pd.notna(mcfadden_r2) else np.nan,
        "aic": round(float(fit.aic), 2),
        "max_vif": round(max(vifs.values()), 2) if vifs else 1.0,
        "warnings": " | ".join(x for x in [warn_txt, "; ".join(folded_notes)] if x),
    }
    return pd.DataFrame(rows), diag, fit, X_const


def run_interpretable_models(df: pd.DataFrame, survey_meta: dict, cv_res: dict, cfg) -> dict:
    """Fit full-cohort and respondent-only interpretable logit models."""
    base_num = [c for c in getattr(cfg, "BASELINE_NUMERIC_COLS", []) if c in df.columns]
    base_cat = [c for c in getattr(cfg, "BASELINE_CAT_COLS", []) if c in df.columns]
    resp_flags = [c for c in survey_meta.get("response_flags", []) if c in df.columns]
    miss_min = float(getattr(cfg, "MISSING_INDICATOR_MIN_RATE", 0.05))

    # Model A: Full Cohort
    full_tbl, full_diag, full_fit, full_X = fit_interpretable_logit(
        df, cfg.TARGET_COL, num_cols=base_num + resp_flags, cat_cols=base_cat, missing_ind_min_rate=miss_min
    )

    # Model B: Respondents
    resp_df = df.loc[df["any_survey_responded"] == 1].copy()
    manual = list(getattr(cfg, "MANUAL_FINAL_FEATURES", []))
    if manual:
        resp_num = [c for c in manual if c in resp_df.columns and c not in base_cat]
        resp_cat = [c for c in manual if c in base_cat]
    else:
        resp_num = list(dict.fromkeys([
            *cv_res.get("selected_baseline_num", base_num),
            *cv_res.get("selected_survey_features", []),
        ]))
        resp_cat = base_cat

    resp_tbl, resp_diag, resp_fit, resp_X = fit_interpretable_logit(
        resp_df, cfg.TARGET_COL, num_cols=resp_num, cat_cols=resp_cat, missing_ind_min_rate=miss_min
    )
    return {
        "full_table": full_tbl,
        "full_diag": full_diag,
        "full_fit": full_fit,
        "resp_table": resp_tbl,
        "resp_diag": resp_diag,
        "resp_fit": resp_fit,
        "resp_features_num": resp_num,
        "resp_features_cat": resp_cat,
    }
