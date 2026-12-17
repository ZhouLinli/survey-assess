from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pandas as pd
import pytest


def test_email_keys_ppid_float_leading_zeros_and_whitespace():
    import helperfunction as hf

    raw = pd.Series(
        [10042.0, "10042", " 001042 ", "001042.0", "001042.00", " P0000123 ", "p0000123", "", "   ", None, np.nan],
        dtype=object,
    )
    keys = hf.email_keys(raw, local_part=False)
    assert keys.iloc[0] == "10042"
    assert keys.iloc[1] == "10042"
    assert keys.iloc[2] == "001042"
    assert keys.iloc[3] == "001042"
    assert keys.iloc[4] == "001042"
    assert keys.iloc[5] == "p0000123"
    assert keys.iloc[6] == "p0000123"
    assert pd.isna(keys.iloc[7])
    assert pd.isna(keys.iloc[8])
    assert pd.isna(keys.iloc[9])
    assert pd.isna(keys.iloc[10])

    # local_part=True still works for email addresses
    emails = pd.Series([" Alice@University.edu ", "bob@dept.edu", None], dtype=object)
    local = hf.email_keys(emails, local_part=True)
    assert local.iloc[0] == "alice"
    assert local.iloc[1] == "bob"
    assert pd.isna(local.iloc[2])


def test_prepare_population_lookup_derived_whitespace_and_guards():
    import helperfunction as hf

    roster = pd.DataFrame({
        " Student PPID ": [1001.0, "001002", "P0000003"],
        "Class Level": [" FR ", "SO", "SR "],
        "Residency": ["R", " C ", "R"],
        "Major Code": [101.0, "102", " 103 "],
        "Associations": ["Varsity Basketball", "Chess Club", "Soccer Team"],
        "Full Name": ["Alice", "Bob", "Cara"],
    })
    lookup = pd.DataFrame({
        " curriculum ": ["101", 102.0, "103"],
        "school": ["Engineering", "Arts", "Business"],
    })

    pop = hf.prepare_population(
        roster=roster,
        key="ppid",
        columns=["class", "res_comm", "school", "athlete"],
        rename={
            "Student PPID": "ppid",
            "Class Level": "class",
            "Residency": "res_comm",
            "Major Code": "curriculum",
            "Associations": "associations",
        },
        replacements={"school": {"Arts": "Arts & Sciences"}},
        lookup=lookup,
        lookup_key="curriculum",
        use_defaults=True,
        derived={
            "athlete": lambda r: r["associations"]
            .astype("string")
            .str.contains("Basketball|Soccer", na=False)
            .map({True: "Athlete", False: "Non-athlete"})
        },
    )
    assert list(pop.columns) == ["ppid", "demo_class", "demo_res_comm", "demo_school", "demo_athlete"]
    assert pop["demo_class"].tolist() == ["Freshman", "Sophomore", "Senior"]
    assert pop["demo_res_comm"].tolist() == ["Resident", "Commuter", "Resident"]
    assert pop["demo_school"].tolist() == ["Engineering", "Arts & Sciences", "Business"]
    assert pop["demo_athlete"].tolist() == ["Athlete", "Non-athlete", "Athlete"]

    # Guard: POP_COLUMNS must not include POP_KEY
    with pytest.raises(ValueError, match="POP_COLUMNS"):
        hf.prepare_population(
            roster=roster,
            key="ppid",
            columns=["ppid", "class"],
            rename={"Student PPID": "ppid", "Class Level": "class"},
            replacements={},
        )


def test_merge_gp_and_diagnostics_for_ppid_edge_cases():
    import helperfunction as hf

    # 1) Float .0 + whitespace + leading zero preserved -> 100% match
    survey_df = pd.DataFrame({
        "ppid": ["10042", " 001043 ", "P0000123", None],
        "Advising": ["Satisfied", "Dissatisfied", "Satisfied", "Satisfied"],
    })
    roster_df = pd.DataFrame({
        "ppid": [10042.0, "001043.0", "p0000123"],
        "demo_class": ["Freshman", "Sophomore", "Senior"],
    })
    diag = hf.diagnose_merge_gp(survey_df, roster_df, left_key="ppid", right_key="ppid", local_part=False)
    assert (diag.loc[diag["check_item"] == "column_overlap", "flag"] == "OK").all()
    assert (diag.loc[diag["check_item"] == "roster_key_uniqueness", "flag"] == "OK").all()
    assert (diag.loc[diag["check_item"] == "key_format_normalization", "flag"] == "OK").all()
    assert "survey=1, roster=2" in diag.loc[diag["check_item"] == "key_format_normalization", "metric_value"].iloc[0]

    merged = hf.merge_gp(survey_df, roster_df, left_key="ppid", right_key="ppid", local_part=False)
    assert len(merged) == 4
    assert merged["demo_class"].iloc[:3].tolist() == ["Freshman", "Sophomore", "Senior"]
    assert pd.isna(merged["demo_class"].iloc[3])

    # 2) Leading-zero mismatch + EMAIL_KEY=True on ppid + empty POP_COLUMNS warnings
    survey_lz = pd.DataFrame({"ppid": ["1042", "1043"]})
    roster_lz = pd.DataFrame({"ppid": ["001042", "001043"]})
    diag_lz = hf.diagnose_merge_gp(survey_lz, roster_lz, left_key="ppid", right_key="ppid", local_part=True)
    assert (diag_lz["flag"] == "WARN: LEADING_ZERO_MISMATCH").any()
    assert (diag_lz["flag"] == "WARN: EMAIL_KEY_ON_NON_EMAIL").any()
    assert (diag_lz["flag"] == "WARN: EMPTY_POP_COLUMNS").any()

    # 3) Duplicate roster keys after float normalization raises friendly ValueError in merge_gp
    dup_roster = pd.DataFrame({"ppid": [10042.0, " 10042 "], "demo_class": ["FR", "SO"]})
    with pytest.raises(ValueError, match="2.1_2_0merge_gp_prep.xlsx"):
        hf.merge_gp(survey_df, dup_roster, left_key="ppid", right_key="ppid", local_part=False)


def test_stage7_case_underscore_space_insensitive_and_masked_practical_diff():
    import helperfunction as hf

    # Table after 6.5camel: "res_comm" -> "Res comm", "class" -> "Class"
    tbl = pd.DataFrame([
        # Res comm (2 groups, large counts -> chi2)
        {"ORIGIONAL_question": "Q1", "question": "Q1", "original_answer": "Agree", "answer": "Agree",
         "subanswer": np.nan, "group_sec": "Res comm", "group_detail": "Resident", "group_detail_num": 1,
         "question_type": "Regular question", "count": 45.0, "total_n": 50.0, "percent": 0.90, "percent_txt": "90%"},
        {"ORIGIONAL_question": "Q1", "question": "Q1", "original_answer": "Agree", "answer": "Agree",
         "subanswer": np.nan, "group_sec": "Res comm", "group_detail": "Commuter", "group_detail_num": 2,
         "question_type": "Regular question", "count": 20.0, "total_n": 50.0, "percent": 0.40, "percent_txt": "40%"},
        # Class (2 valid groups + 1 masked tiny group -> must NOT skip practical_difference!)
        {"ORIGIONAL_question": "Q1", "question": "Q1", "original_answer": "Agree", "answer": "Agree",
         "subanswer": np.nan, "group_sec": "Class", "group_detail": "Freshman", "group_detail_num": 1,
         "question_type": "Regular question", "count": 30.0, "total_n": 40.0, "percent": 0.75, "percent_txt": "75%"},
        {"ORIGIONAL_question": "Q1", "question": "Q1", "original_answer": "Agree", "answer": "Agree",
         "subanswer": np.nan, "group_sec": "Class", "group_detail": "Senior", "group_detail_num": 2,
         "question_type": "Regular question", "count": 20.0, "total_n": 40.0, "percent": 0.50, "percent_txt": "50%"},
        {"ORIGIONAL_question": "Q1", "question": "Q1", "original_answer": "Agree", "answer": "Agree",
         "subanswer": np.nan, "group_sec": "Class", "group_detail": "Non-Matriculant", "group_detail_num": 3,
         "question_type": "Regular question", "count": np.nan, "total_n": 2.0, "percent": np.nan, "percent_txt": "masked"},
    ])

    # Pass raw/mixed names: "res_comm", "Res Comm", "class", "demo_class"
    tested = hf.test_groups(tbl, ["res_comm", "class"])
    res_rows = tested[tested["group_sec"] == "Res comm"]
    assert res_rows["p_value"].notna().all()
    assert (res_rows["sig"] == "***").all()
    assert (res_rows["test_method"] == "chi2").all()

    cls_unmasked = tested[(tested["group_sec"] == "Class") & (tested["percent_txt"] != "masked")]
    cls_masked = tested[(tested["group_sec"] == "Class") & (tested["percent_txt"] == "masked")]
    assert cls_unmasked["p_value"].notna().all()
    assert cls_masked["p_value"].isna().all()
    assert (cls_masked["test_method"] == "not_tested").all()

    # Practical difference with masked tiny subgroup present
    triple_tick = "'" * 3
    prac = hf.practical_difference(tested, ["Res Comm", "demo_class"])
    assert (prac.loc[prac["group_sec"] == "Res comm", "range_pp"] == 50.0).all()
    assert (prac.loc[prac["group_sec"] == "Res comm", "practicalSig"] == triple_tick).all()
    assert (prac.loc[(prac["group_sec"] == "Class") & (prac["percent_txt"] != "masked"), "range_pp"] == 25.0).all()
    assert (prac.loc[(prac["group_sec"] == "Class") & (prac["percent_txt"] != "masked"), "practicalSig"] == triple_tick).all()
    assert prac.loc[(prac["group_sec"] == "Class") & (prac["percent_txt"] == "masked"), "range_pp"].isna().all()

    # tableau_output: INCLUDE_GROUPS & GROUP_LABELS case/underscore/space insensitive
    final_tbl = hf.tableau_output(
        prac,
        include=["RES_COMM", "class"],
        rename={"Res Comm": "Residency", "class": "Class Level"},
    )
    assert set(final_tbl["group_sec"].unique()) == {"Residency", "Class Level"}
    assert (final_tbl.loc[final_tbl["group_sec"] == "Residency", "statistical significance"] == "p < 0.001").all()
    assert (final_tbl.loc[final_tbl["group_sec"] == "Residency", "practical significance"] == "50 percentage points").all()


