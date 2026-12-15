"""第 3 步：防泄漏缺失处理 + 标准化 LASSO（L1）特征筛选 + 分层 K 折 AUC 交叉验证对比。"""
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


def _build_preprocessor(num_cols: list[str], cat_cols: list[str], add_missing_indicator: bool = False):
    transformers = []
    if num_cols:
        num_pipe = Pipeline([
            ("imputer", SimpleImputer(strategy="median", add_indicator=add_missing_indicator)),
            ("scaler", StandardScaler()),
        ])
        transformers.append(("num", num_pipe, num_cols))
    if cat_cols:
        cat_pipe = Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(drop="first", handle_unknown="ignore", sparse_output=False)),
        ])
        transformers.append(("cat", cat_pipe, cat_cols))
    return ColumnTransformer(transformers=transformers, remainder="drop")


def _extract_feature_names(pre: ColumnTransformer, num_cols: list[str], cat_cols: list[str]) -> list[str]:
    names = []
    if num_cols:
        imp = pre.named_transformers_["num"].named_steps["imputer"]
        names.extend(num_cols)
        if getattr(imp, "indicator_", None) is not None:
            for idx in imp.indicator_.features_:
                names.append(f"{num_cols[idx]}_missing")
    if cat_cols:
        ohe = pre.named_transformers_["cat"].named_steps["onehot"]
        names.extend(ohe.get_feature_names_out(cat_cols).tolist())
    return names


def _evaluate_cv_model(
    df: pd.DataFrame,
    target_col: str,
    num_cols: list[str],
    cat_cols: list[str],
    cv_folds: int,
    seed: int,
    c_grid: list[float],
    penalty: str = "l2",
    add_missing_indicator: bool = False,
) -> dict:
    """在严格分层 K 折交叉验证下挑选最优正则化参数并计算 Out-of-Fold AUC/PR-AUC/Brier。"""
    y = df[target_col].astype(int).to_numpy()
    X = df[num_cols + cat_cols].copy()
    # 清理全空列
    num_cols = [c for c in num_cols if X[c].notna().any()]
    cat_cols = [c for c in cat_cols if X[c].notna().any()]
    if not num_cols and not cat_cols:
        raise ValueError("没有可用预测特征，请检查 config.py 中的特征列设置。")

    min_class = int(min(np.sum(y == 0), np.sum(y == 1)))
    n_splits = max(2, min(cv_folds, min_class))
    skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=seed)

    best_auc = -1.0
    best_c = c_grid[0]
    best_oof = None

    for c_val in c_grid:
        oof = np.zeros(len(y), dtype=float)
        for tr_idx, va_idx in skf.split(X, y):
            pre = _build_preprocessor(num_cols, cat_cols, add_missing_indicator=add_missing_indicator)
            clf = LogisticRegression(
                penalty=penalty,
                C=c_val,
                solver="saga" if penalty == "l1" else "lbfgs",
                max_iter=3000,
                random_state=seed,
            )
            pipe = Pipeline([("pre", pre), ("clf", clf)])
            pipe.fit(X.iloc[tr_idx], y[tr_idx])
            oof[va_idx] = pipe.predict_proba(X.iloc[va_idx])[:, 1]
        auc = float(roc_auc_score(y, oof))
        if auc > best_auc:
            best_auc = auc
            best_c = c_val
            best_oof = oof

    # 用最优 C 在全样本拟合，提取标准化系数（用于 LASSO 筛选与风险打分）
    final_pre = _build_preprocessor(num_cols, cat_cols, add_missing_indicator=add_missing_indicator)
    final_clf = LogisticRegression(
        penalty=penalty,
        C=best_c,
        solver="saga" if penalty == "l1" else "lbfgs",
        max_iter=3000,
        random_state=seed,
    )
    final_pipe = Pipeline([("pre", final_pre), ("clf", final_clf)])
    final_pipe.fit(X, y)
    feat_names = _extract_feature_names(final_pipe.named_steps["pre"], num_cols, cat_cols)
    coefs = final_pipe.named_steps["clf"].coef_[0]

    fpr, tpr, _ = roc_curve(y, best_oof)
    return {
        "n_obs": len(y),
        "n_retained": int(y.sum()),
        "retention_rate": float(y.mean()),
        "best_C": best_c,
        "cv_folds": n_splits,
        "roc_auc": round(float(roc_auc_score(y, best_oof)), 4),
        "pr_auc": round(float(average_precision_score(y, best_oof)), 4),
        "brier": round(float(brier_score_loss(y, best_oof)), 4),
        "log_loss": round(float(log_loss(y, np.clip(best_oof, 1e-6, 1 - 1e-6))), 4),
        "oof_prob": best_oof,
        "fpr": fpr,
        "tpr": tpr,
        "feature_names": feat_names,
        "coefs": coefs,
        "pipeline": final_pipe,
        "used_num": num_cols,
        "used_cat": cat_cols,
    }


