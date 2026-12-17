"""Comprehensive unit tests for Stage 7-8 IR upgrades."""
import json
from pathlib import Path
import numpy as np
import pandas as pd


def test_apa_sample_n_labels_and_show_count_on_bar():
    import helperfunction as hf

    assert hf.format_sample_n_label("Overall", 240) == "(N=240)"
    assert hf.format_sample_n_label("Year", 180) == "(N=180)"
    assert hf.format_sample_n_label("Class Level", 45) == "(n=45)"
    assert hf.format_sample_n_label("Residency", 85, count=53, show_count=False) == "(n=85)"
    assert hf.format_sample_n_label("Residency", 85, count=53, show_count=True) == "(53/85)"
    assert hf.format_sample_n_label("Residency", 85, count=14.5, show_count=True, is_numeric=True) == "(n=85)"

    df_diff = pd.DataFrame([
        {"question": "Services", "answer": "Tutoring", "group_sec": "Residency", "group_detail": "Resident", "group_detail_num": 1, "ans_num": 1, "count": 60, "total_n": 80, "percent": 0.75, "percent_txt": "75%"},
        {"question": "Services", "answer": "Advising", "group_sec": "Residency", "group_detail": "Resident", "group_detail_num": 1, "ans_num": 2, "count": 50, "total_n": 100, "percent": 0.50, "percent_txt": "50%"},
        {"question": "Services", "answer": "Tutoring", "group_sec": "Residency", "group_detail": "Commuter", "group_detail_num": 2, "ans_num": 1, "count": 20, "total_n": 40, "percent": 0.50, "percent_txt": "50%"},
        {"question": "Services", "answer": "Advising", "group_sec": "Residency", "group_detail": "Commuter", "group_detail_num": 2, "ans_num": 2, "count": 30, "total_n": 50, "percent": 0.60, "percent_txt": "60%"},
    ])
    spec_default = json.dumps(hf.regular_chart(df_diff, show_count_on_bar=False).to_dict())
    assert "75% (n=80)" in spec_default and "50% (n=40)" in spec_default and "(N=" not in spec_default

    spec_counts = json.dumps(hf.regular_chart(df_diff, show_count_on_bar=True).to_dict())
    assert "75% (60/80)" in spec_counts and "50% (20/40)" in spec_counts
    assert "(n=60)" not in spec_counts and "(n=20)" not in spec_counts

    stk_sub = pd.DataFrame([
        {"question": "Q", "answer": "Strongly agree", "group_sec": "Gender", "group_detail": "Female", "group_detail_num": 1, "ans_num": 1, "total_n": 60, "percent": 0.40, "percent_txt": "40%"},
        {"question": "Q", "answer": "Agree", "group_sec": "Gender", "group_detail": "Female", "group_detail_num": 1, "ans_num": 2, "total_n": 60, "percent": 0.35, "percent_txt": "35%"},
        {"question": "Q", "answer": "Strongly agree", "group_sec": "Gender", "group_detail": "Male", "group_detail_num": 2, "ans_num": 1, "total_n": 40, "percent": 0.30, "percent_txt": "30%"},
        {"question": "Q", "answer": "Agree", "group_sec": "Gender", "group_detail": "Male", "group_detail_num": 2, "ans_num": 2, "total_n": 40, "percent": 0.35, "percent_txt": "35%"},
    ])
    stk_str = json.dumps(hf.stacked_chart(stk_sub).to_dict())
    assert "(n=60)" in stk_str and "(n=40)" in stk_str and "(N=" not in stk_str

    sub_df = pd.DataFrame([
        {"question": "M", "subanswer": "Library", "subanswer_num": 1, "answer": "Satisfied", "group_sec": "Residency", "group_detail": "Resident", "group_detail_num": 1, "total_n": 55, "percent": 0.70, "percent_txt": "70%"},
        {"question": "M", "subanswer": "Library", "subanswer_num": 1, "answer": "Satisfied", "group_sec": "Residency", "group_detail": "Commuter", "group_detail_num": 2, "total_n": 35, "percent": 0.50, "percent_txt": "50%"},
    ])
    sub_str = json.dumps(hf.subanswer_chart(sub_df).to_dict())
    assert "n=55" in sub_str and "n=35" in sub_str and "N=" not in sub_str

    num_sub = pd.DataFrame([
        {"question": "Hours", "answer": "Mean", "group_sec": "Residency", "group_detail": "Resident", "group_detail_num": 1, "total_n": 70, "percent": 15.2, "percent_txt": "15.2"},
        {"question": "Hours", "answer": "Mean", "group_sec": "Residency", "group_detail": "Commuter", "group_detail_num": 2, "total_n": 45, "percent": 12.1, "percent_txt": "12.1"},
    ])
    num_str = json.dumps(hf.numeric_chart(num_sub).to_dict())
    assert "(n=70)" in num_str and "(n=45)" in num_str and "(N=" not in num_str