def test_group_comparison_helpers_crosstab_self_skip_and_sig_charts_only(tmp_path: Path):
    import helperfunction as hf

    # 1) crosstab_gp raises friendly ValueError with close-match hint for typo
    df_ct = pd.DataFrame({"ppid": ["1", "2"], "First gen status": ["Yes", "No"]})
    with pytest.raises(ValueError, match="First gen status"):
        hf.crosstab_gp(df_ct, ["First gen stat"])

    # 2) summarize_answers does NOT falsely drop "Class size satisfaction" when grouped by demo_class
    df_sum = pd.DataFrame({
        "ppid": ["1", "2", "3", "4"],
        "Class size satisfaction": ["Satisfied", "Satisfied", "Dissatisfied", "Satisfied"],
        "class": ["Freshman", "Freshman", "Senior", "Senior"],
        "demo_class": ["Freshman", "Freshman", "Senior", "Senior"],
    })
    out = hf.summarize_answers(
        df_sum,
        {"Class size satisfaction": ["Class size satisfaction"], "class": ["class"]},
        id_col="ppid",
        groups=["demo_class"],
        multi=False,
    )
    assert "Class size satisfaction" in set(out["question"])
    assert "class" not in set(out["question"])

    # 3) SIG_CHARTS_ONLY matches flexibly & handles NaN sig safely without selecting non-sig rows
    chart_tbl = pd.DataFrame([
        {"subsec_txt": "S1", "question": "Q_sig", "answer": "Agree", "original_answer": "Agree",
         "subanswer": np.nan, "ans_num": 1, "group_sec": "Class Level", "group_detail": "Freshman",
         "group_detail_num": 1, "question_type": "Regular question", "count": 40, "total_n": 50,
         "percent": 0.80, "percent_txt": "80%", "sig": "**", "range_pp": 30.0},
        {"subsec_txt": "S1", "question": "Q_sig", "answer": "Agree", "original_answer": "Agree",
         "subanswer": np.nan, "ans_num": 1, "group_sec": "Class Level", "group_detail": "Senior",
         "group_detail_num": 2, "question_type": "Regular question", "count": 25, "total_n": 50,
         "percent": 0.50, "percent_txt": "50%", "sig": "**", "range_pp": 30.0},
        {"subsec_txt": "S1", "question": "Q_nonsig", "answer": "Agree", "original_answer": "Agree",
         "subanswer": np.nan, "ans_num": 1, "group_sec": "Class Level", "group_detail": "Freshman",
         "group_detail_num": 1, "question_type": "Regular question", "count": 26, "total_n": 50,
         "percent": 0.52, "percent_txt": "52%", "sig": np.nan, "range_pp": 2.0},
        {"subsec_txt": "S1", "question": "Q_nonsig", "answer": "Agree", "original_answer": "Agree",
         "subanswer": np.nan, "ans_num": 1, "group_sec": "Class Level", "group_detail": "Senior",
         "group_detail_num": 2, "question_type": "Regular question", "count": 25, "total_n": 50,
         "percent": 0.50, "percent_txt": "50%", "sig": np.nan, "range_pp": 2.0},
    ])
    p = SimpleNamespace(
        table=chart_tbl,
        CHART_GROUPS={},
        AUTO_CHART_DEMO_GROUPS=True,
        CLEAR_OLD_CHART_IMAGES=False,
        SIG_CHARTS_ONLY=["Class Level"],  # Display name instead of folder slug "class_level"
        output=tmp_path / "output",
        record=lambda fn, df: df,
    )
    hf.run_select_chart_data(p, min_count=None, min_points=10, exclude_question=None)
    assert "siggroup/class_level" in p.chart_sets
    assert set(p.chart_sets["siggroup/class_level"]["question"]) == {"Q_sig"}


def test_end_to_end_ppid_population_merge_and_group_comparison(tmp_path: Path, capsys):
    import survey_assess as sa

    proj = sa.new_project("2026_ppid_group_study", year=2026, dest=tmp_path)

    # Synthetic survey with leading-zero ppids & whitespace
    n = 40
    ppids_survey = [f"00{1000 + i}" if i % 2 == 0 else f" 00{1000 + i} " for i in range(n)]
    survey_df = pd.DataFrame({
        "Student ID": ppids_survey,
        "Class size satisfaction": (["Satisfied"] * 18 + ["Dissatisfied"] * 2) + (["Satisfied"] * 8 + ["Dissatisfied"] * 12),
        "Campus belonging": ["Strongly Agree"] * 15 + ["Agree"] * 5 + ["Disagree"] * 15 + ["Strongly Disagree"] * 5,
        "First gen status": ["First-gen"] * 20 + ["Continuing-gen"] * 20,
    })
    survey_df.to_excel(proj / "data" / "raw.xlsx", index=False)

    # Roster with trailing .0 on string-formatted leading-zero ppids + default FIS codes
    roster_df = pd.DataFrame({
        "PPID": [f"00{1000 + i}.0" for i in range(n)],
        "Class Level": ["FR"] * 20 + ["SR"] * 20,
        "Residency": ["R"] * 20 + ["C"] * 20,
    })
    roster_df.to_excel(proj / "data" / "population_2026.xlsx", index=False)

    setup = proj / "src" / "0.setup"
    (setup / "0_0filepath.py").write_text(
        (setup / "0_0filepath.py").read_text(encoding="utf-8").replace("CHARTS = True", "CHARTS = False"),
        encoding="utf-8",
    )
    (setup / "0_1.1kept_col.py").write_text(
        """FIRST_QUESTION = None
KEEP = []
EXCLUDE = []
RENAME = {"Student ID": "ppid"}
PROTECTED = []
from helperfunction import MIN_ROW_VALUES, MIN_COL_VALUES
MIN_ROW_VALUES = 2
""",
        encoding="utf-8",
    )
    (setup / "0_2population.py").write_text(
        """POP_FILE = "population_2026.xlsx"
POP_KEY = "ppid"
SURVEY_KEY = "ppid"
EMAIL_KEY = False
POP_RENAME = {"PPID": "ppid", "Class Level": "class", "Residency": "res_comm"}
POP_COLUMNS = ["class", "res_comm"]
POP_VALUES = {}
LOOKUP_FILE = None
LOOKUP_KEY = "curriculum"
GROUP_COLUMNS = ["First gen status"]
SKIP_QUESTIONS = []
from helperfunction import USE_POP_DEFAULTS
POP_DERIVED = {}
""",
        encoding="utf-8",
    )
    (setup / "0_7tableau.py").write_text(
        """from helperfunction import MASK_N, WILSON_UNSTABLE_PP, USE_FISHER_FALLBACK
TEST_GROUPS = ["class", "res_comm", "first gen status"]
PRACTICAL_GROUPS = ["Class", "Res Comm", "First gen status"]
INCLUDE_GROUPS = []
GROUP_LABELS = {"class": "Class Level", "res_comm": "Residency"}
""",
        encoding="utf-8",
    )

    assert sa.check_project(proj) == 0
    capsys.readouterr()

    sa.run_pipeline(proj, through=7)

    prep_path = proj / "data" / "2.1_2_0merge_gp_prep.xlsx"
    assert prep_path.is_file()
    prep_df = pd.read_excel(prep_path)
    assert not prep_df["flag"].str.startswith("ERROR:").any()
    assert (prep_df.loc[prep_df["check_item"] == "survey_roster_match_rate", "flag"] == "OK").all()

    tab_path = proj / "output" / "7.1tableau.xlsx"
    assert tab_path.is_file()
    tab = pd.read_excel(tab_path)

    # Verify GROUP_LABELS applied for both "class" and "res_comm"
    assert {"Overall", "Class Level", "Residency", "First gen status"}.issubset(set(tab["group_sec"].unique()))

    # Verify "Class size satisfaction" was NOT dropped for Class Level
    cs_cls = tab[(tab["question"] == "Class size satisfaction") & (tab["group_sec"] == "Class Level")]
    assert not cs_cls.empty
    assert cs_cls["p_value"].notna().all()
    assert (cs_cls["statistical significance"] != "Not tested").all()
    assert cs_cls["range_pp"].notna().all()

    # Verify Residency was actually tested (not silently skipped as "Res comm" vs "Res Comm")
    res_rows = tab[tab["group_sec"] == "Residency"]
    assert not res_rows.empty
    assert (res_rows["statistical significance"] != "Not tested").any()
    assert (res_rows["practical significance"] != "Not compared").any()

    # Verify check_project warns if EMAIL_KEY=True is mistakenly set with ppid
    (setup / "0_2population.py").write_text(
        (setup / "0_2population.py").read_text(encoding="utf-8").replace("EMAIL_KEY = False", "EMAIL_KEY = True"),
        encoding="utf-8",
    )
    capsys.readouterr()
    assert sa.check_project(proj) == 0
    warn_out = capsys.readouterr().out
    assert "EMAIL_KEY = False" in warn_out

    # Verify built-in demo project now tests Residency properly
    demo_proj = sa.run_demo(dest=tmp_path / "demo_check", run_stages=False)
    fp = demo_proj / "src" / "0.setup" / "0_0filepath.py"
    fp.write_text(fp.read_text(encoding="utf-8").replace("CHARTS = True", "CHARTS = False"), encoding="utf-8")
    sa.run_pipeline(demo_proj, through=7)
    demo_tab = pd.read_excel(demo_proj / "output" / "7.1tableau.xlsx")
    assert "Residency" in set(demo_tab["group_sec"].unique())
    demo_res = demo_tab[demo_tab["group_sec"] == "Residency"]
    assert (demo_res["statistical significance"] != "Not tested").any()
    assert (demo_res["practical significance"] != "Not compared").any()


