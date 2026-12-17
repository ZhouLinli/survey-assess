"""Step 6: Export multi-sheet Excel report, internal risk tiers, and 4 PNG charts."""
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
import numpy as np
import pandas as pd


def _write_excel_atomic(path: Path, sheets: dict[str, pd.DataFrame], text_cols: tuple[str, ...] = ("ppid",)):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".xlsx", delete=False) as f:
        temp = Path(f.name)
    try:
        with pd.ExcelWriter(temp, engine="openpyxl") as writer:
            header_fill = PatternFill(start_color="13294B", end_color="13294B", fill_type="solid")
            header_font = Font(color="FFFFFF", bold=True)
            for sname, frame in sheets.items():
                if frame is None:
                    continue
                frame.to_excel(writer, sheet_name=sname[:31], index=False)
                ws = writer.sheets[sname[:31]]
                ws.freeze_panes = "A2"
                for idx, col in enumerate(frame.columns, start=1):
                    cell = ws.cell(row=1, column=idx)
                    cell.fill = header_fill
                    cell.font = header_font
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                    if col in text_cols:
                        for r in range(2, len(frame) + 2):
                            ws.cell(row=r, column=idx).number_format = "@"
                    width = max([len(str(col))] + [len(str(v)) for v in frame[col].head(25).tolist()])
                    ws.column_dimensions[get_column_letter(idx)].width = min(max(width + 3, 12), 44)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def _build_internal_risk_table(df: pd.DataFrame, cv_res: dict, cfg) -> pd.DataFrame:
    """Build internal advising risk list from full-cohort LASSO OOF probabilities."""
    valid = df.loc[cv_res["valid_index"]].copy()
    m3 = cv_res["m3_full_lasso"]
    prob_ret = m3["oof_prob"]
    prob_drop = 1.0 - prob_ret

    high_t = float(getattr(cfg, "HIGH_RISK_DROPOUT_PROB", 0.35))
    med_t = float(getattr(cfg, "MED_RISK_DROPOUT_PROB", 0.20))
    tiers = np.where(prob_drop >= high_t, "High Risk", np.where(prob_drop >= med_t, "Medium Risk", "Low Risk"))

    # Feature contributions
    pipe = m3["pipeline"]
    X_used = valid[m3["used_num"] + m3["used_cat"]]
    X_trans = pipe.named_steps["pre"].transform(X_used)
    coefs = m3["coefs"]
    fnames = m3["feature_names"]
    contribs = X_trans * coefs[None, :]

    top_drivers = []
    for i in range(len(valid)):
        row_c = contribs[i]
        # Top 3 risk drivers
        neg_idx = np.argsort(row_c)[:3]
        drivers = [f"{fnames[j]} ({row_c[j]:+.2f})" for j in neg_idx if row_c[j] < -0.05]
        top_drivers.append("; ".join(drivers) if drivers else "No dominant single risk factor")

    keep_meta = [c for c in [cfg.ID_COL, getattr(cfg, "COHORT_YEAR_COL", None), getattr(cfg, "SCHOOL_COL", None),
                             "any_survey_responded", cfg.TARGET_COL] if c and c in valid.columns]
    out = valid[keep_meta].copy()
    out["pred_retention_prob"] = np.round(prob_ret, 4)
    out["pred_dropout_risk"] = np.round(prob_drop, 4)
    out["risk_tier"] = tiers
    out["top_risk_drivers"] = top_drivers
    return out.sort_values("pred_dropout_risk", ascending=False)