def test_unified_sorting_inherent_reference_stacked_and_pagination():
    import helperfunction as hf

    cnt_df = pd.DataFrame([
        {"question": "Mentors", "answer": "2", "group_sec": "Overall", "group_detail": "Overall", "group_detail_num": 1, "ans_num": 1, "total_n": 100, "percent": 0.40, "percent_txt": "40%"},
        {"question": "Mentors", "answer": "None", "group_sec": "Overall", "group_detail": "Overall", "group_detail_num": 1, "ans_num": 2, "total_n": 100, "percent": 0.10, "percent_txt": "10%"},
        {"question": "Mentors", "answer": "4 or more", "group_sec": "Overall", "group_detail": "Overall", "group_detail_num": 1, "ans_num": 3, "total_n": 100, "percent": 0.25, "percent_txt": "25%"},
        {"question": "Mentors", "answer": "1", "group_sec": "Overall", "group_detail": "Overall", "group_detail_num": 1, "ans_num": 4, "total_n": 100, "percent": 0.15, "percent_txt": "15%"},
        {"question": "Mentors", "answer": "3", "group_sec": "Overall", "group_detail": "Overall", "group_detail_num": 1, "ans_num": 5, "total_n": 100, "percent": 0.10, "percent_txt": "10%"},
    ])
    assert hf.sort_chart_rows(cnt_df, "regular").attrs["sorted_answers"] == ["None", "1", "2", "3", "4 or more"]

    yr_df = pd.DataFrame([
        {"question": "Clubs", "answer": "Chess", "group_sec": "Year", "group_detail": "2025", "group_detail_num": 2, "ans_num": 1, "total_n": 100, "percent": 0.80, "percent_txt": "80%"},
        {"question": "Clubs", "answer": "Chess", "group_sec": "Year", "group_detail": "2026", "group_detail_num": 1, "ans_num": 1, "total_n": 100, "percent": 0.20, "percent_txt": "20%"},
        {"question": "Clubs", "answer": "Robotics", "group_sec": "Year", "group_detail": "2025", "group_detail_num": 2, "ans_num": 2, "total_n": 100, "percent": 0.30, "percent_txt": "30%"},
        {"question": "Clubs", "answer": "Robotics", "group_sec": "Year", "group_detail": "2026", "group_detail_num": 1, "ans_num": 2, "total_n": 100, "percent": 0.70, "percent_txt": "70%"},
    ])
    sorted_yr = hf.sort_chart_rows(yr_df, "regular")
    assert sorted_yr.attrs["sorted_groups"] == ["2025", "2026"]
    assert sorted_yr.attrs["sorted_answers"] == ["Robotics", "Chess"]

    sch_df = pd.DataFrame([
        {"question": "Resources", "answer": "Library", "group_sec": "School / College", "group_detail": "Arts", "group_detail_num": 1, "ans_num": 1, "total_n": 40, "percent": 0.90, "percent_txt": "90%"},
        {"question": "Resources", "answer": "Gym", "group_sec": "School / College", "group_detail": "Arts", "group_detail_num": 1, "ans_num": 2, "total_n": 40, "percent": 0.20, "percent_txt": "20%"},
        {"question": "Resources", "answer": "Library", "group_sec": "School / College", "group_detail": "Engineering", "group_detail_num": 2, "ans_num": 1, "total_n": 120, "percent": 0.30, "percent_txt": "30%"},
        {"question": "Resources", "answer": "Gym", "group_sec": "School / College", "group_detail": "Engineering", "group_detail_num": 2, "ans_num": 2, "total_n": 120, "percent": 0.85, "percent_txt": "85%"},
    ])
    sorted_sch = hf.sort_chart_rows(sch_df, "regular")
    assert sorted_sch.attrs["reference_group"] == "Engineering"
    assert sorted_sch.attrs["sorted_answers"] == ["Gym", "Library"]
    assert sorted_sch.attrs["sorted_groups"] == ["Engineering", "Arts"]

    stk_t2b = pd.DataFrame([
        {"question": "Sat", "answer": "Strongly agree", "group_sec": "School / College", "group_detail": "Arts", "group_detail_num": 1, "ans_num": 1, "total_n": 50, "percent": 0.20, "percent_txt": "20%"},
        {"question": "Sat", "answer": "Agree", "group_sec": "School / College", "group_detail": "Arts", "group_detail_num": 1, "ans_num": 2, "total_n": 50, "percent": 0.30, "percent_txt": "30%"},
        {"question": "Sat", "answer": "Strongly agree", "group_sec": "School / College", "group_detail": "Nursing", "group_detail_num": 2, "ans_num": 1, "total_n": 50, "percent": 0.45, "percent_txt": "45%"},
        {"question": "Sat", "answer": "Agree", "group_sec": "School / College", "group_detail": "Nursing", "group_detail_num": 2, "ans_num": 2, "total_n": 50, "percent": 0.35, "percent_txt": "35%"},
    ])
    assert hf.sort_chart_rows(stk_t2b, "stacked").attrs["sorted_groups"] == ["Nursing", "Arts"]

    stk_full = pd.DataFrame([
        {"question": "Freq", "answer": "Daily", "group_sec": "School / College", "group_detail": "Arts", "group_detail_num": 1, "ans_num": 1, "total_n": 50, "percent": 0.20, "percent_txt": "20%"},
        {"question": "Freq", "answer": "Weekly", "group_sec": "School / College", "group_detail": "Arts", "group_detail_num": 1, "ans_num": 2, "total_n": 50, "percent": 0.30, "percent_txt": "30%"},
        {"question": "Freq", "answer": "Never", "group_sec": "School / College", "group_detail": "Arts", "group_detail_num": 1, "ans_num": 3, "total_n": 50, "percent": 0.50, "percent_txt": "50%"},
        {"question": "Freq", "answer": "Daily", "group_sec": "School / College", "group_detail": "Business", "group_detail_num": 2, "ans_num": 1, "total_n": 50, "percent": 0.35, "percent_txt": "35%"},
        {"question": "Freq", "answer": "Weekly", "group_sec": "School / College", "group_detail": "Business", "group_detail_num": 2, "ans_num": 2, "total_n": 50, "percent": 0.55, "percent_txt": "55%"},
        {"question": "Freq", "answer": "Never", "group_sec": "School / College", "group_detail": "Business", "group_detail_num": 2, "ans_num": 3, "total_n": 50, "percent": 0.10, "percent_txt": "10%"},
    ])
    assert hf.sort_chart_rows(stk_full, "stacked").attrs["sorted_groups"] == ["Business", "Arts"]

    many_rows = pd.DataFrame([
        {"question": "Items", "answer": f"Item_{i:02d}", "group_sec": "Overall", "group_detail": "Overall", "group_detail_num": 1, "ans_num": i, "total_n": 100, "percent": i / 20.0, "percent_txt": f"{i*5}%"}
        for i in range(1, 16)
    ])
    pages = hf.chart_pages(many_rows, "regular", max_answers=12)
    assert len(pages) == 2
    assert pages[0].attrs["sorted_answers"][0] == "Item_15" and pages[0].attrs["sorted_answers"][-1] == "Item_04"
    assert pages[1].attrs["sorted_answers"] == ["Item_03", "Item_02", "Item_01"]