def test_count_question_preserved_from_binary_recode_and_ordered_naturally():
    import helperfunction as hf

    answers = ["3"] * 10 + ["2"] * 8 + ["4 or more"] * 6 + ["1"] * 5 + ["None"] * 3
    df = pd.DataFrame({
        "ppid": [f"P0000{i:03d}" for i in range(len(answers))],
        "How many faculty or staff members do you know well enough to ask for a recommendation?": answers,
        "Overall support rating (1-5)": (["1", "2", "3", "4", "5"] * 7)[:len(answers)],
    })

    recoded, audit, _, _ = hf.recode_value_with_audit(
        df,
        protected=["ppid"],
        overrides={"^(1|2|3)$": "No", "^(4|5|6)$": "Yes"},
        use_defaults=True,
    )
    q_col = "How many faculty or staff members do you know well enough to ask for a recommendation?"
    assert set(recoded[q_col].dropna().unique()) == {"None", "1", "2", "3", "4 or more"}
    q_audit = audit.loc[audit["column"] == q_col].iloc[0]
    assert q_audit["role"] == "count_distribution"
    assert q_audit["flag"] == "OK (non-scale)"

    assert set(recoded["Overall support rating (1-5)"].dropna().unique()) == {"Yes", "No"}

    pct_tbl = hf.single_pct(recoded, [q_col], "ppid")
    filtered = hf.filter_pct(pct_tbl)
    assert set(filtered["answer"].unique()) == {"None", "1", "2", "3", "4 or more"}

    filtered["section"] = "1.Mentoring"
    ranked = hf.rank_answers(filtered)
    order_map = ranked.set_index("answer")["ans_num"].to_dict()
    assert order_map["None"] < order_map["1"] < order_map["2"] < order_map["3"] < order_map["4 or more"]

    custom_tbl = pd.DataFrame({
        "section": ["S1"] * 4,
        "question": ["Weekly commuting time"] * 4,
        "answer": ["7 or more hours", "1-3 hours", "Less than 1 hour", "4-6 hours"],
        "group": ["overall"] * 4,
        "percent": [0.10, 0.45, 0.25, 0.20],
    })
    ranked_custom = hf.rank_answers(custom_tbl)
    cmap = ranked_custom.set_index("answer")["ans_num"].to_dict()
    assert cmap["Less than 1 hour"] < cmap["1-3 hours"] < cmap["4-6 hours"] < cmap["7 or more hours"]


def test_please_specify_options_routed_to_qual():
    import helperfunction as hf

    df = pd.DataFrame({
        "ppid": [f"P0000{i:03d}" for i in range(10)],
        "Other (please specify):Which resources did you use?": ["Other (please specify)", None] * 5,
        "Prefer to self-describe (Please specify):Gender identity": ["Prefer to self-describe (Please specify)"] + [None] * 9,
        "Tutoring:Which resources did you use?": ["Tutoring", None] * 5,
    })
    qual, quan = hf.split_qualquan(df, protected=["ppid"])
    assert "Other (please specify):Which resources did you use?" in qual.columns
    assert "Prefer to self-describe (Please specify):Gender identity" in qual.columns
    assert "Tutoring:Which resources did you use?" in quan.columns
    assert "Other (please specify):Which resources did you use?" not in quan.columns


def test_dynamic_population_auto_detect_major_to_school_and_unmapped_prep(tmp_path: Path, monkeypatch):
    import survey_assess as sa

    local_dir = tmp_path / "inst_local_overrides"
    local_dir.mkdir()
    pd.DataFrame({
        "curriculum": ["Finance", "Computer Science"],
        "school": ["School of Business", "College of Engineering"],
    }).to_excel(local_dir / "major_to_school.xlsx", index=False)
    monkeypatch.setenv("SURVEY_ASSESS_LOCAL_DIR", str(local_dir))

    proj = sa.new_project("2026_zero_config_pop", year=2026, dest=tmp_path)
    n = 40
    ppids = [f"P0000{100 + i}" for i in range(n)]

    survey_df = pd.DataFrame({
        "Institution ID": ppids,
        "How many faculty or staff members do you know well enough to ask for advice?": (
            ["None", "1", "2", "3", "4 or more"] * 8
        ),
        "Campus belonging": (["Strongly Agree"] * 18 + ["Disagree"] * 2) + (["Agree"] * 8 + ["Strongly Disagree"] * 12),
        "Other (please specify):Campus services": ["Other (please specify)", None] * 20,
    })
    survey_df.to_excel(proj / "data" / "raw.xlsx", index=False)

    majors = (
        ["Finance"] * 10
        + ["Computer Science"] * 10
        + ["Nursing"] * 10
        + ["Quantitative Finance & FinTech"] * 6
        + ["Quantum Robotics Systems"] * 4
    )
    roster_df = pd.DataFrame({
        "Banner Person Key": ppids,
        "First Name": [f"Student{i}" for i in range(n)],
        "Student Email": [f"s{i}@university.edu" for i in range(n)],
        "Class Level": ["FR"] * 20 + ["SR"] * 20,
        "Gender Identity": ["F", "M"] * 20,
        "Res Comm": ["R"] * 20 + ["C"] * 20,
        "Primary Major": majors,
    })
    roster_df.to_excel(proj / "data" / "population_2026.xlsx", index=False)

    setup = proj / "src" / "0.setup"
    (setup / "0_0filepath.py").write_text(
        (setup / "0_0filepath.py").read_text(encoding="utf-8").replace("CHARTS = True", "CHARTS = False"),
        encoding="utf-8",
    )
    # POP_FILE = "auto" is now enabled by default in newly created projects!
    assert 'POP_FILE = "auto"' in (setup / "0_2population.py").read_text(encoding="utf-8")

    assert sa.check_project(proj) == 0
    sa.run_pipeline(proj, through=7)

    pop_prep = proj / "data" / "2.1_1_0pop_prep.xlsx"
    assert pop_prep.is_file()
    col_audit = pd.read_excel(pop_prep, sheet_name="Column_Auto_Detect")
    unmapped = pd.read_excel(pop_prep, sheet_name="Unmapped_Majors")
    sources = pd.read_excel(pop_prep, sheet_name="Active_Major_Sources")

    role_map = col_audit.set_index("raw_column")["detected_role"].to_dict()
    assert role_map["Banner Person Key"] == "ppid_key"
    assert role_map["First Name"] == "skipped_pii"
    assert role_map["Student Email"] == "skipped_pii"
    assert role_map["Class Level"] == "auto_demo"
    assert role_map["Res Comm"] == "auto_demo"

    assert list(unmapped.columns[:2]) == ["curriculum", "guessed_school"]
    unmapped_map = unmapped.set_index("curriculum")["guessed_school"].to_dict()
    assert set(unmapped_map.keys()) == {"Quantitative Finance & FinTech", "Quantum Robotics Systems"}
    assert unmapped_map["Quantitative Finance & FinTech"] == "School of Business"
    assert unmapped_map["Quantum Robotics Systems"] == "College of Engineering"
    assert (sources["layer"] == "Coverage Check").any()

    pop_out = pd.read_csv(proj / "data" / "2.1_1pop_gp.csv")
    assert "demo_First Name" not in pop_out.columns
    assert "demo_Student Email" not in pop_out.columns
    assert {"ppid", "demo_class", "demo_gender", "demo_res_comm", "demo_school"}.issubset(set(pop_out.columns))
    assert "School of Business" in set(pop_out["demo_school"].dropna())
    assert "College of Engineering" in set(pop_out["demo_school"].dropna())
    assert "Health Sciences" in set(pop_out["demo_school"].dropna())

    # Use keep_default_na=False so literal answer "None" is not parsed as NaN by pandas.read_excel
    tab = pd.read_excel(proj / "output" / "7.1tableau.xlsx", keep_default_na=False, na_values=[""])
    assert {"Class Level", "Residency", "School / College", "Gender"}.issubset(set(tab["group_sec"].unique()))
    for grp in ("Class Level", "Residency"):
        sub = tab[tab["group_sec"] == grp]
        assert (sub["statistical significance"] != "Not tested").any()
        assert (sub["practical significance"] != "Not compared").any()

    cnt_rows = tab[
        tab["question"].str.contains("How many faculty or staff", case=False, na=False)
        & (tab["group_sec"] == "Overall")
    ].sort_values("ans_num")
    assert cnt_rows["answer"].astype(str).tolist() == ["None", "1", "2", "3", "4 or more"]
    assert not tab["question"].str.contains("please specify", case=False, na=False).any()


