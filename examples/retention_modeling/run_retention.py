"""下游留存预测建模统一入口。

常用命令：
  python run_retention.py --demo        # 用内置 2 年 600 人模拟数据完整跑通全流程（含报告与图表）
  python run_retention.py --check       # 运行前体检：检查依赖、config.py 与所有待合并文件路径
  python run_retention.py --merge-only  # 仅执行横向/纵向合并与无回答偏差核查
  python run_retention.py               # 运行完整 6 步留存预测流水线
"""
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

    print(f"=== 留存预测项目体检：{PROJECT.name} ===")
    errors = []
    for pkg in ("pandas", "numpy", "scipy", "openpyxl", "statsmodels", "sklearn", "matplotlib"):
        try:
            __import__(pkg)
        except ImportError:
            errors.append(f"缺少 Python 依赖：{pkg}（请运行 pip install -r requirements.txt）")

    ep = resolve_path(cfg.PROJECT, cfg.ENROLLMENT_FILE, "data")
    if not ep.is_file():
        errors.append(f"官方主表不存在：{ep}")
    else:
        print(f"  [OK]   官方主表已就绪：{ep}")

    for idx, src in enumerate(getattr(cfg, "SURVEY_SOURCES", []), start=1):
        sp = resolve_path(cfg.PROJECT, src["path"], "data")
        if not sp.is_file():
            errors.append(f"第 {idx} 份问卷特征表（prefix={src['prefix']}）不存在：{sp}")
        else:
            print(f"  [OK]   问卷表 [{src['prefix']}] 已就绪：{sp}")

    if errors:
        for e in errors:
            print(f"  [FAIL] {e}")
        print("-" * 50)
        print(f"体检未通过：共 {len(errors)} 项错误。")
        return 1
    print("-" * 50)
    print("体检全部通过，可以直接运行 python run_retention.py！")
    return 0


def generate_demo_data(demo_dir: Path):
    """生成逼真的 2 学年（2025 + 2026）600 人官方名册 + 两年度第 12 步格式问卷表，用于一键验证。"""
    rng = np.random.default_rng(2026)
    demo_dir.mkdir(parents=True, exist_ok=True)

    enroll_parts = []
    survey_paths = []
    schools = ["Business", "Health", "Arts", "Education", "SmallHonors"]
    school_probs = [0.34, 0.30, 0.22, 0.135, 0.005]  # SmallHonors 故意设极小样本触发掩码演示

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
        # 故意注入 ~8% 基线缺失以测试缺失指示项与折内中位数填补
        hs_gpa[rng.random(n) < 0.08] = np.nan

        # 潜在问卷维度
        acad = np.round(np.clip(3.2 + 0.35 * (term1_gpa - 3.0) + rng.normal(0, 0.85, n), 1.0, 5.0), 3)
        belong = np.round(np.clip(3.1 + 0.3 * (res_comm == "Resident") + rng.normal(0, 0.9, n), 1.0, 5.0), 3)
        fin_ok = np.round(np.clip(3.3 - 0.12 * unmet + rng.normal(0, 0.85, n), 1.0, 5.0), 3)
        clubs = rng.poisson(1.2, n).astype(float)
        noise_dim = np.round(rng.normal(3.0, 0.9, n), 3)  # 纯噪声维度，检验 LASSO 能否筛掉

        # 问卷作答概率与成绩略正相关（制造真实的轻微无回答偏差）
        p_resp = 1.0 / (1.0 + np.exp(-(0.7 + 0.45 * (term1_gpa - 2.8))))
        responded = rng.binomial(1, p_resp)

        # 真实留存概率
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
    print("[1/6] 横向/纵向合并官方主表与问卷特征表...", flush=True)
    merged, audit_df, survey_meta = merge_enrollment_and_surveys(cfg)
    print(f"      ✓ 合并完成：总行数={len(merged)}，问卷作答人数={int(merged['any_survey_responded'].sum())} ({merged['any_survey_responded'].mean():.1%})")

    print("[2/6] 无回答偏差检验与缺失率画像...", flush=True)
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
        print(f"      ✓ --merge-only 完成，已导出至 {out_dir}")
        return 0

    print("[3/6] 分层 K 折交叉验证对比（Baseline vs +Response vs +Survey LASSO）...", flush=True)
    cv_res = run_lasso_and_cv(merged, survey_meta, cfg)
    print(f"      ✓ Full Cohort ROC-AUC: Baseline={cv_res['m1_full']['roc_auc']:.3f} → Full LASSO={cv_res['m3_full_lasso']['roc_auc']:.3f}")
    if cv_res["m2_resp_lasso"] is not None:
        print(f"      ✓ Respondents ROC-AUC: Baseline={cv_res['m1_resp']['roc_auc']:.3f} → +Survey={cv_res['m2_resp_lasso']['roc_auc']:.3f}")

    print("[4/6] 可解释逻辑回归（Odds Ratio、AME 百分点、VIF 诊断）...", flush=True)
    logit_res = run_interpretable_models(merged, survey_meta, cv_res, cfg)
    print(f"      ✓ 作答者模型 usable={logit_res['resp_diag'].get('usable')}, McFadden R²={logit_res['resp_diag'].get('mcfadden_r2')}, max_VIF={logit_res['resp_diag'].get('max_vif')}")

    print("[5/6] 分学院原始留存率与协变量标准化调整率对比...", flush=True)
    school_df = compare_schools(merged, survey_meta, cfg)
    print(f"      ✓ 已汇总 {len(school_df)} 个学院/分组（小样本 < {getattr(cfg, 'MASK_N', 5)} 已自动隐私掩码）")

    print("[6/6] 导出多页签报告 Excel、个体风险预警表与高分辨率诊断图...", flush=True)
    outputs = export_all_outputs(merged, audit_df, bias_df, miss_df, cv_res, logit_res, school_df, cfg)
    print(f"\n=== 留存预测流水线完成（总耗时 {time.perf_counter() - t0:.2f}s）===")
    print(f"  - 主建模报告：{outputs['report_xlsx']}")
    print(f"  - 合并宽表  ：{outputs['merged_csv']}")
    if outputs["risk_xlsx"]:
        print(f"  - 内部预警表：{outputs['risk_xlsx']}  （⚠️ 含学生个人预测风险，仅供内部指导团队使用）")
    print(f"  - 诊断图表  ：{len(outputs['charts'])} 张 PNG（位于 output/charts/）")
    return 0


def main():
    parser = argparse.ArgumentParser(description="下游留存预测建模（多年度问卷 + Enrollment/GPA/Retention）")
    parser.add_argument("--config", default="config.py", help="配置文件路径（默认 config.py）")
    parser.add_argument("--check", action="store_true", help="运行前体检：检查依赖与数据文件")
    parser.add_argument("--merge-only", action="store_true", help="仅执行合并与无回答偏差检查")
    parser.add_argument("--demo", action="store_true", help="生成 2 学年 600 人模拟数据并一键跑通全流程")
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
        print(f"已生成模拟数据（2 学年 × 300 人）于 {demo_data_dir}，开始跑通全流程...\n")
        raise SystemExit(execute_pipeline(cfg, merge_only=False))

    if args.check:
        raise SystemExit(run_check(cfg))

    raise SystemExit(execute_pipeline(cfg, merge_only=args.merge_only))


if __name__ == "__main__":
    main()
