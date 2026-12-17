"""Unified CLI entrypoint for downstream student retention modeling (--demo / --check / --merge-only / full run)."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
import time
import numpy as np
import pandas as pd

PROJECT = Path(__file__).resolve().parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))


def load_config(config_path: Path):
    spec = spec_from_file_location("_retention_config", config_path)
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_check(cfg) -> int:
    from src.step1_merge import resolve_path

    print(f"=== Retention Modeling Preflight Check: {PROJECT.name} ===")
    errors = []
    for pkg in ("pandas", "numpy", "scipy", "openpyxl", "statsmodels", "sklearn", "matplotlib"):
        try:
            __import__(pkg)
        except ImportError:
            errors.append(f"Missing Python dependency: {pkg} (install via: pip install -r requirements.txt)")

    ep = resolve_path(cfg.PROJECT, cfg.ENROLLMENT_FILE, "data")
    if not ep.is_file():
        errors.append(f"Official enrollment table not found: {ep}")
    else:
        print(f"  [OK]   Enrollment base table ready: {ep}")

    for idx, src in enumerate(getattr(cfg, "SURVEY_SOURCES", []), start=1):
        sp = resolve_path(cfg.PROJECT, src["path"], "data")
        if not sp.is_file():
            errors.append(f"Survey source #{idx} (prefix={src['prefix']}) not found: {sp}")
        else:
            print(f"  [OK]   Survey table [{src['prefix']}] ready: {sp}")

    if errors:
        for e in errors:
            print(f"  [FAIL] {e}")
        print("-" * 50)
        print(f"[FAIL] Preflight failed with {len(errors)} error(s).")
        return 1
    print("-" * 50)
    print("[PASS] All preflight checks passed. Ready to run: python run_retention.py")
    return 0


def generate_demo_data(demo_dir: Path):
    """Generate a synthetic 2-cohort (600-student) enrollment panel + Stage 12 survey tables."""
    rng = np.random.default_rng(2026)
    demo_dir.mkdir(parents=True, exist_ok=True)

    enroll_parts = []
    survey_paths = []
    schools = ["Business", "Health", "Arts", "Education", "SmallHonors"]
    school_probs = [0.34, 0.30, 0.22, 0.135, 0.005]  # SmallHonors tiny for MASK_N demo

    for year in (2025, 2026):
        n = 300
        ppids = [f"00{year % 100}{1000 + i}" for i in range(n)]
        school = rng.choice(schools, size=n, p=school_probs)
        first_gen = rng.binomial(1, 0.36, n)
        res_comm = rng.choice(["Resident", "Commuter"], size=n, p=[0.65, 0.35])
        hs_gpa = np.round(np.clip(rng.normal(3.15, 0.45, n), 1.9, 4.0), 2)
        term1_gpa = np.round(np.clip(hs_gpa * 0.72 + rng.normal(0.75, 0.45, n), 1.0, 4.0), 2)
        credits = rng.choice([12, 15, 16, 18], size=n, p=[0.15, 0.50, 0.25, 0.10]).astype(float)
        unmet = np.round(np.clip(rng.normal(6.5, 4.0, n), 0, 22), 1)
        # Inject ~8% baseline missingness
        hs_gpa[rng.random(n) < 0.08] = np.nan

        # Synthetic survey composites
        acad = np.round(np.clip(3.2 + 0.35 * (term1_gpa - 3.0) + rng.normal(0, 0.85, n), 1.0, 5.0), 3)
        belong = np.round(np.clip(3.1 + 0.3 * (res_comm == "Resident") + rng.normal(0, 0.9, n), 1.0, 5.0), 3)
        fin_ok = np.round(np.clip(3.3 - 0.12 * unmet + rng.normal(0, 0.85, n), 1.0, 5.0), 3)
        clubs = rng.poisson(1.2, n).astype(float)
        noise_dim = np.round(rng.normal(3.0, 0.9, n), 3)  # Noise feature for LASSO check

        # Modest non-response bias
        p_resp = 1.0 / (1.0 + np.exp(-(0.7 + 0.45 * (term1_gpa - 2.8))))
        responded = rng.binomial(1, p_resp)

        # Retention outcome probability
        school_eff = np.where(school == "Health", 0.35, np.where(school == "Arts", -0.20, 0.0))
        logit = (
            0.95 + 0.85 * (term1_gpa - 2.6) + 0.55 * (acad - 3.0) + 0.50 * (belong - 3.0)
            + 0.25 * (fin_ok - 3.0) - 0.06 * unmet + 0.55 * responded - 0.25 * first_gen + school_eff
        )
        retained = rng.binomial(1, 1.0 / (1.0 + np.exp(-logit)))

        enroll_parts.append(pd.DataFrame({
            "ppid": ppids,
            "cohort_year": year,
            "hs_gpa": hs_gpa,
            "term1_gpa": term1_gpa,
            "credits_attempted": credits,
            "unmet_need_k": unmet,
            "first_gen": first_gen,
            "res_comm": res_comm,
            "school": school,
            "retained_next_fall": retained,
        }))

        mask = responded == 1
        surv_df = pd.DataFrame({
            "ppid": np.array(ppids)[mask],
            "survey_year": year,
            "survey_answered_n": rng.integers(14, 21, int(mask.sum())),
            "survey_completion_rate": np.round(rng.uniform(0.70, 1.0, int(mask.sum())), 3),
            "dim_academic_support": acad[mask],
            "dim_campus_belonging": belong[mask],
            "dim_financial_comfort": fin_ok[mask],
            "dim_parking_noise": noise_dim[mask],
            "multi_cnt_clubs": clubs[mask],
        })
        sp = demo_dir / f"demo_survey_{year}_12_student_regression_ready.xlsx"
        with pd.ExcelWriter(sp, engine="openpyxl") as w:
            surv_df.to_excel(w, sheet_name="Student_Features", index=False)
        survey_paths.append((year, sp))

    enroll_all = pd.concat(enroll_parts, ignore_index=True)
    ep = demo_dir / "demo_enrollment_retention_2025_2026.xlsx"
    enroll_all.to_excel(ep, index=False)
    return ep, survey_paths


def execute_pipeline(cfg, merge_only: bool = False) -> int:
    from src.step1_merge import merge_enrollment_and_surveys
    from src.step2_eda_missing import analyze_respondent_bias, build_missingness_summary
    from src.step3_lasso_cv import run_lasso_and_cv
    from src.step4_logit_interpret import run_interpretable_models
    from src.step5_school_compare import compare_schools
    from src.step6_export_report import export_all_outputs

    t0 = time.perf_counter()
    print("[1/6] Merging official enrollment panel with survey feature tables...", flush=True)
    merged, audit_df, survey_meta = merge_enrollment_and_surveys(cfg)
    print(f"      ✓ Merged: total rows={len(merged)}, respondents={int(merged['any_survey_responded'].sum())} ({merged['any_survey_responded'].mean():.1%})")

    print("[2/6] Running non-response bias checks and missingness profile...", flush=True)
    bias_df = analyze_respondent_bias(merged, cfg)
    check_cols = [
        *getattr(cfg, "BASELINE_NUMERIC_COLS", []),
        *getattr(cfg, "BASELINE_CAT_COLS", []),
        *survey_meta.get("completion_cols", []),
        *survey_meta.get("survey_feature_cols", []),
    ]
    miss_df = build_missingness_summary(merged, check_cols)
    if merge_only:
        out_dir = cfg.PROJECT / "output"
        out_dir.mkdir(parents=True, exist_ok=True)
        merged.to_csv(out_dir / "merged_student_panel.csv", index=False, encoding="utf-8-sig")
        audit_df.to_csv(out_dir / "merge_audit.csv", index=False, encoding="utf-8-sig")
        bias_df.to_csv(out_dir / "respondent_bias.csv", index=False, encoding="utf-8-sig")
        print(f"      ✓ --merge-only complete; exported to {out_dir}")
        return 0

    print("[3/6] Running stratified K-fold CV (Baseline vs. +Response vs. +Survey LASSO)...", flush=True)
    cv_res = run_lasso_and_cv(merged, survey_meta, cfg)
    print(f"      ✓ Full Cohort ROC-AUC: Baseline={cv_res['m1_full']['roc_auc']:.3f} → Full LASSO={cv_res['m3_full_lasso']['roc_auc']:.3f}")
    if cv_res["m2_resp_lasso"] is not None:
        print(f"      ✓ Respondents ROC-AUC: Baseline={cv_res['m1_resp']['roc_auc']:.3f} → +Survey={cv_res['m2_resp_lasso']['roc_auc']:.3f}")

    print("[4/6] Fitting interpretable logistic regression (OR, AME pp, VIF)...", flush=True)
    logit_res = run_interpretable_models(merged, survey_meta, cv_res, cfg)
    print(f"      ✓ Respondent model usable={logit_res['resp_diag'].get('usable')}, McFadden R²={logit_res['resp_diag'].get('mcfadden_r2')}, max_VIF={logit_res['resp_diag'].get('max_vif')}")

    print("[5/6] Comparing raw vs. covariate-standardized retention across schools...", flush=True)
    school_df = compare_schools(merged, survey_meta, cfg)
    print(f"      ✓ Summarized {len(school_df)} school(s)/group(s) (cells with n < {getattr(cfg, 'MASK_N', 5)} masked)")

    print("[6/6] Exporting multi-sheet Excel report, internal risk tiers & charts...", flush=True)
    outputs = export_all_outputs(merged, audit_df, bias_df, miss_df, cv_res, logit_res, school_df, cfg)
    print(f"\n=== Retention Modeling Pipeline Complete ({time.perf_counter() - t0:.2f}s) ===")
    print(f"  - Modeling report  : {outputs['report_xlsx']}")
    print(f"  - Merged panel CSV : {outputs['merged_csv']}")
    if outputs["risk_xlsx"]:
        print(f"  - Internal risk list: {outputs['risk_xlsx']}  (INTERNAL advising use only)")
    print(f"  - Diagnostic charts: {len(outputs['charts'])} PNG(s) under output/charts/")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Downstream student retention modeling")
    parser.add_argument("--config", default="config.py", help="Path to config file (default: config.py)")
    parser.add_argument("--check", action="store_true", help="Preflight check for dependencies and input files")
    parser.add_argument("--merge-only", action="store_true", help="Run merge and non-response bias check only")
    parser.add_argument("--demo", action="store_true", help="Generate synthetic 2-cohort (600-student) data and run the full pipeline")
    args = parser.parse_args()

    cfg = load_config(PROJECT / args.config)

    if args.demo:
        demo_data_dir = PROJECT / "data" / "_demo"
        ep, s_paths = generate_demo_data(demo_data_dir)
        cfg.ENROLLMENT_FILE = str(ep)
        cfg.COHORT_YEAR_COL = "cohort_year"
        cfg.SURVEY_SOURCES = [
            {
                "prefix": "entry_survey",
                "path": str(sp),
                "sheet": "Student_Features",
                "id_col": "ppid",
                "year_col": "survey_year",
                "keep_cols": None,
            }
            for _, sp in s_paths
        ]
        print(f"Generated synthetic 2-cohort x 300-student demo data in {demo_data_dir}; running pipeline...\n")
        raise SystemExit(execute_pipeline(cfg, merge_only=False))

    if args.check:
        raise SystemExit(run_check(cfg))

    raise SystemExit(execute_pipeline(cfg, merge_only=args.merge_only))


if __name__ == "__main__":
    main()