def test_crosstab_group_auto_suggest_dedup_and_auto_mode(tmp_path: Path, capsys):
    import helperfunction as hf

    n = 30
    df = pd.DataFrame({
        "ppid": [f"P0000{i:03d}" for i in range(n)],
        "demo_gender": ["Female"] * 15 + ["Male"] * 15,
        # High-confidence survey demographic NOT in roster -> SUGGEST (high) & recommended_for_auto=True
        "First gen status": ["First-gen"] * 14 + ["Continuing-gen"] * 16,
        # Medium-confidence contextual cut -> SUGGEST (medium), NOT auto-enabled
        "Course modality": ["In-person"] * 12 + ["Hybrid"] * 10 + ["Online"] * 8,
        # Survey demographic already covered by roster demo_gender -> INFO: COVERED_BY_ROSTER
        "Gender identity": ["Female"] * 15 + ["Male"] * 15,
        # Pure recoded attitude scale -> MUST NOT be suggested!
        "Campus belonging": ["Agree"] * 20 + ["Disagree"] * 10,
        # Checkbox column -> MUST NOT be suggested!
        "Art:Campus clubs": ["Art", None] * 15,
        # Constant single-value column -> INFO: CONSTANT_SKIP_CANDIDATE
        "Survey wave": ["Fall 2026"] * n,
    })

    prep = hf.suggest_crosstab_groups(df, id_col="ppid", min_n=5)
    by_col = prep.set_index("column").to_dict(orient="index")

    assert by_col["First gen status"]["flag"] == "SUGGEST: GROUP_COLUMN (high)"
    assert by_col["First gen status"]["recommended_for_auto"] is True
    assert by_col["Course modality"]["flag"] == "SUGGEST: GROUP_COLUMN (medium)"
    assert by_col["Course modality"]["recommended_for_auto"] is False
    assert by_col["Gender identity"]["flag"] == "INFO: COVERED_BY_ROSTER"
    assert by_col["Gender identity"]["covered_by_roster"] == "demo_gender"
    assert by_col["Survey wave"]["flag"] == "INFO: CONSTANT_SKIP_CANDIDATE"
    assert "Campus belonging" not in by_col
    assert "Art:Campus clubs" not in by_col

    # 1) Default GROUP_COLUMNS=[] -> saves 2.3_0crosstab_gp_prep.xlsx & prints copy-paste snippet to stdout
    class _DummyP(SimpleNamespace):
        def record(self, fn, frame):
            out_p = self.PROJECT / "data" / fn
            out_p.parent.mkdir(parents=True, exist_ok=True)
            if fn.endswith(".csv"):
                frame.to_csv(out_p, index=False)
            else:
                frame.to_excel(out_p, index=False)
            return frame

    p_suggest = _DummyP(
        PROJECT=tmp_path / "p_suggest",
        df=df.copy(),
        ID="ppid",
        SURVEY_KEY="ppid",
        GROUP_COLUMNS=[],
        SKIP_QUESTIONS=[],
        MASK_N=5,
        AUTO_SUGGEST_GROUP_COLUMNS=True,
    )
    capsys.readouterr()
    hf.run_crosstab_gp(p_suggest)
    printed = capsys.readouterr().out
    assert (p_suggest.PROJECT / "data" / "2.3_0crosstab_gp_prep.xlsx").is_file()
    assert "src/0.setup/0_2population.py" in printed
    assert "GROUP_COLUMNS =" in printed
    assert "First gen status" in printed
    assert "demo_gender" in printed
    assert "demo_First gen status" not in p_suggest.df.columns

    # 2) GROUP_COLUMNS="auto" -> automatically creates demo_First gen status, skips Gender identity & Course modality
    p_auto = _DummyP(
        PROJECT=tmp_path / "p_auto",
        df=df.copy(),
        ID="ppid",
        SURVEY_KEY="ppid",
        GROUP_COLUMNS="auto",
        SKIP_QUESTIONS=[],
        MASK_N=5,
        AUTO_SUGGEST_GROUP_COLUMNS=True,
    )
    hf.run_crosstab_gp(p_auto)
    assert "demo_First gen status" in p_auto.df.columns
    assert "demo_Gender identity" not in p_auto.df.columns
    assert "demo_Course modality" not in p_auto.df.columns