def run_lasso_and_cv(df: pd.DataFrame, survey_meta: dict, cfg) -> dict:
    """运行全员与问卷作答者双场景的嵌套模型交叉验证对比与 LASSO 特征筛选。"""
    valid = df.loc[df[cfg.TARGET_COL].notna()].copy()
    base_num = [c for c in getattr(cfg, "BASELINE_NUMERIC_COLS", []) if c in valid.columns]
    base_cat = [c for c in getattr(cfg, "BASELINE_CAT_COLS", []) if c in valid.columns]
    resp_flags = [c for c in survey_meta.get("response_flags", []) if c in valid.columns]
    comp_cols = [c for c in survey_meta.get("completion_cols", []) if c in valid.columns]
    surv_feats = [c for c in survey_meta.get("survey_feature_cols", []) if c in valid.columns]

    c_grid = list(getattr(cfg, "LASSO_C_GRID", [0.05, 0.1, 0.25, 0.5, 1.0, 2.0]))
    folds = int(getattr(cfg, "CV_FOLDS", 5))
    seed = int(getattr(cfg, "RANDOM_STATE", 2026))
    min_abs = float(getattr(cfg, "LASSO_MIN_ABS_COEF", 0.03))
    force_keep = set(getattr(cfg, "FORCE_KEEP_IN_FINAL", []))

    # --- 场景 A：全员样本（验证“加入问卷参与度与维度”是否提升整体预测力）---
    m1_full = _evaluate_cv_model(valid, cfg.TARGET_COL, base_num, base_cat, folds, seed, c_grid, penalty="l2", add_missing_indicator=True)
    m2_full = _evaluate_cv_model(valid, cfg.TARGET_COL, base_num + resp_flags + comp_cols, base_cat, folds, seed, c_grid, penalty="l2", add_missing_indicator=True)
    m3_full_lasso = _evaluate_cv_model(valid, cfg.TARGET_COL, base_num + resp_flags + comp_cols + surv_feats, base_cat, folds, seed, c_grid, penalty="l1", add_missing_indicator=True)

    # --- 场景 B：问卷作答者子样本（精准评估问卷可解释维度的增量价值 & LASSO 筛选）---
    resp_df = valid.loc[valid["any_survey_responded"] == 1].copy()
    m1_resp = None
    m2_resp_lasso = None
    lasso_table = pd.DataFrame()
    selected_survey_features = []
    selected_baseline_num = list(base_num)

    if len(resp_df) >= 20 and resp_df[cfg.TARGET_COL].nunique() == 2 and surv_feats:
        m1_resp = _evaluate_cv_model(resp_df, cfg.TARGET_COL, base_num, base_cat, folds, seed, c_grid, penalty="l2", add_missing_indicator=True)
        m2_resp_lasso = _evaluate_cv_model(resp_df, cfg.TARGET_COL, base_num + comp_cols + surv_feats, base_cat, folds, seed, c_grid, penalty="l1", add_missing_indicator=True)

        # 汇总 LASSO 筛选表（面向问卷作答者全特征）
        l_rows = []
        for fname, coef in zip(m2_resp_lasso["feature_names"], m2_resp_lasso["coefs"]):
            is_surv = fname in surv_feats or fname in comp_cols
            is_forced = fname in force_keep
            keep_flag = is_forced or (abs(coef) >= min_abs)
            l_rows.append({
                "feature": fname,
                "group": "survey" if is_surv else ("baseline_num" if fname in base_num else "baseline_cat_or_miss"),
                "lasso_std_coef": round(float(coef), 4),
                "abs_coef": round(float(abs(coef)), 4),
                "direction": "正向促留存 (+)" if coef > 0.001 else ("负向增流失 (-)" if coef < -0.001 else "被 LASSO 压缩归零"),
                "recommended": "Force Keep" if is_forced else ("Keep" if keep_flag else "Drop"),
            })
        lasso_table = pd.DataFrame(l_rows).sort_values("abs_coef", ascending=False)
        selected_survey_features = [
            r["feature"] for _, r in lasso_table.iterrows()
            if r["group"] == "survey" and r["recommended"] in {"Keep", "Force Keep"}
        ]
        selected_baseline_num = list(dict.fromkeys([
            *[c for c in base_num if c in force_keep],
            *[r["feature"] for _, r in lasso_table.iterrows()
              if r["group"] == "baseline_num" and r["recommended"] in {"Keep", "Force Keep"}],
        ]))
        # 兜底：若 LASSO 过严把所有问卷特征全压成 0，则按绝对值取前 2 个以便展示检验
        if not selected_survey_features and surv_feats:
            top_surv = lasso_table.loc[lasso_table["group"] == "survey"].head(2)["feature"].tolist()
            selected_survey_features = top_surv

    # 汇总交叉验证对比表
    comp_rows = [
        {
            "cohort": "Full Cohort (全员)",
            "model": "M1_Baseline_Only (仅入学/成绩/背景)",
            "n_obs": m1_full["n_obs"],
            "cv_folds": m1_full["cv_folds"],
            "best_C": m1_full["best_C"],
            "roc_auc": m1_full["roc_auc"],
            "delta_auc_vs_baseline": 0.0,
            "pr_auc": m1_full["pr_auc"],
            "brier_score": m1_full["brier"],
            "log_loss": m1_full["log_loss"],
        },
        {
            "cohort": "Full Cohort (全员)",
            "model": "M2_Baseline + Survey_Responded (加作答标记)",
            "n_obs": m2_full["n_obs"],
            "cv_folds": m2_full["cv_folds"],
            "best_C": m2_full["best_C"],
            "roc_auc": m2_full["roc_auc"],
            "delta_auc_vs_baseline": round(m2_full["roc_auc"] - m1_full["roc_auc"], 4),
            "pr_auc": m2_full["pr_auc"],
            "brier_score": m2_full["brier"],
            "log_loss": m2_full["log_loss"],
        },
        {
            "cohort": "Full Cohort (全员)",
            "model": "M3_Full_LASSO (基线 + 作答标记 + 问卷维度)",
            "n_obs": m3_full_lasso["n_obs"],
            "cv_folds": m3_full_lasso["cv_folds"],
            "best_C": m3_full_lasso["best_C"],
            "roc_auc": m3_full_lasso["roc_auc"],
            "delta_auc_vs_baseline": round(m3_full_lasso["roc_auc"] - m1_full["roc_auc"], 4),
            "pr_auc": m3_full_lasso["pr_auc"],
            "brier_score": m3_full_lasso["brier"],
            "log_loss": m3_full_lasso["log_loss"],
        },
    ]
    if m1_resp is not None and m2_resp_lasso is not None:
        comp_rows.extend([
            {
                "cohort": "Survey Respondents (问卷作答者)",
                "model": "R1_Baseline_Only (仅入学/成绩/背景)",
                "n_obs": m1_resp["n_obs"],
                "cv_folds": m1_resp["cv_folds"],
                "best_C": m1_resp["best_C"],
                "roc_auc": m1_resp["roc_auc"],
                "delta_auc_vs_baseline": 0.0,
                "pr_auc": m1_resp["pr_auc"],
                "brier_score": m1_resp["brier"],
                "log_loss": m1_resp["log_loss"],
            },
            {
                "cohort": "Survey Respondents (问卷作答者)",
                "model": "R2_Baseline + Survey_Dims (LASSO 筛选)",
                "n_obs": m2_resp_lasso["n_obs"],
                "cv_folds": m2_resp_lasso["cv_folds"],
                "best_C": m2_resp_lasso["best_C"],
                "roc_auc": m2_resp_lasso["roc_auc"],
                "delta_auc_vs_baseline": round(m2_resp_lasso["roc_auc"] - m1_resp["roc_auc"], 4),
                "pr_auc": m2_resp_lasso["pr_auc"],
                "brier_score": m2_resp_lasso["brier"],
                "log_loss": m2_resp_lasso["log_loss"],
            },
        ])

    # 计算校准十分位表（基于全员 M3 Out-of-Fold 预测概率）
    cal_df = pd.DataFrame({
        "observed": valid[cfg.TARGET_COL].astype(int).to_numpy(),
        "predicted": m3_full_lasso["oof_prob"],
    })
    cal_df["decile"] = pd.qcut(cal_df["predicted"], q=min(10, max(3, len(cal_df) // 25)), duplicates="drop")
    calibration_table = (
        cal_df.groupby("decile", observed=True)
        .agg(n=("observed", "size"), mean_pred_retention=("predicted", "mean"), actual_retention=("observed", "mean"))
        .reset_index()
    )
    calibration_table["decile"] = calibration_table["decile"].astype(str)
    calibration_table["gap_pp"] = ((calibration_table["actual_retention"] - calibration_table["mean_pred_retention"]) * 100.0).round(2)
    calibration_table["mean_pred_retention"] = calibration_table["mean_pred_retention"].round(4)
    calibration_table["actual_retention"] = calibration_table["actual_retention"].round(4)

    return {
        "cv_comparison": pd.DataFrame(comp_rows),
        "lasso_table": lasso_table,
        "selected_survey_features": selected_survey_features,
        "selected_baseline_num": selected_baseline_num,
        "m1_full": m1_full,
        "m2_full": m2_full,
        "m3_full_lasso": m3_full_lasso,
        "m1_resp": m1_resp,
        "m2_resp_lasso": m2_resp_lasso,
        "calibration_table": calibration_table,
        "valid_index": valid.index,
    }