def _save_diagnostic_charts(charts_dir: Path, cv_res: dict, logit_res: dict, school_df: pd.DataFrame, cfg) -> list[Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    charts_dir.mkdir(parents=True, exist_ok=True)
    saved = []

    # Chart 1: ROC
    fig, ax = plt.subplots(figsize=(6.8, 5.2))
    m1, m2, m3 = cv_res["m1_full"], cv_res["m2_full"], cv_res["m3_full_lasso"]
    ax.plot(m1["fpr"], m1["tpr"], label=f"M1 Baseline Only (AUC={m1['roc_auc']:.3f})", lw=2, color="#7f8c8d")
    ax.plot(m2["fpr"], m2["tpr"], label=f"M2 + Survey Responded (AUC={m2['roc_auc']:.3f})", lw=2, color="#69b3e7")
    ax.plot(m3["fpr"], m3["tpr"], label=f"M3 Full + Survey Dims (AUC={m3['roc_auc']:.3f})", lw=2.5, color="#13294b")
    ax.plot([0, 1], [0, 1], "--", color="#bdc3c7", lw=1)
    ax.set_xlabel("False Positive Rate (1 - Specificity)")
    ax.set_ylabel("True Positive Rate (Sensitivity)")
    ax.set_title("Cross-Validated ROC Comparison (Full Cohort)")
    ax.legend(loc="lower right", frameon=True)
    ax.grid(alpha=0.25)
    p1 = charts_dir / "01_roc_comparison.png"
    fig.tight_layout(); fig.savefig(p1, dpi=180); plt.close(fig)
    saved.append(p1)

    # Chart 2: Calibration
    cal = cv_res["calibration_table"]
    if not cal.empty:
        fig, ax = plt.subplots(figsize=(6.2, 5.0))
        ax.plot([0, 1], [0, 1], "--", color="#95a5a6", label="Perfect Calibration")
        ax.plot(cal["mean_pred_retention"], cal["actual_retention"], "o-", color="#13294b", lw=2, ms=6, label="M3 Full LASSO (OOF)")
        ax.set_xlim(0, 1); ax.set_ylim(0, 1)
        ax.set_xlabel("Mean Predicted Retention Probability")
        ax.set_ylabel("Observed Retention Rate")
        ax.set_title("Calibration Plot by Predicted Risk Decile")
        ax.legend(loc="upper left")
        ax.grid(alpha=0.25)
        p2 = charts_dir / "02_calibration_curve.png"
        fig.tight_layout(); fig.savefig(p2, dpi=180); plt.close(fig)
        saved.append(p2)

    # Chart 3: OR Forest
    rtbl = logit_res.get("resp_table")
    if rtbl is not None and not rtbl.empty:
        plot_df = rtbl.loc[(rtbl["term"] != "const") & rtbl["odds_ratio"].notna() & (rtbl["se"] < 5) & (rtbl["or_ci_upper"] <= 50)].copy()
        if not plot_df.empty:
            plot_df = plot_df.iloc[::-1]
            fig, ax = plt.subplots(figsize=(7.5, max(3.6, 0.45 * len(plot_df) + 1.4)))
            y_pos = np.arange(len(plot_df))
            ors = plot_df["odds_ratio"].to_numpy()
            lo = np.clip(ors - plot_df["or_ci_lower"].to_numpy(), 0, None)
            hi = np.clip(plot_df["or_ci_upper"].to_numpy() - ors, 0, None)
            colors = ["#13294b" if p < 0.05 else "#95a5a6" for p in plot_df["p_value"]]
            ax.axvline(1.0, color="#da291c", linestyle="--", lw=1.2)
            for idx_r in range(len(plot_df)):
                ax.errorbar(ors[idx_r], y_pos[idx_r], xerr=[[lo[idx_r]], [hi[idx_r]]],
                            fmt="o", color=colors[idx_r], ecolor=colors[idx_r], capsize=4, lw=1.8)
            ax.set_yticks(y_pos)
            ax.set_yticklabels(plot_df["term"].tolist())
            ax.set_xlabel("Odds Ratio (95% CI) — Dark Blue: p < 0.05")
            ax.set_title("Interpretable Retention Predictors (Survey Respondents)")
            ax.grid(axis="x", alpha=0.25)
            p3 = charts_dir / "03_odds_ratio_forest.png"
            fig.tight_layout(); fig.savefig(p3, dpi=180); plt.close(fig)
            saved.append(p3)

    # Chart 4: School Retention
    school_col = getattr(cfg, "SCHOOL_COL", None)
    if school_df is not None and not school_df.empty and school_col in school_df.columns:
        splot = school_df.loc[school_df["raw_retention_rate"].notna()].copy()
        if len(splot) >= 2:
            fig, ax = plt.subplots(figsize=(7.2, max(3.8, 0.55 * len(splot) + 1.5)))
            y_pos = np.arange(len(splot))
            h = 0.35
            ax.barh(y_pos + h / 2, splot["raw_retention_rate"] * 100, height=h, color="#69b3e7", label="Raw Retention (%)")
            if splot["adjusted_retention_rate"].notna().any():
                ax.barh(y_pos - h / 2, splot["adjusted_retention_rate"].fillna(0) * 100, height=h, color="#13294b", label="Adjusted Standardized Retention (%)")
            ax.set_yticks(y_pos)
            ax.set_yticklabels([f"{r[school_col]} (n={int(r['n_students'])})" for _, r in splot.iterrows()])
            ax.set_xlim(0, 105)
            ax.set_xlabel("Retention Rate (%)")
            ax.set_title(f"Retention Comparison by {school_col}: Raw vs Covariate-Adjusted")
            ax.legend(loc="lower right")
            ax.grid(axis="x", alpha=0.25)
            p4 = charts_dir / "04_school_retention_comparison.png"
            fig.tight_layout(); fig.savefig(p4, dpi=180); plt.close(fig)
            saved.append(p4)

    return saved


def export_all_outputs(
    merged: pd.DataFrame,
    audit_df: pd.DataFrame,
    bias_df: pd.DataFrame,
    miss_df: pd.DataFrame,
    cv_res: dict,
    logit_res: dict,
    school_df: pd.DataFrame,
    cfg,
) -> dict:
    """Write summary Excel, merged CSV, optional risk list, and charts."""
    out_dir = cfg.PROJECT / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Executive_Summary
    cv_tbl = cv_res["cv_comparison"]
    m1_auc = cv_res["m1_full"]["roc_auc"]
    m3_auc = cv_res["m3_full_lasso"]["roc_auc"]
    resp_diag = logit_res.get("resp_diag", {})
    summary_rows = [
        {"section": "Sample Size", "metric": "Valid Cohort Students (Non-Null Outcome)", "value": cv_res["m1_full"]["n_obs"], "note": f"Overall retention rate: {cv_res['m1_full']['retention_rate']:.1%}"},
        {"section": "Survey Match", "metric": "Students Responding to >= 1 Survey", "value": int(merged["any_survey_responded"].sum()), "note": f"Match rate: {merged['any_survey_responded'].mean():.1%}"},
        {"section": "Predictive CV", "metric": "M1 Baseline ROC-AUC", "value": m1_auc, "note": "Institutional baseline controls only"},
        {"section": "Predictive CV", "metric": "M3 Full LASSO ROC-AUC", "value": m3_auc, "note": f"Delta vs. baseline: {m3_auc - m1_auc:+.4f}"},
        {"section": "Interpretable Logit", "metric": "Respondent Logit McFadden R²", "value": resp_diag.get("mcfadden_r2", np.nan), "note": f"usable={resp_diag.get('usable')}, max_VIF={resp_diag.get('max_vif')}"},
        {"section": "LASSO Screening", "metric": "Selected Survey Predictors", "value": ", ".join(cv_res.get("selected_survey_features", [])) or "None", "note": "See LASSO_Screening and Logit_Respondents sheets"},
    ]
    exec_df = pd.DataFrame(summary_rows)

    sheets = {
        "Executive_Summary": exec_df,
        "Merge_Audit": audit_df,
        "Respondent_Bias": bias_df,
        "Missingness_Report": miss_df,
        "CV_Model_Comparison": cv_tbl,
        "LASSO_Screening": cv_res["lasso_table"],
        "Logit_Full_Cohort": logit_res["full_table"],
        "Logit_Respondents": logit_res["resp_table"],
        "School_Comparison": school_df,
        "Calibration_Deciles": cv_res["calibration_table"],
    }
    report_xlsx = out_dir / "retention_model_report.xlsx"
    _write_excel_atomic(report_xlsx, sheets, text_cols=(cfg.ID_COL,))

    # Merged CSV
    merged_csv = out_dir / "merged_student_panel.csv"
    merged.to_csv(merged_csv, index=False, encoding="utf-8-sig")

    risk_xlsx = None
    if getattr(cfg, "EXPORT_INTERNAL_RISK_SCORES", True):
        risk_df = _build_internal_risk_table(merged, cv_res, cfg)
        risk_xlsx = out_dir / "student_risk_scores_INTERNAL.xlsx"
        _write_excel_atomic(risk_xlsx, {"Student_Risk_Scores_INTERNAL": risk_df}, text_cols=(cfg.ID_COL,))

    chart_paths = _save_diagnostic_charts(out_dir / "charts", cv_res, logit_res, school_df, cfg)
    return {
        "report_xlsx": report_xlsx,
        "merged_csv": merged_csv,
        "risk_xlsx": risk_xlsx,
        "charts": chart_paths,
    }