def test_survey_new_with_pop_and_history_and_default_auto_discovery(tmp_path: Path, capsys):
    import survey_assess as sa
    from survey_assess.cli import main as cli_main

    src_dir = tmp_path / "inputs"
    src_dir.mkdir()
    n = 30
    ppids = [f"P0000{200 + i}" for i in range(n)]

    raw_src = src_dir / "raw_2026.xlsx"
    pd.DataFrame({
        "Person ID": ppids,
        "Campus belonging": ["Strongly Agree"] * 12 + ["Agree"] * 8 + ["Disagree"] * 10,
        "Advising satisfaction": ["Very Satisfied"] * 15 + ["Satisfied"] * 6 + ["Dissatisfied"] * 9,
        "First gen status": ["First-gen"] * 15 + ["Continuing-gen"] * 15,
    }).to_excel(raw_src, index=False)

    pop_src = src_dir / "population_2026.xlsx"
    pd.DataFrame({
        "PPID": ppids,
        "Class Level": ["FR"] * 15 + ["SR"] * 15,
        "Res Comm": ["R"] * 15 + ["C"] * 15,
    }).to_excel(pop_src, index=False)

    # Simulate passing last year's data/4.3merged.csv directly via --history!
    hist_src = src_dir / "4.3merged.csv"
    pd.DataFrame([
        {"question": "Campus belonging", "answer": "Agree", "group": "year:2025", "count": 21, "total_n": 30, "percent": 0.70, "question_type": "regular question"},
        {"question": "Advising satisfaction", "answer": "Satisfied", "group": "year:2025", "count": 18, "total_n": 30, "percent": 0.60, "question_type": "regular question"},
    ]).to_csv(hist_src, index=False)

    # Case 1: CLI `survey new` with --raw, --population, --history all wired up upfront
    rc = cli_main([
        "new", "2026_full_cli",
        "--raw", str(raw_src),
        "--population", str(pop_src),
        "--history", str(hist_src),
        "--year", "2026",
        "--dest", str(tmp_path),
    ])
    assert rc == 0
    proj1 = tmp_path / "2026_full_cli"
    assert (proj1 / "data" / "raw_2026.xlsx").is_file()
    assert (proj1 / "data" / "population_2026.xlsx").is_file()
    # Auto-prefixed so Step 4.3 writing data/4.3merged.csv never overwrites the input!
    assert (proj1 / "data" / "history_4.3merged.csv").is_file()
    assert "history_4.3merged.csv" in (proj1 / "src" / "0.setup" / "0_4history.py").read_text(encoding="utf-8")

    # Disable charts for fast test execution
    fp1 = proj1 / "src" / "0.setup" / "0_0filepath.py"
    fp1.write_text(fp1.read_text(encoding="utf-8").replace("CHARTS = True", "CHARTS = False"), encoding="utf-8")

    assert sa.check_project(proj1) == 0
    sa.run_pipeline(proj1, through=7)

    tab1 = pd.read_excel(proj1 / "output" / "7.1tableau.xlsx", keep_default_na=False, na_values=[""])
    assert {"Class Level", "Residency", "Year", "Overall"}.issubset(set(tab1["group_sec"].unique()))
    yr_details = set(tab1.loc[tab1["group_sec"] == "Year", "group_detail"].astype(str).str.replace(r"\.0$", "", regex=True))
    assert {"2025", "2026"}.issubset(yr_details)

    # Case 2: Forgot --population & --history during `survey new` -> default "auto" skips cleanly when absent,
    # then auto-discovers BOTH as soon as files are dropped into data/ (zero config edits!)
    proj2 = sa.new_project("2026_auto_drop", raw=raw_src, year=2026, dest=tmp_path)
    assert 'POP_FILE = "auto"' in (proj2 / "src" / "0.setup" / "0_2population.py").read_text(encoding="utf-8")
    assert 'HISTORY_FILE = "auto"' in (proj2 / "src" / "0.setup" / "0_4history.py").read_text(encoding="utf-8")
    fp2 = proj2 / "src" / "0.setup" / "0_0filepath.py"
    fp2.write_text(fp2.read_text(encoding="utf-8").replace("CHARTS = True", "CHARTS = False"), encoding="utf-8")

    # 2a) Absent -> skips cleanly with zero errors
    assert sa.check_project(proj2) == 0
    sa.run_pipeline(proj2, through=7)
    tab2a = pd.read_excel(proj2 / "output" / "7.1tableau.xlsx", keep_default_na=False, na_values=[""])
    assert "Class Level" not in set(tab2a["group_sec"].unique())

    # 2b) Drop population_2026.xlsx & history_2025.csv into data/ with ZERO config edits
    import shutil
    shutil.copy2(pop_src, proj2 / "data" / "population_2026.xlsx")
    shutil.copy2(hist_src, proj2 / "data" / "history_2025.csv")
    capsys.readouterr()
    assert sa.check_project(proj2) == 0
    chk_out = capsys.readouterr().out
    assert "population_2026.xlsx" in chk_out
    assert "history_2025.csv" in chk_out

    sa.run_pipeline(proj2, through=7)
    tab2b = pd.read_excel(proj2 / "output" / "7.1tableau.xlsx", keep_default_na=False, na_values=[""])
    assert {"Class Level", "Residency", "Year", "Overall"}.issubset(set(tab2b["group_sec"].unique()))
    yr_details2 = set(tab2b.loc[tab2b["group_sec"] == "Year", "group_detail"].astype(str).str.replace(r"\.0$", "", regex=True))
    assert {"2025", "2026"}.issubset(yr_details2)


def test_duplicate_curriculum_collision_fixed_and_prep_written_before_error(tmp_path: Path):
    import helperfunction as hf

    # Case 1: Roster has BOTH "Major" AND "Curriculum" (exact real-world trigger of Grouper for 'curriculum' not 1-dimensional!)
    roster_both = pd.DataFrame({
        "PPID": ["P000001", "P000002", "P000003", "P000004"],
        "Major": ["Finance", "Biology", "Nursing", "Robotics"],
        "Curriculum": ["Finance", "Biology", "Nursing", "Robotics"],
        "Class Level": ["FR", "SO", "JR", "SR"],
        "Class": ["FR", "SO", "JR", "SR"],
    })
    pop_df, eff_key, diag_df, col_audit, unmapped, _ = hf.prepare_population_with_audit(
        roster_both, key="ppid", columns=[], rename={}, replacements={}
    )
    assert pop_df is not None
    assert not diag_df["flag"].str.startswith("ERROR:").any()
    assert eff_key == "ppid"
    assert pop_df.columns.is_unique
    assert "demo_school" in pop_df.columns
    assert (col_audit["flag"] == "INFO: DUPLICATE_SEMANTIC_SKIPPED").any()

    # Case 2: Explicit POP_RENAME collision (or duplicate raw headers) MUST write 2.1_1_0pop_prep.xlsx BEFORE raising!
    roster_dup = pd.DataFrame(
        [["P000001", "Finance", "Finance"], ["P000002", "Nursing", "Nursing"]],
        columns=["PPID", "Curriculum", "Curriculum "],
    )
    proj = tmp_path / "dup_pop_proj"
    (proj / "data").mkdir(parents=True)
    roster_dup.to_csv(proj / "data" / "population_2026.csv", index=False)

    class _P(SimpleNamespace):
        def read(self, fn):
            return pd.read_csv(self.PROJECT / "data" / fn, dtype=str)
        def record(self, fn, df):
            return df

    p_obj = _P(
        PROJECT=proj,
        POP_FILE="population_2026.csv",
        POP_KEY="ppid",
        POP_COLUMNS=[],
        POP_RENAME={"Major 1": "curriculum", "Major 2": "curriculum"},
        POP_VALUES={},
        LOOKUP_FILE=None,
        LOOKUP_KEY="curriculum",
        USE_POP_DEFAULTS=True,
        POP_DERIVED={},
        AUTO_DETECT_POP=True,
        USE_BUILTIN_MAJOR_MAP=True,
        PPID_VALUE_PATTERN=hf.PPID_VALUE_PATTERN,
    )
    # Build explicit colliding roster
    pd.DataFrame({
        "PPID": ["P000001", "P000002"],
        "Major 1": ["Finance", "Nursing"],
        "Major 2": ["Economics", "Biology"],
    }).to_csv(proj / "data" / "population_2026.csv", index=False)

    with pytest.raises(ValueError, match="2.1_1_0pop_prep.xlsx"):
        hf.run_prepare_population(p_obj)

    prep_file = proj / "data" / "2.1_1_0pop_prep.xlsx"
    assert prep_file.is_file()
    diag_saved = pd.read_excel(prep_file, sheet_name="Pop_Diagnostics")
    col_saved = pd.read_excel(prep_file, sheet_name="Column_Auto_Detect")
    assert diag_saved.iloc[0]["flag"] == "ERROR: DUPLICATE_POP_COLUMN"
    assert "Step 1 [OPEN]:" in diag_saved.iloc[0]["suggestion"]
    assert (col_saved["flag"].str.startswith("ERROR: DUPLICATE_POP_COLUMN")).sum() == 2