def test_siggroup_roster_only_mirror_block_both_rule_and_min_n():
    import helperfunction as hf

    assert hf.SIGGROUP_SOURCE == "roster_only"
    assert hf.SIGGROUP_RULE == "both"
    assert hf.SIGGROUP_MIN_SUBGROUP_N == 10
    assert hf.MASK_N == 5

    tbl = pd.DataFrame([
        {"subsec_txt": "S1", "ORIGIONAL_question": "Advising", "question": "Advising", "answer": "Satisfied", "original_answer": "Satisfied", "subanswer": np.nan, "ans_num": 1, "group_sec": "Residency", "group_detail": "Resident", "group_detail_num": 1, "question_type": "Regular question", "count": 40, "total_n": 50, "percent": 0.80, "percent_txt": "80%", "p_value": 0.002, "q_value_fdr": 0.004, "sig": "**", "range_pp": 26.0},
        {"subsec_txt": "S1", "ORIGIONAL_question": "Advising", "question": "Advising", "answer": "Satisfied", "original_answer": "Satisfied", "subanswer": np.nan, "ans_num": 1, "group_sec": "Residency", "group_detail": "Commuter", "group_detail_num": 2, "question_type": "Regular question", "count": 27, "total_n": 50, "percent": 0.54, "percent_txt": "54%", "p_value": 0.002, "q_value_fdr": 0.004, "sig": "**", "range_pp": 26.0},
        {"subsec_txt": "S1", "ORIGIONAL_question": "Dining", "question": "Dining", "answer": "Satisfied", "original_answer": "Satisfied", "subanswer": np.nan, "ans_num": 1, "group_sec": "Residency", "group_detail": "Resident", "group_detail_num": 1, "question_type": "Regular question", "count": 37, "total_n": 50, "percent": 0.74, "percent_txt": "74%", "p_value": 0.12, "q_value_fdr": 0.18, "sig": "", "range_pp": 14.0},
        {"subsec_txt": "S1", "ORIGIONAL_question": "Dining", "question": "Dining", "answer": "Satisfied", "original_answer": "Satisfied", "subanswer": np.nan, "ans_num": 1, "group_sec": "Residency", "group_detail": "Commuter", "group_detail_num": 2, "question_type": "Regular question", "count": 30, "total_n": 50, "percent": 0.60, "percent_txt": "60%", "p_value": 0.12, "q_value_fdr": 0.18, "sig": "", "range_pp": 14.0},
        {"subsec_txt": "S1", "ORIGIONAL_question": "Gender", "question": "Gender", "answer": "Female", "original_answer": "Female", "subanswer": np.nan, "ans_num": 1, "group_sec": "Residency", "group_detail": "Resident", "group_detail_num": 1, "question_type": "Regular question", "count": 35, "total_n": 50, "percent": 0.70, "percent_txt": "70%", "p_value": 0.001, "q_value_fdr": 0.002, "sig": "***", "range_pp": 30.0},
        {"subsec_txt": "S1", "ORIGIONAL_question": "Gender", "question": "Gender", "answer": "Female", "original_answer": "Female", "subanswer": np.nan, "ans_num": 1, "group_sec": "Residency", "group_detail": "Commuter", "group_detail_num": 2, "question_type": "Regular question", "count": 20, "total_n": 50, "percent": 0.40, "percent_txt": "40%", "p_value": 0.001, "q_value_fdr": 0.002, "sig": "***", "range_pp": 30.0},
        {"subsec_txt": "S1", "ORIGIONAL_question": "Library", "question": "Library", "answer": "Satisfied", "original_answer": "Satisfied", "subanswer": np.nan, "ans_num": 1, "group_sec": "Residency", "group_detail": "Resident", "group_detail_num": 1, "question_type": "Regular question", "count": 40, "total_n": 50, "percent": 0.80, "percent_txt": "80%", "p_value": 0.01, "q_value_fdr": 0.02, "sig": "**", "range_pp": 37.0},
        {"subsec_txt": "S1", "ORIGIONAL_question": "Library", "question": "Library", "answer": "Satisfied", "original_answer": "Satisfied", "subanswer": np.nan, "ans_num": 1, "group_sec": "Residency", "group_detail": "Commuter", "group_detail_num": 2, "question_type": "Regular question", "count": 3, "total_n": 7, "percent": 0.43, "percent_txt": "43%", "p_value": 0.01, "q_value_fdr": 0.02, "sig": "**", "range_pp": 37.0},
        {"subsec_txt": "S1", "ORIGIONAL_question": "Advising", "question": "Advising", "answer": "Satisfied", "original_answer": "Satisfied", "subanswer": np.nan, "ans_num": 1, "group_sec": "Course Modality", "group_detail": "Online", "group_detail_num": 1, "question_type": "Regular question", "count": 40, "total_n": 50, "percent": 0.80, "percent_txt": "80%", "p_value": 0.001, "q_value_fdr": 0.002, "sig": "***", "range_pp": 30.0},
        {"subsec_txt": "S1", "ORIGIONAL_question": "Advising", "question": "Advising", "answer": "Satisfied", "original_answer": "Satisfied", "subanswer": np.nan, "ans_num": 1, "group_sec": "Course Modality", "group_detail": "In-Person", "group_detail_num": 2, "question_type": "Regular question", "count": 25, "total_n": 50, "percent": 0.50, "percent_txt": "50%", "p_value": 0.001, "q_value_fdr": 0.002, "sig": "***", "range_pp": 30.0},
    ])

    groups_roster = hf.resolve_chart_groups(tbl, {}, auto_demo_groups=True, siggroup_dir="siggroup", siggroup_source="roster_only")
    assert "siggroup/residency" in groups_roster and "siggroup/course_modality" not in groups_roster
    assert "siggroup/course_modality" in hf.resolve_chart_groups(tbl, {}, auto_demo_groups=True, siggroup_dir="siggroup", siggroup_source="all")

    sel = hf.select_chart_data(tbl, "Residency", significant_only=True, min_points=10, sig_rule="both", min_subgroup_n=10, block_demo_cross=True)
    assert set(sel["question"]) == {"Advising"}


