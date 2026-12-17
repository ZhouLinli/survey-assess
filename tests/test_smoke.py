"""Smoke tests covering CLI subcommands, AST rule inheritance, local_overrides, and Python API."""
import os
from pathlib import Path
import pandas as pd

import survey_assess as sa
from survey_assess.cli import main as cli_main


def test_python_api_exports_and_wilson():
    assert sa.__version__ == "1.6.0"
    steps = sa.list_steps()
    assert len(steps) >= 60
    assert any("7.final.tableau.py" in s for s in steps)
    assert any("12.3build_student_features.py" in s for s in steps)

    lo, hi = sa.wilson_ci_bounds(8, 10)
    assert 0.45 < lo < 0.80 < hi < 0.98


def test_cli_list(capsys):
    rc = cli_main(["list"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "1.split_raw/1.1remove_nacol.py" in out
    assert "12.reg_prep/12.3build_student_features.py" in out


def test_cli_new_inspect_check_run_and_reg_prep(tmp_path: Path):
    demo_dir = tmp_path / "demo_cli_proj"
    assert cli_main(["demo", "--dest", str(demo_dir), "--n", "50", "--setup-only"]) == 0
    assert (demo_dir / "data" / "raw.xlsx").is_file()
    assert (demo_dir / "data" / "roster.xlsx").is_file()

    fresh_parent = tmp_path / "fresh"
    assert cli_main([
        "new",
        "2026_unit_test_survey",
        "--raw",
        str(demo_dir / "data" / "raw.xlsx"),
        "--year",
        "2026",
        "--dest",
        str(fresh_parent),
    ]) == 0
    fresh_dir = fresh_parent / "2026_unit_test_survey"
    assert (fresh_dir / "data" / "raw.xlsx").is_file()
    assert (fresh_dir / "src" / "0.setup" / "0_0filepath.py").is_file()

    assert cli_main(["inspect", str(demo_dir)]) == 0
    assert (demo_dir / "output" / "0_raw_profile.csv").is_file()
    assert (demo_dir / "output" / "0_setup_draft.txt").is_file()

    assert cli_main(["check", str(demo_dir)]) == 0

    assert cli_main(["run", str(demo_dir), "--through", "7"]) == 0
    tableau_xlsx = demo_dir / "output" / "7.1tableau.xlsx"
    assert tableau_xlsx.is_file()
    tab_df = pd.read_excel(tableau_xlsx)
    assert len(tab_df) > 0
    for col in ("wilson_lower", "wilson_upper", "wilson_width_pp", "unstable_ci", "test_method"):
        assert col in tab_df.columns, f"Missing expected statistical column: {col}"
    assert (tab_df["percent_txt"].astype(str) == "masked").any()

    assert cli_main(["reg-prep", str(demo_dir)]) == 0
    reg_xlsx = demo_dir / "output" / "12_student_regression_ready.xlsx"
    assert reg_xlsx.is_file()
    assert (demo_dir / "output" / "12_reg_prep_guide.txt").is_file()
    assert (demo_dir / "output" / "12_student_features.csv").is_file()

    xl = pd.ExcelFile(reg_xlsx)
    assert "Student_Features" in xl.sheet_names
    assert "Variable_Dictionary" in xl.sheet_names
    feat_df = pd.read_excel(reg_xlsx, sheet_name="Student_Features")
    assert len(feat_df) == 50
    assert "dim_academic_support" in feat_df.columns
    assert "dim_campus_belonging" in feat_df.columns


def test_python_api_end_to_end_demo_and_standalone_helpers(tmp_path: Path):
    demo_dir = tmp_path / "demo_api_proj"
    proj = sa.run_demo(dest=demo_dir, n_students=60, seed=42, run_stages=True)
    assert (proj / "output" / "7.1tableau.xlsx").is_file()
    assert (proj / "output" / "12_student_regression_ready.xlsx").is_file()

    raw_df = pd.read_excel(proj / "data" / "raw.xlsx", dtype=object)
    raw_df = raw_df.rename(columns={"Response ID": "ppid", "Student Email": "email"})
    encoded, audit, meta = sa.encode_student_responses(raw_df, id_col="ppid", year=2026)
    assert len(encoded) == 60
    assert len(meta["encoded_item_cols"]) >= 6

    res = sa.explore_dimension_reduction(encoded, meta["encoded_item_cols"])
    assert "pca_loadings" in res
    assert not res["pca_loadings"].empty


def test_cli_new_ast_whitelist_template_inheritance(tmp_path: Path):
    prev_dir = tmp_path / "2026_prev_survey"
    assert cli_main(["demo", "--dest", str(prev_dir), "--n", "30", "--setup-only"]) == 0
    (prev_dir / "output" / "stale_report.txt").write_text("old output", encoding="utf-8")
    # Inject a legacy deprecated variable in 0_7tableau.py and custom POP_FILE in 0_2population.py
    t7 = prev_dir / "src" / "0.setup" / "0_7tableau.py"
    t7.write_text(t7.read_text(encoding="utf-8") + "\nLEGACY_UNUSED_FLAG = True\n", encoding="utf-8")

    # Clone via --template: must use fresh builtin skeleton, inherit whitelisted rules, skip legacy & annual files
    assert cli_main([
        "new",
        "2027_next_survey",
        "--template",
        str(prev_dir),
        "--dest",
        str(tmp_path),
    ]) == 0
    next_dir = tmp_path / "2027_next_survey"

    # Whitelisted rule file (0_7tableau.py & step_options.py) inherited matching vars, skipped deprecated vars
    next_t7 = (next_dir / "src" / "0.setup" / "0_7tableau.py").read_text(encoding="utf-8")
    assert "Residency" in next_t7
    assert "LEGACY_UNUSED_FLAG" not in next_t7
    next_opts = (next_dir / "step_options.py").read_text(encoding="utf-8")
    assert "dim_academic_support" in next_opts

    # Non-whitelisted annual path files (0_0filepath.py & 0_2population.py) must stay clean builtin skeleton
    next_fp = (next_dir / "src" / "0.setup" / "0_0filepath.py").read_text(encoding="utf-8")
    assert "YEAR = 2027" in next_fp
    next_pop = (next_dir / "src" / "0.setup" / "0_2population.py").read_text(encoding="utf-8")
    assert 'POP_FILE = "auto"' in next_pop and "roster.xlsx" not in next_pop

    # Old data/ and output/ must never be copied
    assert sorted(p.name for p in (next_dir / "data").iterdir()) == [".gitkeep"]
    assert sorted(p.name for p in (next_dir / "output").iterdir()) == [".gitkeep"]

    # Guardrails
    assert cli_main(["new", "2027_bad1", "--template", str(tmp_path / "does_not_exist"), "--dest", str(tmp_path)]) == 1
    empty_dir = tmp_path / "not_a_project"
    empty_dir.mkdir()
    assert cli_main(["new", "2027_bad2", "--template", str(empty_dir), "--dest", str(tmp_path)]) == 1
    assert cli_main(["new", "2027_nested", "--template", str(prev_dir), "--dest", str(prev_dir)]) == 1


def test_local_overrides_auto_resolution(tmp_path: Path):
    import helperfunction

    lo_dir = tmp_path / "my_local_overrides"
    (lo_dir / "assets").mkdir(parents=True)
    (lo_dir / "notes").mkdir(parents=True)

    custom_logo = lo_dir / "assets" / "IR.png"
    custom_logo.write_bytes(b"fake-png-bytes")
    custom_pptx = lo_dir / "assets" / "reference.pptx"
    custom_pptx.write_bytes(b"fake-pptx-bytes")
    (lo_dir / "notes" / "internal.txt").write_text("private note", encoding="utf-8")
    (lo_dir / "recode_rules.py").write_text(
        "LOCAL_RULES = {'^CustomPositive$': 'Yes'}\n"
        "LOCAL_PROFILES = {'inst_custom_profile': {'^SpecialOpt$': 'Special'}}\n",
        encoding="utf-8",
    )

    old_env = os.environ.get("SURVEY_ASSESS_LOCAL_DIR")
    os.environ["SURVEY_ASSESS_LOCAL_DIR"] = str(lo_dir)
    try:
        fallback_logo = Path("/tmp/nonexistent_fallback_logo.png")
        assert helperfunction.resolve_local_asset("IR.png", fallback_logo) == custom_logo.resolve()
        assert helperfunction.resolve_local_asset("reference.pptx", fallback_logo) == custom_pptx.resolve()
        assert helperfunction.resolve_local_asset("missing.tex", fallback_logo) == fallback_logo.resolve()

        rules = helperfunction.rename_values("inst_custom_profile")
        assert rules["^CustomPositive$"] == "Yes"
        assert rules["^SpecialOpt$"] == "Special"

        active = helperfunction.describe_active_local_overrides()
        assert any("IR.png" in s for s in active)
        assert any("reference.pptx" in s for s in active)
        assert any("recode_rules.py" in s for s in active)
        assert any("Private Notes" in s for s in active)
    finally:
        if old_env is None:
            os.environ.pop("SURVEY_ASSESS_LOCAL_DIR", None)
        else:
            os.environ["SURVEY_ASSESS_LOCAL_DIR"] = old_env


def test_diagnostic_prep_steps_flag_and_suggestions(tmp_path: Path):
    import helperfunction as hf

    # 1) 1.4_0rename_col_prep: colliding cleaned stems ("Other (please specify)" & "Other (write in)")
    df_dup = pd.DataFrame({
        "ppid": ["001", "002", "003"],
        "Other - Please specify": ["Parking", "Tutoring", "Dining"],
        "Other - Write in": ["Gym", "Library", "Club"],
        "Advising satisfaction?": ["Good", "Fair", "Good"],
    })
    diag14 = hf.diagnose_rename_columns(df_dup, rename={}, protected=["ppid"])
    assert {"old_name", "after_exact_rename", "new_name", "flag", "suggestion"}.issubset(diag14.columns)
    err_rows = diag14[diag14["flag"].str.startswith("ERROR: DUPLICATE_NEW_NAME")]
    assert len(err_rows) == 2
    assert err_rows["new_name"].eq("Other").all()
    assert err_rows["suggestion"].str.contains("COLUMN_RENAME").all()
    assert err_rows["suggestion"].str.contains("QUAL_COLUMNS").all()
    # ERROR rows must be sorted to the top of the sheet
    assert diag14.iloc[0]["flag"].startswith("ERROR:")

    # 2) 1.1_0select_col_prep: unmatched FIRST_QUESTION & duplicate RENAME
    diag11 = hf.diagnose_select_columns(
        df_dup, first="Nonexistent Question", keep=["ppid"], exclude=[], rename={}, id_col="ppid"
    )
    assert (diag11["flag"] == "ERROR: FIRST_QUESTION_MATCHED_0").any()
    assert diag11.iloc[0]["flag"].startswith("ERROR:")

    # 3) 2.1_2_0merge_gp_prep: column overlap & duplicate roster keys
    survey_df = pd.DataFrame({"ppid": ["1", "2"], "email": ["a@university.edu", "b@university.edu"], "class": ["FR", "SO"]})
    roster_df = pd.DataFrame({"email": ["a@university.edu", "a@university.edu"], "class": ["FR", "FR"]})
    diag21 = hf.diagnose_merge_gp(survey_df, roster_df, left_key="email", right_key="email")
    assert (diag21["flag"] == "ERROR: COLUMN_OVERLAP").any()
    assert (diag21["flag"] == "ERROR: DUPLICATE_ROSTER_KEY").any()

    # 4) 3.0_0setup_prep: missing MULTI column gets fuzzy suggestion + null ID flagged
    df_s3 = pd.DataFrame({
        "ppid": ["001", None, "003"],
        "Art:Campus clubs": ["Art", None, "Art"],
        "Weekly study hours": ["12", "15", "not_a_num"],
    })
    diag30 = hf.diagnose_step3_setup(
        df_s3,
        id_col="ppid",
        skip=[],
        multi={"Clubs": ["Art:Campus clubs (please select)"]},
        numeric=["Weekly study hours"],
    )
    assert diag30["flag"].str.startswith("ERROR: NULL_ID_ROWS").any()
    miss_row = diag30[diag30["flag"] == "ERROR: MISSING_MULTI_COL"]
    assert len(miss_row) == 1
    assert "Art:Campus clubs" in miss_row.iloc[0]["suggestion"]
    assert (diag30["flag"] == "ERROR: NON_NUMERIC_VALUES").any()

    # 5) 4.1_2prep_fullmap: unmatched historical item gets fuzzy suggestion
    cur = pd.DataFrame({
        "current_qa": ["Advising satisfaction Satisfied", "Campus belonging Agree"],
        "question": ["Advising satisfaction", "Campus belonging"],
        "answer": ["Satisfied", "Agree"],
        "question_type": ["regular question", "regular question"],
    })
    hist = pd.DataFrame({"history_qa": ["Advising satisfaction Satisfied", "Advising satisfacton Satisfied"]})
    fmap = hf.prep_fullmap(cur, hist)
    assert {"flag", "suggestion"}.issubset(fmap.columns)
    unm = fmap[fmap["flag"] == "ERROR: UNMATCHED_HISTORY_QA"]
    assert len(unm) == 1
    assert "Advising satisfaction Satisfied" in unm.iloc[0]["suggestion"]

    # 6) End-to-end pipeline writes 1.4_0rename_col_prep.xlsx BEFORE 1.4rename_col fails
    proj = tmp_path / "2026_dup_col_proj"
    assert cli_main(["demo", "--dest", str(proj), "--n", "15", "--setup-only"]) == 0
    raw_p = proj / "data" / "raw.xlsx"
    rdf = pd.read_excel(raw_p, dtype=object)
    rdf["Overall rating - Fall semester"] = ["Good"] * len(rdf)
    rdf["Overall rating - Spring semester"] = ["Fair"] * len(rdf)
    rdf.to_excel(raw_p, index=False)

    # CLI should return 1 (halting at 1.4rename_col.py), while 1.4_0rename_col_prep.xlsx is ALREADY saved!
    rc = cli_main(["run", str(proj), "--through", "1"])
    assert rc == 1
    prep14_file = proj / "data" / "1.4_0rename_col_prep.xlsx"
    assert prep14_file.is_file()
    p14 = pd.read_excel(prep14_file)
    assert p14["flag"].str.startswith("ERROR: DUPLICATE_NEW_NAME").sum() == 2


def test_smart_cleaning_likert_guard_metadata_drop_and_ppid_pattern():
    import helperfunction as hf

    # 1) Auto-detect P0000... as ppid, auto-drop metadata & redundant Response ID
    raw = pd.DataFrame({
        "Response ID": [str(i) for i in range(1, 21)],
        "Time Started": ["2026-10-01"] * 20,
        "IP Address": ["10.0.0.1"] * 20,
        "Country": ["US"] * 20,
        "Is Manager": ["No"] * 20,
        "Job Title": ["Staff"] * 20,
        "Source": ["Email"] * 20,
        "Institution ID": [f"P0000{100 + i}" for i in range(20)],
        "Likert 1-5": ["1", "2", "3", "4", "5"] * 4,
        "Numeric Score 1-200": [str(10 + i * 5) for i in range(20)],
        "Other - Write In (Required): Services": ["Comment"] * 20,
    })
    selected = hf.select_col(raw, id_col="ppid")
    assert "ppid" in selected.columns
    assert selected["ppid"].iloc[0] == "P0000100"
    for dropped in ("Response ID", "Time Started", "IP Address", "Country", "Is Manager", "Job Title", "Source"):
        assert dropped not in selected.columns

    # 2) Other - Write In (Required) automatically routed to qual
    qual, quan = hf.split_qualquan(selected, protected=["ppid"])
    assert "Other - Write In (Required): Services" in qual.columns
    assert "Other - Write In (Required): Services" not in quan.columns

    # 3) Likert-safe recode guard: 1-5 Likert recodes to Yes/No, while 1..200 numeric col is untouched!
    recoded = hf.recode_value(quan, protected=["ppid"])
    assert set(recoded["Likert 1-5"].dropna().unique()) <= {"Yes", "No"}
    assert recoded["Numeric Score 1-200"].iloc[0] == "10"
    assert recoded["Numeric Score 1-200"].iloc[-1] == "105"


def test_enhanced_qual_detection_and_double_colon_cleanup():
    import helperfunction as hf

    df = pd.DataFrame({
        "ppid": [f"P0000{i:02d}" for i in range(1, 21)],
        # 1) Sparse self-describe / please specify write-in with :: (only 3 responses!)
        "Prefer to self-describe, e.g., Questioning, Queer or Pansexual (Please specify)::What is your sexual orientation?Definition: An enduring attraction.": [
            "Pansexual", "Queer", "Asexual", *[None] * 17
        ],
        # 2a) Single-colon checkbox with "(Please specify)" -> routed to qual per explicit policy
        "Prefer to self-describe (Please specify):What is your gender identity?": [
            "Prefer to self-describe (Please specify)", None, "Prefer to self-describe (Please specify)", *[None] * 17
        ],
        # 2b) Pure checkbox option WITHOUT "please specify" -> stays in quan!
        "Self-describe:What is your gender identity?": [
            "Self-describe", None, "Self-describe", *[None] * 17
        ],
        # 3) Arbitrary free text (>10 unique values, neutral header with no "specify" cue) -> routed to qual!
        "Campus improvement idea": [f"Idea number {i} for campus life" for i in range(1, 21)],
        # 4) Sparse small-n sentences (only 4 responses, no "specify" cue) -> routed to qual!
        "Anything you want us to know": [
            "More quiet study rooms in the library please.",
            "Extend dining hall hours on Sunday evenings.",
            "Better shuttle tracking app for commuter students.",
            "More career fairs for humanities majors.",
            *[None] * 16,
        ],
        # 5) Closed-ended fixed dropdown (12 majors repeated across 20 rows? Wait: 4 majors repeated -> stays in quan!)
        "Academic Major": ["Biology", "Business", "Psychology", "Nursing"] * 5,
        # 6) Pure numeric column with 20 distinct numbers -> stays in quan (for NUMERIC), NOT qual!
        "Weekly study hours": [str(5 + i) for i in range(20)],
    })

    diag = hf.diagnose_qualquan(df, protected=["ppid"])
    assert {"column", "decision", "reason", "flag", "suggestion"}.issubset(diag.columns)

    qual, quan = hf.split_qualquan(df, protected=["ppid"])
    # Write-in self-describe, >10 arbitrary text, and small-n sentences all go to qual
    assert "Prefer to self-describe, e.g., Questioning, Queer or Pansexual (Please specify)::What is your sexual orientation?Definition: An enduring attraction." in qual.columns
    assert "Campus improvement idea" in qual.columns
    assert "Anything you want us to know" in qual.columns
    # Option with "(Please specify)" goes to qual; pure checkbox without please specify stays in quan
    assert "Prefer to self-describe (Please specify):What is your gender identity?" in qual.columns
    assert "Self-describe:What is your gender identity?" in quan.columns
    assert "Academic Major" in quan.columns
    assert "Weekly study hours" in quan.columns

    # Double colon normalization in 1.4 & leading-colon stripping in 3.4
    assert hf.clean_single_colname("OptA::What is your sexual orientation?") == "OptA:What is your sexual orientation"
    t_qa = pd.DataFrame({
        "question": ["OptA::What is your sexual orientation?"],
        "answer": ["Yes"],
        "group": ["overall"],
        "count": [5],
        "total_n": [10],
        "percent": [0.5],
        "question_type": ["regular question"],
    })
    cleaned_qa = hf.clean_qa(t_qa)
    assert cleaned_qa["question"].iloc[0] == "What is your sexual orientation"


def test_common_suffix_option_question_split_with_colons_in_answer():
    import helperfunction as hf

    c1 = "Friday evenings: 5:00–9:00 p.m.:At what times do you use the Campus Shuttle? Select all that apply."
    c2 = "Saturday afternoons: 1:00–5:00 p.m.:At what times do you use the Campus Shuttle? Select all that apply."
    c3 = "Sunday evenings: 5:00–9:00 p.m.:At what times do you use the Campus Shuttle? Select all that apply."

    # 1) Direct common-suffix split
    smap = hf.split_option_question_map([c1, c2, c3])
    expected_q = "At what times do you use the Campus Shuttle? Select all that apply"
    assert smap[c1] == ("Friday evenings: 5:00–9:00 p.m.", expected_q)
    assert smap[c2] == ("Saturday afternoons: 1:00–5:00 p.m.", expected_q)
    assert smap[c3] == ("Sunday evenings: 5:00–9:00 p.m.", expected_q)

    # 2) Stage 3.4 clean_qa -> 3.4dedup_ans -> 3.5filter_pct -> 6.0_2sep_subA end-to-end
    tbl = pd.DataFrame({
        "question": [c1, c2, c3],
        "answer": [
            "Friday evenings: 5:00–9:00 p.m.",
            "Saturday afternoons: 1:00–5:00 p.m.",
            "Yes",
        ],
        "group": ["overall", "overall", "overall"],
        "count": [12, 8, 10],
        "total_n": [20, 20, 20],
        "percent": [0.60, 0.40, 0.50],
        "question_type": ["regular question", "regular question", "regular question"],
    })
    cleaned = hf.clean_qa(tbl)
    assert cleaned["question"].eq(expected_q).all()
    assert cleaned["answer"].iloc[0] == "Friday evenings: 5:00–9:00 p.m.: Friday evenings: 5:00–9:00 p.m."

    deduped = hf.dedup_answer(cleaned)
    assert deduped["answer"].iloc[0] == "Friday evenings: 5:00–9:00 p.m."
    assert deduped["answer"].iloc[1] == "Saturday afternoons: 1:00–5:00 p.m."
    assert deduped["answer"].iloc[2] == "Yes: Sunday evenings: 5:00–9:00 p.m."

    filtered = hf.filter_pct(deduped)
    assert filtered["answer"].tolist() == [
        "Friday evenings: 5:00–9:00 p.m.",
        "Saturday afternoons: 1:00–5:00 p.m.",
        "Sunday evenings: 5:00–9:00 p.m.",
    ]

    sep_sub = hf.separate_subanswers(filtered, priorities=())
    assert sep_sub["answer"].tolist() == [
        "Friday evenings: 5:00–9:00 p.m.",
        "Saturday afternoons: 1:00–5:00 p.m.",
        "Sunday evenings: 5:00–9:00 p.m.",
    ]
    assert sep_sub["subanswer"].isna().all()

    # 3) Multi-select label_options & fill_unchecked preserve full option with colons
    df_multi = pd.DataFrame({
        "ppid": ["P00001", "P00002"],
        c1: ["Yes", None],
        c2: [None, "Yes"],
    })
    labeled = hf.label_options(df_multi, {expected_q: [c1, c2]}, label=True)
    assert labeled[c1].iloc[0] == "Yes: Friday evenings: 5:00–9:00 p.m."
    filled = hf.fill_unchecked(df_multi, {expected_q: [c1, c2]})
    assert filled[c2].iloc[0] == "No: Saturday afternoons: 1:00–5:00 p.m."

    # 4) Standalone single column with colons in answer still splits cleanly
    solo = hf.split_option_question(c1)
    assert solo == ("Friday evenings: 5:00–9:00 p.m.", expected_q)


def test_v130_stage8_image_cleanup_grouped_doc_and_stage4_history_matching(tmp_path: Path):
    import base64
    from types import SimpleNamespace
    import helperfunction as hf

    # 1) clear_output_images deletes ONLY .png/.jpg/.jpeg and strictly preserves .docx/.xlsx/.pdf
    out_dir = tmp_path / "output" / "overall"
    out_dir.mkdir(parents=True)
    for fn in ["old_chart.png", "old_photo.JPG", "old_img.jpeg", "report_for_overall.docx", "7.1tableau.xlsx", "notes.pdf"]:
        (out_dir / fn).write_bytes(b"dummy")
    removed = hf.clear_output_images(out_dir)
    assert removed == 3
    remaining = {p.name for p in out_dir.iterdir()}
    assert remaining == {"report_for_overall.docx", "7.1tableau.xlsx", "notes.pdf"}

    # 2) resolve_chart_groups auto-discovers overall + demographic groups (skipping single-level groups)
    tbl = pd.DataFrame({
        "group_sec": ["Overall", "Year", "Class Level", "Class Level", "OnlyOne"],
        "group_detail": ["Overall", "2026", "Freshman", "Senior", "Single"],
        "percent": [0.6, 0.6, 0.55, 0.72, 0.5],
    })
    resolved = hf.resolve_chart_groups(tbl, {"year": ("Year", None)}, auto_demo_groups=True)
    assert "overall" in resolved
    assert "year" in resolved
    assert "class_level" in resolved and resolved["class_level"] == ("Class Level", [])
    assert "onlyone" not in resolved

    # 3) chart_book creates a valid .docx sorted naturally (regular_2 before regular_10)
    tiny_png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    )
    img10 = out_dir / "regular_10_Item.png"
    img2 = out_dir / "regular_2_Item.png"
    img10.write_bytes(tiny_png)
    img2.write_bytes(tiny_png)
    doc_path = out_dir / "report_for_overall.docx"
    saved = hf.chart_book([img10, img2], doc_path, "Draft Survey Report — overall", page_break=False)
    assert saved == doc_path and doc_path.is_file() and doc_path.stat().st_size > 1000

    # 4) prep_history with layout="auto" and "56%" strings
    hist_raw = pd.DataFrame({
        "question": ["advising satisfaction?", "Campus belonging", "Retired question"],
        "answer": ["satisfied", "Agree", "Yes"],
        "group": ["2025", "year:2025", "2025"],
        "percent": ["56%", 0.72, "40%"],
    })
    hist_clean = hf.prep_history(hist_raw, layout="auto")
    assert hist_clean["group"].eq("year:2025").all()
    assert abs(hist_clean["percent"].iloc[0] - 0.56) < 1e-9

    # 5) prep_fullmap: case/punctuation normalized auto-match + template/AI prompt export + reload edited template
    cur = pd.DataFrame({
        "current_qa": ["Advising satisfaction Satisfied", "Campus belonging Agree", "Campus sense of belonging Agree"],
        "question": ["Advising satisfaction", "Campus belonging", "Campus sense of belonging"],
        "answer": ["Satisfied", "Agree", "Agree"],
        "question_type": ["regular question", "regular question", "regular question"],
    })
    # Normalized auto-match catches "advising satisfaction? satisfied" -> exact match catches "Campus belonging Agree" -> "Retired question Yes" stays unmatched
    proj = tmp_path / "hist_proj"
    (proj / "data").mkdir(parents=True)
    # Build minimal Project-like namespace to test run_prep_fullmap file export
    class _DummyP(SimpleNamespace):
        def record(self, fn, df):
            p = self.PROJECT / "data" / fn
            df.to_excel(p, index=False)
            return df
    p_obj = _DummyP(PROJECT=proj, HISTORY_FILE="h.csv", QA_MAP_FILE=None, current=cur, history=hist_clean)
    hf.run_prep_fullmap(p_obj)
    assert (proj / "data" / "4.1_2map_fullqa.xlsx").is_file()
    assert (proj / "data" / "4.1_2qa_map_template.xlsx").is_file()
    assert (proj / "data" / "4.1_2ai_match_prompt.txt").is_file()

    fmap = p_obj.fullmap
    assert fmap.loc[fmap["history_qa"].str.startswith("advising"), "match_status"].iloc[0] == "matched"
    assert fmap.loc[fmap["history_qa"].str.startswith("Retired"), "match_status"].iloc[0] == "unmatched"

    # Reload edited 4.1_2qa_map_template.xlsx (retaining extra helper columns, leaving Retired blank = explicit exclude)
    tpl_df = pd.read_excel(proj / "data" / "4.1_2qa_map_template.xlsx")
    fmap2 = hf.prep_fullmap(cur, hist_clean, mapping=tpl_df)
    assert (fmap2["match_status"] == "unmatched").sum() == 0
    assert fmap2.loc[fmap2["history_qa"].str.startswith("Retired"), "match_status"].iloc[0] == "excluded"
def test_stage4_history_collision_detection_prompt_and_guards(tmp_path: Path):
    from types import SimpleNamespace
    import pytest
    import helperfunction as hf

    # 1) prep_history cleans float years (2025.0 -> year:2025) and rejects duplicate source rows
    dup_src = pd.DataFrame({
        "question": ["Q1", "Q1"],
        "answer": ["Yes", "Yes"],
        "group": [2025.0, "2025"],
        "percent": [0.5, 0.6],
    })
    with pytest.raises(ValueError, match="duplicate rows in the source history file"):
        hf.prep_history(dup_src, layout="long")

    # 2) Multi-year history with:
    #    - "Advising satisfaction Satisfied" (2025) -> auto-matched
    #    - "Advising satisfaction Somewhat satisfied" (2025) -> unmatched (must NOT collide with Satisfied in 2025!)
    #    - "Old advising 2024 Satisfied" (2024) -> unmatched (CAN validly map to Satisfied in 2024!)
    #    - "Retired Q Yes" (2025) -> unmatched (should be excluded via blank or placeholder)
    hist_raw = pd.DataFrame({
        "question": [
            "Advising satisfaction",
            "Advising satisfaction",
            "Old advising 2024",
            "Retired Q",
        ],
        "answer": ["Satisfied", "Somewhat satisfied", "Satisfied", "Yes"],
        "group": [2025.0, 2025.0, 2024.0, 2025.0],
        "percent": ["56%", "20%", "52%", "40%"],
    })
    hist_clean = hf.prep_history(hist_raw, layout="auto")
    assert set(hist_clean["group"]) == {"year:2025", "year:2024"}

    cur = pd.DataFrame({
        "current_qa": ["Advising satisfaction Satisfied", "Campus belonging Agree"],
        "question": ["Advising satisfaction", "Campus belonging"],
        "answer": ["Satisfied", "Agree"],
        "question_type": ["regular question", "regular question"],
        "group": ["year:2026", "year:2026"],
        "percent": [0.61, 0.70],
        "total_n": [100, 100],
        "count": [61, 70],
    })

    proj = tmp_path / "hist_collision_proj"
    (proj / "data").mkdir(parents=True)

    class _DummyP(SimpleNamespace):
        def record(self, fn, df):
            p = self.PROJECT / "data" / fn
            df.to_excel(p, index=False)
            return df

    p_obj = _DummyP(PROJECT=proj, HISTORY_FILE="h.csv", QA_MAP_FILE=None, current=cur, history=hist_clean)
    hf.run_prep_fullmap(p_obj)

    # Verify AI prompt includes collision-prevention rules, qa_map.xlsx export, and already-claimed year context
    prompt_txt = (proj / "data" / "4.1_2ai_match_prompt.txt").read_text(encoding="utf-8")
    assert "qa_map.xlsx" in prompt_txt
    assert "STRICT 1-TO-1 PER YEAR" in prompt_txt
    assert "Advising satisfaction Satisfied  [already claimed in: 2025]" in prompt_txt
    assert "Advising satisfaction Somewhat satisfied  [years: 2025]" in prompt_txt
    assert "Old advising 2024 Satisfied  [years: 2024]" in prompt_txt

    # 3) If AI/user STILL maps "Somewhat satisfied" (2025) to already-claimed "Satisfied" (2025),
    #    prep_fullmap flags ERROR: DUPLICATE_TARGET_SAME_YEAR and update_history reports exact colliding items!
    bad_map = pd.DataFrame({
        "history_qa": [
            "Advising satisfaction Somewhat satisfied",
            "Old advising 2024 Satisfied",
            "Retired Q Yes",
        ],
        "current_qa": [
            "Advising satisfaction Satisfied",
            "Advising satisfaction Satisfied",
            "N/A",
        ],
    })
    fmap_bad = hf.prep_fullmap(cur, hist_clean, mapping=bad_map)
    dup_rows = fmap_bad.loc[fmap_bad["flag"].eq("ERROR: DUPLICATE_TARGET_SAME_YEAR")]
    assert set(dup_rows["history_qa"]) == {
        "Advising satisfaction Satisfied",
        "Advising satisfaction Somewhat satisfied",
    }
    # 2024 mapping to the SAME current_qa is NOT a collision because it is in a different year!
    assert fmap_bad.loc[fmap_bad["history_qa"].eq("Old advising 2024 Satisfied"), "flag"].iloc[0] == "OK"
    # "N/A" placeholder is cleanly treated as excluded
    assert fmap_bad.loc[fmap_bad["history_qa"].eq("Retired Q Yes"), "match_status"].iloc[0] == "excluded"

    with pytest.raises(ValueError, match=r"\[year:2025\] 'Advising satisfaction Satisfied'"):
        hf.update_history(hist_clean, fmap_bad)

    # 4) Fixed map: leave 2025 Somewhat satisfied blank, keep 2024 mapping -> passes 4.2 and 4.3 cleanly!
    good_map = pd.DataFrame({
        "history_qa ": [
            "Advising satisfaction Somewhat satisfied",
            "Old advising 2024 Satisfied",
            "Retired Q Yes",
        ],
        "current_qa": [
            "",
            "Advising satisfaction Satisfied",
            "",
        ],
        "notes": ["Uncollapsed option in 2025 - excluded", "2024 reworded match", "Retired"],
    })
    fmap_good = hf.prep_fullmap(cur, hist_clean, mapping=good_map)
    assert (fmap_good["flag"].str.startswith("ERROR:")).sum() == 0
    hist_updated = hf.update_history(hist_clean, fmap_good)
    merged = hf.merge_history_current(cur, hist_updated)
    assert set(merged.loc[merged["question"].eq("Advising satisfaction"), "group"]) == {
        "year:2024", "year:2025", "year:2026"
    }

    # 5) Invalid manual current_qa is flagged distinctly as ERROR: INVALID_MAPPED_CURRENT_QA
    typo_map = pd.DataFrame({
        "history_qa": ["Old advising 2024 Satisfied"],
        "current_qa": ["Totally invented wording"],
    })
    fmap_typo = hf.prep_fullmap(cur, hist_clean, mapping=typo_map)
    assert fmap_typo.loc[fmap_typo["history_qa"].eq("Old advising 2024 Satisfied"), "flag"].iloc[0] == "ERROR: INVALID_MAPPED_CURRENT_QA"

    # 6) Current year accidentally present in history triggers clear YEAR-overlap hint in 4.3
    hist_same_yr = hist_updated.copy()
    hist_same_yr["group"] = "year:2026"
    with pytest.raises(ValueError, match="YEAR has been updated"):
        hf.merge_history_current(cur, hist_same_yr.drop_duplicates(["question", "answer", "group"]))
def test_project_status_reports_stage8_9_10_12_accurately(tmp_path: Path, capsys):
    import survey_assess as sa

    proj = tmp_path / "status_proj"
    (proj / "data").mkdir(parents=True)
    (proj / "output").mkdir(parents=True)

    # Initialized
    sa.project_status(proj)
    out = capsys.readouterr().out
    assert "survey inspect" in out

    # Stage 7 only
    (proj / "output" / "7.1tableau.xlsx").write_bytes(b"x")
    sa.project_status(proj)
    out = capsys.readouterr().out
    assert "Generated output/7.1tableau.xlsx" in out
    assert "survey run --through 8" in out

    # Partial Stage 8: data/8.1overall_pct.xlsx exists, but output/ has no PNGs or Word chart books yet
    (proj / "data" / "8.1overall_pct.xlsx").write_bytes(b"x")
    sa.project_status(proj)
    out = capsys.readouterr().out
    assert "Step 8 intermediate tables exist" in out
    assert "PNG charts or Word chartbook not yet exported" in out

    # Full Stage 8: PNG + report_for_overall.docx exist -> should NOT tell user to run --through 8 again!
    (proj / "output" / "overall").mkdir()
    (proj / "output" / "overall" / "regular_1_Q1.png").write_bytes(b"png")
    (proj / "output" / "overall" / "report_for_overall.docx").write_bytes(b"docx")
    sa.project_status(proj)
    out = capsys.readouterr().out
    assert "Step 8 group charts exported" in out
    assert "1 PNG" in out
    assert "overall/report_for_overall.docx" in out
    assert "survey run --through 9" in out

    # Stage 9 report
    (proj / "output" / "status_proj.pdf").write_bytes(b"pdf")
    sa.project_status(proj)
    out = capsys.readouterr().out
    assert "Step 9 report rendered" in out
    assert "survey run --through 10" in out

    # Stage 10 PPTX
    (proj / "output" / "status_proj.pptx").write_bytes(b"pptx")
    sa.project_status(proj)
    out = capsys.readouterr().out
    assert "Step 10 PPTX rendered" in out
    assert "11.1_1rawtx.txt" in out

    # Stage 12 regression ready
    (proj / "output" / "12_student_regression_ready.xlsx").write_bytes(b"xlsx")
    sa.project_status(proj)
    out = capsys.readouterr().out
    assert "output/12_student_regression_ready.xlsx" in out
    assert "8:Charts ✓" in out and "12:RegPrep ✓" in out