def test_history_prep_crosstab_error_prep_and_group_compare_prep(tmp_path: Path):
    import helperfunction as hf

    # 1) 4.1_1_0history_prep.xlsx written BEFORE prep_history raises on duplicate source rows
    proj = tmp_path / "hist_prep_proj"
    (proj / "data").mkdir(parents=True)
    bad_hist = pd.DataFrame([
        {"question": "Q1", "answer": "Agree", "group": "year:2025", "percent": 0.65},
        {"question": "Q1", "answer": "Agree", "group": "year:2025", "percent": 0.70},
        {"question": "Q2", "answer": "Agree", "group": "year:2026", "percent": 0.55},
    ])
    bad_hist.to_csv(proj / "data" / "history_2025.csv", index=False)

    class _HP(SimpleNamespace):
        def read(self, fn):
            return pd.read_csv(self.PROJECT / "data" / fn, dtype=str)
        def record(self, fn, df):
            out_p = self.PROJECT / "data" / fn
            if fn.endswith(".csv"):
                df.to_csv(out_p, index=False)
            else:
                df.to_excel(out_p, index=False)
            return df

    hp = _HP(
        PROJECT=proj,
        HISTORY_FILE="history_2025.csv",
        HISTORY_LAYOUT="auto",
        YEAR=2026,
        HISTORY_RECENT_YEARS=None,
        HISTORY_EXCLUDE_YEARS=[],
    )
    with pytest.raises(ValueError, match="4.1_1_0history_prep.xlsx"):
        hf.run_prep_history(hp)
    h_prep = proj / "data" / "4.1_1_0history_prep.xlsx"
    assert h_prep.is_file()
    h_diag = pd.read_excel(h_prep)
    assert h_diag.iloc[0]["flag"] == "ERROR: DUPLICATE_HISTORY_SOURCE_ROWS"
    assert (h_diag["flag"] == "WARN: CURRENT_YEAR_IN_HISTORY").any()
    assert "Step 1 [OPEN]:" in h_diag.iloc[0]["suggestion"]

    # 2) 2.3_0crosstab_gp_prep.xlsx logs ERROR: MISSING_GROUP_COLUMN before raising
    cp = _HP(
        PROJECT=proj,
        df=pd.DataFrame({"ppid": ["1", "2"], "First gen status": ["Yes", "No"]}),
        ID="ppid",
        SURVEY_KEY="ppid",
        GROUP_COLUMNS=["First gen stat"],
        SKIP_QUESTIONS=[],
        MASK_N=5,
        AUTO_SUGGEST_GROUP_COLUMNS=True,
    )
    with pytest.raises(ValueError, match="2.3_0crosstab_gp_prep.xlsx"):
        hf.run_crosstab_gp(cp)
    ct_diag = pd.read_excel(proj / "data" / "2.3_0crosstab_gp_prep.xlsx")
    assert ct_diag.iloc[0]["flag"] == "ERROR: MISSING_GROUP_COLUMN"
    assert "First gen status" in ct_diag.iloc[0]["suggestion"]

    # 3) 7.1_0group_compare_prep.xlsx flags unmatched TEST_GROUPS typo & single unmasked subgroup
    tbl = pd.DataFrame([
        {"ORIGIONAL_question": "Q1", "question": "Q1", "original_answer": "Agree", "answer": "Agree",
         "subanswer": np.nan, "group_sec": "Class", "group_detail": "Freshman", "group_detail_num": 1,
         "question_type": "Regular question", "count": 20.0, "total_n": 30.0, "percent": 0.67, "percent_txt": "67%"},
        {"ORIGIONAL_question": "Q1", "question": "Q1", "original_answer": "Agree", "answer": "Agree",
         "subanswer": np.nan, "group_sec": "Class", "group_detail": "Senior", "group_detail_num": 2,
         "question_type": "Regular question", "count": np.nan, "total_n": 2.0, "percent": np.nan, "percent_txt": "masked"},
    ])
    g_diag = hf.diagnose_group_comparison(
        tbl,
        test_groups=["Clas_typo", "Class"],
        practical_groups=["Class"],
        include_groups=[],
        group_labels={},
    )
    assert g_diag.iloc[0]["flag"] == "WARN: UNMATCHED_TEST_GROUPS"
    assert "Class" in g_diag.iloc[0]["suggestion"]
    assert (g_diag["flag"] == "INFO: INSUFFICIENT_UNMASKED_SUBGROUPS").any()


def test_post_run_summary_failure_guidance_and_enhanced_survey_status(tmp_path: Path, capsys, monkeypatch):
    empty_lo = tmp_path / 'isolated_local_overrides'
    empty_lo.mkdir()
    monkeypatch.setenv('SURVEY_ASSESS_LOCAL_DIR', str(empty_lo))
    import survey_assess as sa

    proj = sa.new_project("2026_transparent_ux", year=2026, dest=tmp_path)
    n = 30
    ppids = [f"P0000{300 + i}" for i in range(n)]

    pd.DataFrame({
        "Institution ID": ppids,
        "How many faculty or staff members do you know well enough to ask for advice?": (
            ["None", "1", "2", "3", "4 or more"] * 6
        ),
        "Campus belonging": ["Strongly Agree"] * 18 + ["Disagree"] * 12,
        "First gen status": ["First-gen"] * 15 + ["Continuing-gen"] * 15,
        "Other (please specify):Campus services": ["Other (please specify)", None] * 15,
    }).to_excel(proj / "data" / "raw.xlsx", index=False)

    pd.DataFrame({
        "Banner Person Key": ppids,
        "First Name": [f"Stu{i}" for i in range(n)],
        "Class Level": ["FR"] * 15 + ["SR"] * 15,
        "Res Comm": ["R"] * 15 + ["C"] * 15,
        "Primary Major": ["Finance"] * 20 + ["Quantum Astrobiology"] * 10,
    }).to_excel(proj / "data" / "population_2026.xlsx", index=False)

    fp = proj / "src" / "0.setup" / "0_0filepath.py"
    fp.write_text(fp.read_text(encoding="utf-8").replace("CHARTS = True", "CHARTS = False"), encoding="utf-8")

    # 1) Run through 3 -> concise terminal summary + rich output/execution_log.md!
    capsys.readouterr()
    sa.run_pipeline(proj, through=3)
    run3_out = capsys.readouterr().out
    assert "output/execution_log.md" in run3_out
    assert "Cmd+Shift+V" in run3_out
    assert "[REVIEW]" in run3_out
    assert "2.1_1_0pop_prep.xlsx" in run3_out
    assert "2.3_0crosstab_gp_prep.xlsx" in run3_out
    assert "[NEXT]" in run3_out
    assert (proj / "data" / "0_last_run_audit.json").is_file()

    # Verify output/execution_log.md has top preview tip, balanced nested <details> collapses, and impact analysis!
    log_path = proj / "output" / "execution_log.md"
    assert log_path.is_file()
    log_txt = log_path.read_text(encoding="utf-8")
    assert "# Execution Log —" in log_txt
    assert "Cmd + Shift + V" in log_txt
    assert log_txt.count("<details>") == log_txt.count("</details>")
    assert log_txt.count("<details>") >= 4
    assert "Impact comparison: if left as-is vs. if fixed" in log_txt
    assert "Current handling" in log_txt
    assert "If left as-is" in log_txt
    assert "Impact if fixed" in log_txt
    assert "Quantum Astrobiology" in log_txt
    assert "Banner Person Key->ppid" in log_txt
    assert "GROUP_COLUMNS = ['First gen status']" in log_txt

    # Verify prep Excel files include impact_if_ignored and impact_if_fixed columns!
    pop_diag = pd.read_excel(proj / "data" / "2.1_1_0pop_prep.xlsx", sheet_name="Pop_Diagnostics")
    assert {"impact_if_ignored", "impact_if_fixed"}.issubset(pop_diag.columns)
    um_row = pop_diag.loc[pop_diag["flag"] == "WARN: UNMAPPED_MAJORS"].iloc[0]
    assert str(um_row["impact_if_ignored"]).strip() != ""
    assert str(um_row["impact_if_fixed"]).strip() != ""
    ok_rows = pop_diag.loc[pop_diag["flag"] == "OK"]
    assert ok_rows["impact_if_ignored"].fillna("").eq("").all()

    # 2) Run `survey status` -> concise pointer to output/execution_log.md + live *_prep.xlsx review dashboard!
    capsys.readouterr()
    assert sa.project_status(proj) == 0
    st_out = capsys.readouterr().out
    assert "[Last Run & Execution Log]" in st_out
    assert "output/execution_log.md" in st_out
    assert "[Priority Review — data/*_prep.xlsx]" in st_out
    assert "data/2.1_1_0pop_prep.xlsx" in st_out
    assert "Unmapped Majors" in st_out
    assert "data/2.3_0crosstab_gp_prep.xlsx" in st_out

    # 3) Run through 7 -> overwrites output/execution_log.md with Step 5.3 natural sort & Step 7.1 TEST_GROUPS
    capsys.readouterr()
    sa.run_pipeline(proj, through=7)
    log_txt7 = log_path.read_text(encoding="utf-8")
    assert "Step 1–7" in log_txt7
    assert "Auto Natural Sort for Count/Range Items" in log_txt7
    assert "TEST_GROUPS (auto)" in log_txt7

    # 4) Failure guidance: duplicate POP_RENAME collision -> overwrites execution_log.md & prints concise pointer!
    pop_cfg = proj / "src" / "0.setup" / "0_2population.py"
    pop_cfg.write_text(
        pop_cfg.read_text(encoding="utf-8").replace(
            "POP_RENAME = {}",
            'POP_RENAME = {"Class Level": "curriculum", "Primary Major": "curriculum"}',
        ),
        encoding="utf-8",
    )
    capsys.readouterr()
    with pytest.raises(ValueError, match="2.1_1_0pop_prep.xlsx"):
        sa.run_pipeline(proj, through=3)
    fail_out = capsys.readouterr().out
    assert "output/execution_log.md" in fail_out
    assert "Open diagnostic workbook first: data/2.1_1_0pop_prep.xlsx" in fail_out
    assert "ERROR: DUPLICATE_POP_COLUMN" in fail_out
    fail_log_txt = log_path.read_text(encoding="utf-8")
    assert "Halted at" in fail_log_txt and "DUPLICATE_POP_COLUMN" in fail_log_txt

    # `survey status` after failure also clearly shows failed step & ERROR
    capsys.readouterr()
    sa.project_status(proj)
    fail_st_out = capsys.readouterr().out
    assert "Failed" in fail_st_out
    assert "2.add_var/2.1_1pop_gp.py" in fail_st_out
    assert "ERROR" in fail_st_out