def test_group_effects_newcombe_haldane_gcomp_forest_and_twopart_docx(tmp_path: Path):
    from docx import Document
    import helperfunction as hf

    diff_pp, lo_pp, hi_pp = hf.newcombe_wilson_diff_ci(40, 50, 25, 50)
    assert abs(diff_pp - 30.0) < 0.05 and 10.0 < lo_pp < diff_pp < hi_pp < 50.0

    or_val, or_lo, or_hi, haldane = hf.haldane_odds_ratio_ci(10, 10, 5, 10)
    assert haldane is True and np.isfinite(or_val) and or_lo < or_val < or_hi

    rng = np.random.default_rng(2026)
    n = 160
    res_vals = np.array(["Resident"] * 100 + ["Commuter"] * 60)
    cls_vals = np.array(["Freshman"] * 50 + ["Sophomore"] * 45 + ["Junior"] * 35 + ["Senior"] * 30)
    sch_vals = np.array(["Business"] * 60 + ["Engineering"] * 55 + ["Arts"] * 38 + ["Honors"] * 7)
    y_adv = np.where(rng.random(n) < np.where(res_vals == "Resident", 0.78, 0.45), "Satisfied", "Dissatisfied")
    y_bel = np.where(rng.random(n) < 0.65, "Agree", "Disagree")

    student_df = pd.DataFrame({
        "ppid": [f"P{i:04d}" for i in range(n)], "Advising": y_adv, "Belonging": y_bel,
        "demo_res_comm": res_vals, "demo_class": cls_vals, "demo_school": sch_vals,
    })

    tbl_rows = []
    for gsec, gcol in [("Residency", "demo_res_comm"), ("Class Level", "demo_class"), ("School / College", "demo_school")]:
        for q, pos_ans in [("Advising", "Satisfied"), ("Belonging", "Agree")]:
            for g_idx, (det, part) in enumerate(student_df.groupby(gcol, sort=False), 1):
                tot, cnt = len(part), int((part[q] == pos_ans).sum())
                tbl_rows.append({
                    "subsec_txt": "1.Experience", "ORIGIONAL_question": q, "question": q,
                    "original_answer": pos_ans, "answer": pos_ans, "subanswer": np.nan,
                    "question_type": "Regular question", "group_sec": gsec, "group_detail": det,
                    "group_detail_num": g_idx, "count": float(cnt), "total_n": float(tot),
                    "percent": cnt / tot, "percent_txt": f"{round(cnt / tot * 100)}%",
                })
    tbl = pd.DataFrame(tbl_rows)

    eff_df, sum_df, meta_df = hf.compute_group_effects(tbl, min_subgroup_n=10, adjust_covariates=False)
    assert set(eff_df["demo_var"]) == {"Residency", "Class Level", "School / College"}
    res_eff = eff_df[eff_df["demo_var"] == "Residency"]
    assert (res_eff["comparison_mode"] == "binary_vs_largest").all() and (res_eff["ref_group"] == "Resident").all()
    cls_eff = eff_df[eff_df["demo_var"] == "Class Level"]
    assert (cls_eff["comparison_mode"] == "ordinal_vs_ref").all() and (cls_eff["ref_group"] == "Freshman").all()
    sch_eff = eff_df[eff_df["demo_var"] == "School / College"]
    assert (sch_eff["comparison_mode"] == "one_vs_rest").all() and (sch_eff["ref_group"] == "All Other").all()
    assert (sch_eff[sch_eff["target_group"] == "Honors"]["stability_flag"] == "Unstable / Small n").all()

    eff_xlsx = tmp_path / "output" / "7.2group_effects.xlsx"
    hf.export_group_effects_workbook(eff_xlsx, eff_df, sum_df, meta_df)
    assert pd.ExcelFile(eff_xlsx).sheet_names == ["Group_Effects", "Executive_Summary", "Methods_Metadata"]

    eff_adj, _, _ = hf.compute_group_effects(tbl, min_subgroup_n=10, adjust_covariates=True, student_df=student_df)
    res_adj = eff_adj[(eff_adj["demo_var"] == "Residency") & (eff_adj["question_id"] == "Advising")]
    assert res_adj["diff_pp_adj"].notna().all() and res_adj["or_adj"].notna().all()

    forest_pp = hf.generate_forest_plots(eff_df, tmp_path / "output" / "siggroup" / "_forest", metric="diff_pp")
    all_pp_pngs = [p for _, paths in forest_pp for p in paths]
    assert len(forest_pp) == 3 and all(p.is_file() and p.stat().st_size > 5000 for p in all_pp_pngs)

    forest_or = hf.generate_forest_plots(eff_df, tmp_path / "output" / "siggroup" / "_forest_or", metric="or")
    assert all(p.is_file() and p.stat().st_size > 5000 for _, paths in forest_or for p in paths)

    master_docx = tmp_path / "output" / "siggroup" / "report_for_siggroup.docx"
    saved_doc = hf.siggroup_chart_book([("Residency", [all_pp_pngs[0]])], master_docx, "Significant Group Differences: Test Survey", forest_images=forest_pp, effects_summary=sum_df)
    assert saved_doc == master_docx and master_docx.is_file()
    doc_text = "\n".join(para.text for para in Document(master_docx).paragraphs)
    assert "Part 1: Executive Forest Plot Overview" in doc_text and "Part 2: Selected Subgroup Breakdowns" in doc_text