def test_please_specify_option_recoded_to_auto_na_and_history_default_5(tmp_path: Path):
    import helperfunction as hf

    # 1) Long "(Please specify):" option value inside a quantitative single-select question -> Auto-NA!
    df = pd.DataFrame({
        "ppid": ["P00001", "P00002", "P00003", "P00004", "P00005"],
        "What is your sexual orientation?": [
            "Straight/Heterosexual",
            "Bisexual",
            "Prefer to self-describe, e.g., Questioning, Queer or Pansexual (Please specify):",
            "Other (please specify)",
            "Gay or Lesbian",
        ],
    })
    recoded, audit, _, _ = hf.recode_value_with_audit(df, protected=["ppid"])
    valid_vals = recoded["What is your sexual orientation?"].dropna().tolist()
    assert valid_vals == ["Straight/Heterosexual", "Bisexual", "Gay or Lesbian"]
    row = audit.loc[audit["column"] == "What is your sexual orientation?"].iloc[0]
    assert int(row["dropped_to_na_n"]) == 2
    assert "(auto-NA)" in str(row["value_mapping"])

    # Also verified via Stage 12 encoder (uses is_auto_na_value)
    assert hf.is_auto_na_value("Prefer to self-describe, e.g., Questioning, Queer or Pansexual (Please specify):") is True
    assert hf.is_auto_na_value("Prefer to self-describe (Please specify)", keep_values=["Prefer to self-describe (Please specify)"]) is False

    # 2) HISTORY_RECENT_YEARS default is 5 (keeps recent 5 years incl. current YEAR, e.g. 2022..2026)
    assert hf.HISTORY_RECENT_YEARS == 5
    hist_7yr = pd.DataFrame({
        "question": ["Advising"] * 7,
        "answer": ["Satisfied"] * 7,
        "group": [2019, 2020, 2021, 2022, 2023, 2024, 2025],
        "percent": [0.40, 0.45, 0.48, 0.50, 0.54, 0.58, 0.62],
    })
    proj = tmp_path / "hist5_proj"
    (proj / "data").mkdir(parents=True)
    hist_7yr.to_csv(proj / "data" / "history_all.csv", index=False)

    class _HP(SimpleNamespace):
        def read(self, fn):
            return pd.read_csv(self.PROJECT / "data" / fn, dtype=str)
        def record(self, fn, df):
            out_p = self.PROJECT / "data" / fn
            if fn.endswith(".csv"):
                df.to_csv(out_p, index=False)
            else:
                df.to_excel(out_p, index=False)
            return df

    hp = _HP(
        PROJECT=proj,
        HISTORY_FILE="history_all.csv",
        HISTORY_LAYOUT="auto",
        YEAR=2026,
        HISTORY_EXCLUDE_YEARS=[],
    )
    hf.run_prep_history(hp)
    # 2026 - (5 - 1) = 2022 -> keeps 2022, 2023, 2024, 2025 (plus current 2026 = 5 years total)
    assert sorted(hp.history["group"].tolist()) == ["year:2022", "year:2023", "year:2024", "year:2025"]


def test_siggroup_consolidated_folder_master_doc_and_step9_10_paths(tmp_path: Path, capsys):
    import base64
    import json
    from docx import Document
    import helperfunction as hf
    import survey_assess as sa

    proj = tmp_path / "siggroup_proj"
    out_dir = proj / "output"
    (proj / "data").mkdir(parents=True)
    (proj / "src" / "9pdf").mkdir(parents=True)
    out_dir.mkdir(parents=True)

    # Table with Overall, Year, Class Level (1 sig Q + 1 non-sig Q), Residency (1 practical-only >=10pp Q), Gender (0 sig Q -> skipped!)
    tbl = pd.DataFrame([
        {"subsec_txt": "1.Exp", "question": "Advising", "answer": "Satisfied", "original_answer": "Satisfied",
         "subanswer": np.nan, "ans_num": 1, "group_sec": "Overall", "group_detail": "Overall", "group_detail_num": 1,
         "question_type": "Regular question", "count": 70, "total_n": 100, "percent": 0.70, "percent_txt": "70%", "sig": "", "range_pp": np.nan},
        {"subsec_txt": "1.Exp", "question": "Advising", "answer": "Satisfied", "original_answer": "Satisfied",
         "subanswer": np.nan, "ans_num": 1, "group_sec": "Year", "group_detail": "2026", "group_detail_num": 1,
         "question_type": "Regular question", "count": 70, "total_n": 100, "percent": 0.70, "percent_txt": "70%", "sig": "", "range_pp": np.nan},
        # Class Level: Advising is statistically significant (**)
        {"subsec_txt": "1.Exp", "question": "Advising", "answer": "Satisfied", "original_answer": "Satisfied",
         "subanswer": np.nan, "ans_num": 1, "group_sec": "Class Level", "group_detail": "Freshman", "group_detail_num": 1,
         "question_type": "Regular question", "count": 42, "total_n": 50, "percent": 0.84, "percent_txt": "84%", "sig": "**", "range_pp": 28.0},
        {"subsec_txt": "1.Exp", "question": "Advising", "answer": "Satisfied", "original_answer": "Satisfied",
         "subanswer": np.nan, "ans_num": 1, "group_sec": "Class Level", "group_detail": "Senior", "group_detail_num": 2,
         "question_type": "Regular question", "count": 28, "total_n": 50, "percent": 0.56, "percent_txt": "56%", "sig": "**", "range_pp": 28.0},
        # Class Level: Dining is NOT significant (sig="" and range_pp=2.0) -> must be excluded!
        {"subsec_txt": "1.Exp", "question": "Dining", "answer": "Satisfied", "original_answer": "Satisfied",
         "subanswer": np.nan, "ans_num": 1, "group_sec": "Class Level", "group_detail": "Freshman", "group_detail_num": 1,
         "question_type": "Regular question", "count": 26, "total_n": 50, "percent": 0.52, "percent_txt": "52%", "sig": "", "range_pp": 2.0},
        {"subsec_txt": "1.Exp", "question": "Dining", "answer": "Satisfied", "original_answer": "Satisfied",
         "subanswer": np.nan, "ans_num": 1, "group_sec": "Class Level", "group_detail": "Senior", "group_detail_num": 2,
         "question_type": "Regular question", "count": 25, "total_n": 50, "percent": 0.50, "percent_txt": "50%", "sig": "", "range_pp": 2.0},
        # Residency: Advising has practical difference 14pp >= 10pp (even if sig="") -> included under default "either"!
        {"subsec_txt": "1.Exp", "question": "Advising", "answer": "Satisfied", "original_answer": "Satisfied",
         "subanswer": np.nan, "ans_num": 1, "group_sec": "Residency", "group_detail": "Resident", "group_detail_num": 1,
         "question_type": "Regular question", "count": 38, "total_n": 50, "percent": 0.76, "percent_txt": "76%", "sig": "", "range_pp": 14.0},
        {"subsec_txt": "1.Exp", "question": "Advising", "answer": "Satisfied", "original_answer": "Satisfied",
         "subanswer": np.nan, "ans_num": 1, "group_sec": "Residency", "group_detail": "Commuter", "group_detail_num": 2,
         "question_type": "Regular question", "count": 31, "total_n": 50, "percent": 0.62, "percent_txt": "62%", "sig": "", "range_pp": 14.0},
        # Gender: no significant or practical difference -> must NOT create output/siggroup/gender/!
        {"subsec_txt": "1.Exp", "question": "Advising", "answer": "Satisfied", "original_answer": "Satisfied",
         "subanswer": np.nan, "ans_num": 1, "group_sec": "Gender", "group_detail": "Female", "group_detail_num": 1,
         "question_type": "Regular question", "count": 35, "total_n": 50, "percent": 0.70, "percent_txt": "70%", "sig": "", "range_pp": 2.0},
        {"subsec_txt": "1.Exp", "question": "Advising", "answer": "Satisfied", "original_answer": "Satisfied",
         "subanswer": np.nan, "ans_num": 1, "group_sec": "Gender", "group_detail": "Male", "group_detail_num": 2,
         "question_type": "Regular question", "count": 34, "total_n": 50, "percent": 0.68, "percent_txt": "68%", "sig": "", "range_pp": 2.0},
    ])

    p = SimpleNamespace(
        PROJECT=proj,
        output=out_dir,
        table=tbl,
        SURVEY_NAME="2026 Campus Survey",
        YEAR=2026,
        MASK_N=5,
        CHART_GROUPS={"overall": ("Overall", []), "year": ("Year", None)},
        AUTO_CHART_DEMO_GROUPS=True,
        SIGGROUP_DIR="siggroup",
        CLEAR_OLD_CHART_IMAGES=True,
        SIG_CHARTS_ONLY="auto",
        SIGGROUP_RULE="either",
        CHART_DOC=True,
        SIGGROUP_DOC=True,
        CHART_DOC_PAGE_BREAK=False,
        record=lambda fn, df: df,
    )

    hf.run_select_chart_data(p, min_count=None, min_points=10, exclude_question=None)
    assert set(p.chart_sets.keys()) == {"overall", "year", "siggroup/class_level", "siggroup/residency"}
    assert set(p.chart_sets["siggroup/class_level"]["question"]) == {"Advising"}
    assert p.siggroup_skipped == ["Gender"]

    # Create valid 1x1 PNGs in each folder and build Word chart books (including master report_for_siggroup.docx)
    tiny_png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    )
    for folder in p.chart_sets:
        d = out_dir / folder
        d.mkdir(parents=True, exist_ok=True)
        img = d / "regular_1_Advising.png"
        img.write_bytes(tiny_png)
        p.images[folder] = [img]

    hf.run_chart_book(p)
    master_doc = out_dir / "siggroup" / "report_for_siggroup.docx"
    assert master_doc.is_file()
    assert (out_dir / "siggroup" / "class_level" / "report_for_class_level.docx").is_file()
    assert (out_dir / "siggroup" / "residency" / "report_for_residency.docx").is_file()
    doc_text = "\n".join(para.text for para in Document(master_doc).paragraphs)
    assert "Class Level" in doc_text and "Residency" in doc_text

    # Stage 8.7 / 9.0 report draft & AI prompts MUST embed exact output/siggroup/<group>/*.png paths!
    hf.run_prep_report_draft(p)
    draft_txt = (out_dir / "9.0_report_draft.ipynb").read_text(encoding="utf-8")
    rep_prompt = (proj / "data" / "9.0_ai_report_prompt.txt").read_text(encoding="utf-8")
    ppt_prompt = (proj / "data" / "10.0_ai_ppt_prompt.txt").read_text(encoding="utf-8")

    assert "## Significant Group Differences" in draft_txt
    assert "../../output/siggroup/class_level/regular_1_Advising.png" in draft_txt
    assert "../../output/siggroup/residency/regular_1_Advising.png" in draft_txt
    assert "output/siggroup/report_for_siggroup.docx" in draft_txt
    assert "../../output/siggroup/class_level/regular_1_Advising.png" in rep_prompt
    assert "siggroup/class_level/regular_1_Advising.png" in ppt_prompt

    # Recursive discovery without p.images also finds siggroup/<group>/*.png
    p_no_imgs = SimpleNamespace(**{**vars(p), "images": None})
    hf.run_prep_report_draft(p_no_imgs)
    assert "../../output/siggroup/residency/regular_1_Advising.png" in (out_dir / "9.0_report_draft.ipynb").read_text(encoding="utf-8")

    # survey status discovers report_for_siggroup.docx
    capsys.readouterr()
    sa.project_status(proj)
    st_out = capsys.readouterr().out
    assert "siggroup/report_for_siggroup.docx" in st_out


def test_not_used_excluded_as_auto_na_and_all_prep_files_have_impact_columns():
    import helperfunction as hf

    # 1) "Not used" / "Did not use" / "Have not used" / "Not utilized" excluded as Auto-NA (no PARTIAL_BINARY_RECODE!)
    df = pd.DataFrame({
        "ppid": [f"P0000{i}" for i in range(1, 8)],
        "Tutoring satisfaction": [
            "Very Satisfied",
            "Satisfied",
            "Dissatisfied",
            "Not used",
            "Did not use",
            "Have not used",
            "Not utilized",
        ],
        "Food pantry frequency": [
            "Weekly",
            "Monthly",
            "I have not utilized the food pantry",
            "Never",
            "Weekly",
            "Monthly",
            "Never",
        ],
    })
    recoded, audit, _, _ = hf.recode_value_with_audit(df, protected=["ppid"])
    assert recoded["Tutoring satisfaction"].dropna().tolist() == ["Satisfied", "Satisfied", "Dissatisfied"]
    tut_row = audit.loc[audit["column"] == "Tutoring satisfaction"].iloc[0]
    assert tut_row["flag"] == "OK (binary)"
    assert int(tut_row["dropped_to_na_n"]) == 4
    assert "(auto-NA)" in str(tut_row["value_mapping"])

    # Substantive "Never" and "I have not utilized the food pantry" stay preserved!
    assert "Never" in recoded["Food pantry frequency"].dropna().tolist()
    assert "I have not utilized the food pantry" in recoded["Food pantry frequency"].dropna().tolist()

    # NA_KEEP_VALUES still cleanly exempts "Not used" when explicitly requested
    kept = hf.recode_value(
        pd.DataFrame({"ppid": ["P1", "P2"], "Service": ["Satisfied", "Not used"]}),
        protected=["ppid"],
        na_keep_values=["Not used"],
    )
    assert kept["Service"].tolist() == ["Satisfied", "Not used"]

    # 2) Verify impact_if_ignored & impact_if_fixed columns exist on all diagnostic helpers
    assert {"impact_if_ignored", "impact_if_fixed"}.issubset(audit.columns)

    d11 = hf.diagnose_select_columns(pd.DataFrame({"ppid": ["1", "2"], "Timestamp": ["a", "b"]}), id_col="ppid")
    assert {"impact_if_ignored", "impact_if_fixed"}.issubset(d11.columns)

    d12 = hf.diagnose_qualquan(pd.DataFrame({"ppid": ["1", "2"], "Other (please specify):Q": ["x", "y"]}), protected=["ppid"])
    assert {"impact_if_ignored", "impact_if_fixed"}.issubset(d12.columns)

    d14 = hf.diagnose_rename_columns(pd.DataFrame({"ppid": ["1", "2"], "Other - A": ["x", "y"], "Other - B": ["x", "y"]}), protected=["ppid"])
    assert {"impact_if_ignored", "impact_if_fixed"}.issubset(d14.columns)
    assert str(d14.iloc[0]["impact_if_ignored"]).strip() != ""
    assert str(d14.iloc[0]["impact_if_fixed"]).strip() != ""

    d21_merge = hf.diagnose_merge_gp(
        pd.DataFrame({"ppid": ["1042", "1043"]}),
        pd.DataFrame({"ppid": ["001042", "001043"], "demo_class": ["FR", "SR"]}),
        left_key="ppid",
        right_key="ppid",
    )
    assert {"impact_if_ignored", "impact_if_fixed"}.issubset(d21_merge.columns)
    lz_row = d21_merge.loc[d21_merge["flag"] == "WARN: LEADING_ZERO_MISMATCH"].iloc[0]
    assert str(lz_row["impact_if_ignored"]).strip() != ""
    assert str(lz_row["impact_if_fixed"]).strip() != ""

    d30 = hf.diagnose_step3_setup(pd.DataFrame({"ppid": ["1", None], "Q1": ["a", "b"]}), "ppid", [], {}, [])
    assert {"impact_if_ignored", "impact_if_fixed"}.issubset(d30.columns)
    assert str(d30.iloc[0]["impact_if_ignored"]).strip() != ""

    d41 = hf.diagnose_history_prep(
        pd.DataFrame({"question": ["Q1", "Q1"], "answer": ["Yes", "Yes"], "group": ["2025", "2025"], "percent": [0.5, 0.6]}),
        layout="auto",
        current_year=2026,
    )
    assert {"impact_if_ignored", "impact_if_fixed"}.issubset(d41.columns)
    assert str(d41.iloc[0]["impact_if_ignored"]).strip() != ""

    d71 = hf.diagnose_group_comparison(
        pd.DataFrame({
            "group_sec": ["Class", "Class"],
            "group_detail": ["FR", "SR"],
            "percent_txt": ["60%", "40%"],
        }),
        test_groups=["TypoGroup"],
    )
    assert {"impact_if_ignored", "impact_if_fixed"}.issubset(d71.columns)
    assert str(d71.iloc[0]["impact_if_ignored"]).strip() != ""
