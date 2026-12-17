"""Unit tests for strict institutional school guessing, append-only major_to_school growth, and two-tier program_group."""
from pathlib import Path
import shutil
import pandas as pd


def _create_sample_institutional_map(path: Path):
    rows = [
        ("non matriculated", "Non Matriculated", "Non Matriculated", 1, "Approved"),
        ("undeclared, general", "Undeclared", "Undeclared", 2, "Approved"),
        ("finance", "Business", "Business - Core Business", 3, "Approved"),
        ("accounting", "Business", "Business - Core Business", 3, "Approved"),
        ("marketing", "Business", "Business - Core Business", 3, "Approved"),
        ("sport management", "Business", "Business - Sport, Hospitality & Events", 3, "Approved"),
        ("hospitality management", "Business", "Business - Sport, Hospitality & Events", 3, "Approved"),
        ("event management", "Business", "Business - Sport, Hospitality & Events", 3, "Approved"),
        ("early childhood education", "SHSS", "SHSS - Education", 4, "Approved"),
        ("elementary education", "SHSS", "SHSS - Education", 4, "Approved"),
        ("criminal justice", "SHSS", "SHSS - Justice & Legal Studies", 4, "Approved"),
        ("legal studies", "SHSS", "SHSS - Justice & Legal Studies", 4, "Approved"),
        ("psychology", "SHSS", "SHSS - Psychology & Social Work", 4, "Approved"),
        ("history", "SHSS", "SHSS - Humanities & Social Sciences", 4, "Approved"),
        ("communication", "Communication", "Communication - Media, Journalism & PR", 5, "Approved"),
        ("journalism", "Communication", "Communication - Media, Journalism & PR", 5, "Approved"),
        ("graphic design", "Communication", "Communication - Design", 5, "Approved"),
        ("fashion design", "Fashion", "Fashion", 6, "Approved"),
        ("fashion merchandising", "Fashion", "Fashion", 6, "Approved"),
        ("health science", "Health Science", "Health Science - Clinical & Public Health", 7, "Approved"),
        ("exercise science", "Health Science", "Health Science - Exercise & Athletic Training", 7, "Approved"),
        ("athletic training", "Health Science", "Health Science - Exercise & Athletic Training", 7, "Approved"),
        ("biology", "Health Science", "Health Science - STEM & Computing", 7, "Approved"),
        ("data analytics", "Health Science", "Health Science - STEM & Computing", 7, "Approved"),
        ("cybersecurity", "Health Science", "Health Science - STEM & Computing", 7, "Approved"),
        ("applied mathematics", "Health Science", "Health Science - STEM & Computing", 7, "Approved"),
    ]
    df = pd.DataFrame(rows, columns=["curriculum", "school", "program_group", "school_num", "review_status"])
    df["added_date"] = "2026-01-01"
    df["added_by_project"] = "initial_import"
    df["notes"] = "Verified"
    ref = pd.DataFrame([{"school_num": i, "school": s} for i, s in enumerate(df["school"].unique(), 1)])
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        df.to_excel(w, sheet_name="Major_To_School", index=False)
        ref.to_excel(w, sheet_name="School_Reference", index=False)


def test_strict_institutional_school_guessing_never_invents_alien_schools(tmp_path: Path, monkeypatch):
    import helperfunction as hf

    lo_dir = tmp_path / "local_overrides"
    lo_dir.mkdir()
    _create_sample_institutional_map(lo_dir / "major_to_school.xlsx")
    monkeypatch.setenv("SURVEY_ASSESS_LOCAL_DIR", str(lo_dir))

    merged, sources = hf.load_merged_major_lookup(use_builtin=True, strict_institutional_schools="auto")
    assert merged is not None
    assert merged.attrs["strict_institutional"] is True
    allowed = set(merged.attrs["allowed_schools"])
    assert allowed == {"Non Matriculated", "Undeclared", "Business", "SHSS", "Communication", "Fashion", "Health Science"}
    # Built-in generic CSV must be skipped in strict institutional mode
    bi_row = sources.loc[sources["layer"].str.contains("Built-In")].iloc[0]
    assert bool(bi_row["active"]) is False

    known_map = dict(zip(merged["curriculum"], merged["school"]))
    known_pg = {c: (s, pg) for c, s, pg in zip(merged["curriculum"], merged["school"], merged["program_group"])}

    # STEM / Computing must route to Health Science (NOT generic "Engineering"!)
    g_ds, _, _ = hf.guess_school_for_major("Data Science", known_map=known_map, allowed_schools=allowed)
    assert g_ds == "Health Science"
    assert hf.guess_program_group_for_major("Data Science", g_ds, known_pg) == "Health Science - STEM & Computing"

    # Education must route to SHSS (NOT generic "Education"!)
    g_ed, _, _ = hf.guess_school_for_major("Special Education", known_map=known_map, allowed_schools=allowed)
    assert g_ed == "SHSS"
    assert hf.guess_program_group_for_major("Special Education", g_ed, known_pg) == "SHSS - Education"

    # Apparel / Styling must route to Fashion
    g_fa, _, _ = hf.guess_school_for_major("Apparel Styling", known_map=known_map, allowed_schools=allowed)
    assert g_fa == "Fashion"

    # Completely unrecognizable string -> Unknown (please review), NEVER an alien school name
    g_unk, _, _ = hf.guess_school_for_major("Zzzzz Quantum Folklore", known_map=known_map, allowed_schools=allowed)
    assert g_unk == "Unknown (please review)"


def test_append_only_never_overwrites_user_edits_and_supports_two_tier_program_group(tmp_path: Path, monkeypatch):
    import helperfunction as hf

    lo_dir = tmp_path / "local_overrides"
    lo_dir.mkdir()
    map_path = lo_dir / "major_to_school.xlsx"
    _create_sample_institutional_map(map_path)
    monkeypatch.setenv("SURVEY_ASSESS_LOCAL_DIR", str(lo_dir))

    # Roster with 2 new unmapped majors ("Data Science" and "Digital Branding") + small program_group for rollup check
    roster = pd.DataFrame({
        "PPID": [f"P0000{i:03d}" for i in range(45)],
        "Primary Major": (
            ["finance"] * 12
            + ["sport management"] * 12
            + ["biology"] * 12
            + ["Data Science"] * 5
            + ["Digital Branding"] * 4
        ),
    })

    # Run 1: auto-appends "Data Science" and "Digital Branding" as "Needs Review"
    pop1, _, diag1, _, unmapped1, _ = hf.prepare_population_with_audit(
        roster, key="ppid", columns=[], rename={}, replacements={},
        auto_append_major_map=True,
        auto_append_use_guessed=True,
        include_program_group=True,
        program_group_min_n=10,
        project_name="2026_fall_survey",
    )
    assert pop1 is not None
    assert "demo_school" in pop1.columns and "demo_program_group" in pop1.columns
    assert set(unmapped1["curriculum"]) == {"Data Science", "Digital Branding"}
    assert unmapped1["auto_appended"].all()

    # Verify master Excel preserved School_Reference sheet and appended 2 rows with audit columns
    xl = pd.ExcelFile(map_path)
    assert xl.sheet_names == ["Major_To_School", "School_Reference"]
    saved1 = pd.read_excel(map_path, sheet_name="Major_To_School")
    ds_row = saved1.loc[saved1["curriculum"] == "Data Science"].iloc[0]
    assert ds_row["school"] == "Health Science"
    assert ds_row["program_group"] == "Health Science - STEM & Computing"
    assert int(ds_row["school_num"]) == 7
    assert ds_row["review_status"] == "Needs Review"
    assert ds_row["added_by_project"] == "2026_fall_survey"
    assert "Auto-added" in str(ds_row["notes"])

    # Simulate human review: user manually edits "Digital Branding" -> Business / Approved
    saved1.loc[saved1["curriculum"] == "Digital Branding", "school"] = "Business"
    saved1.loc[saved1["curriculum"] == "Digital Branding", "program_group"] = "Business - Core Business"
    saved1.loc[saved1["curriculum"] == "Digital Branding", "review_status"] = "Approved"
    saved1.loc[saved1["curriculum"] == "Digital Branding", "notes"] = "Manually verified by IR"
    ref_sheet = pd.read_excel(map_path, sheet_name="School_Reference")
    with pd.ExcelWriter(map_path, engine="openpyxl") as w:
        saved1.to_excel(w, sheet_name="Major_To_School", index=False)
        ref_sheet.to_excel(w, sheet_name="School_Reference", index=False)

    # Run 2: adds 1 more new major ("Esports Analytics") -> MUST NOT overwrite user's edit to Digital Branding!
    roster2 = pd.concat([
        roster,
        pd.DataFrame({"PPID": ["P0000901", "P0000902"], "Primary Major": ["Esports Analytics", "Esports Analytics"]}),
    ], ignore_index=True)
    pop2, _, diag2, _, unmapped2, _ = hf.prepare_population_with_audit(
        roster2, key="ppid", columns=[], rename={}, replacements={},
        auto_append_major_map=True,
        include_program_group=True,
        program_group_min_n=10,
        project_name="2027_spring_survey",
    )
    assert set(unmapped2["curriculum"]) == {"Esports Analytics"}
    assert (diag2["flag"] == "INFO: MAJOR_MAP_NEEDS_REVIEW").any()  # Data Science still marked Needs Review!

    saved2 = pd.read_excel(map_path, sheet_name="Major_To_School")
    # Zero duplicate curricula & user's manual edit preserved 100% intact
    assert saved2["curriculum"].str.lower().is_unique
    db_row = saved2.loc[saved2["curriculum"] == "Digital Branding"].iloc[0]
    assert db_row["school"] == "Business"
    assert db_row["review_status"] == "Approved"
    assert db_row["notes"] == "Manually verified by IR"

    # Verify demo_school uses user's edit ("Business") for Digital Branding
    idx_db = roster2["Primary Major"] == "Digital Branding"
    assert (pop2.loc[idx_db, "demo_school"] == "Business").all()


def test_program_group_small_n_rollup():
    import helperfunction as hf

    df = pd.DataFrame({
        "school": ["SHSS"] * 18 + ["Business"] * 25,
        "program_group": (
            ["SHSS - Education"] * 12
            + ["SHSS - Psychology & Social Work"] * 4
            + ["SHSS - Justice & Legal Studies"] * 2
            + ["Business - Core Business"] * 15
            + ["Business - Sport, Hospitality & Events"] * 10
        ),
    })
    rolled = hf._module("2.add_var/2.1_1pop_gp.py")._apply_program_group_small_n_rollup(df, min_n=10)
    # SHSS sub-groups with n<10 fold into "SHSS - Other"; Business sub-groups (15 & 10) stay distinct
    assert set(rolled.loc[rolled["school"] == "SHSS", "program_group"]) == {"SHSS - Education", "SHSS - Other"}
    assert set(rolled.loc[rolled["school"] == "Business", "program_group"]) == {
        "Business - Core Business", "Business - Sport, Hospitality & Events"
    }


def test_execution_log_and_cli_surface_major_map_needs_review_and_forest_outputs(tmp_path: Path, capsys, monkeypatch):
    import survey_assess as sa
    import helperfunction as hf

    lo_dir = tmp_path / "inst_lo"
    lo_dir.mkdir()
    _create_sample_institutional_map(lo_dir / "major_to_school.xlsx")
    monkeypatch.setenv("SURVEY_ASSESS_LOCAL_DIR", str(lo_dir))

    proj = sa.new_project("2026_exec_log_major_test", year=2026, dest=tmp_path)
    n = 30
    ppids = [f"P0000{500 + i}" for i in range(n)]
    pd.DataFrame({
        "Institution ID": ppids,
        "Campus belonging": ["Strongly Agree"] * 18 + ["Disagree"] * 12,
        "Advising satisfaction": ["Very Satisfied"] * 16 + ["Dissatisfied"] * 14,
        "Faculty support": ["Strongly Agree"] * 20 + ["Disagree"] * 10,
        "Course quality": ["Satisfied"] * 22 + ["Dissatisfied"] * 8,
    }).to_excel(proj / "data" / "raw.xlsx", index=False)

    pd.DataFrame({
        "PPID": ppids,
        "Class Level": ["FR"] * 15 + ["SR"] * 15,
        "Primary Major": ["finance"] * 12 + ["biology"] * 12 + ["Data Science"] * 6,
    }).to_excel(proj / "data" / "population_2026.xlsx", index=False)

    fp = proj / "src" / "0.setup" / "0_0filepath.py"
    fp.write_text(fp.read_text(encoding="utf-8").replace("CHARTS = True", "CHARTS = False"), encoding="utf-8")

    # Run 1: auto-appends "Data Science" as Needs Review -> execution_log.md records auto-appended preview & 7.2group_effects.xlsx
    capsys.readouterr()
    sa.run_pipeline(proj, through=7)
    log1 = (proj / "output" / "execution_log.md").read_text(encoding="utf-8")
    assert "Data Science" in log1
    assert "auto-appended" in log1
    assert "Health Science - STEM & Computing" in log1
    assert "output/7.2group_effects.xlsx" in log1

    # `survey check` now reports 1 row marked 'Needs Review' in major_to_school.xlsx
    capsys.readouterr()
    assert sa.check_project(proj) == 0
    chk_out = capsys.readouterr().out
    assert "1 marked 'Needs Review'" in chk_out

    # Run 2: Data Science is now in major_to_school.xlsx (so Unmapped_Majors is empty),
    # yet INFO: MAJOR_MAP_NEEDS_REVIEW STILL reminds the analyst in execution_log.md and survey status!
    forest_dir = proj / "output" / "siggroup" / "_forest"
    forest_dir.mkdir(parents=True, exist_ok=True)
    (forest_dir / "forest_school_business_vs_all_other.png").write_bytes(b"png")

    sa.run_pipeline(proj, through=7)
    log2 = (proj / "output" / "execution_log.md").read_text(encoding="utf-8")
    assert "INFO: MAJOR_MAP_NEEDS_REVIEW" in log2
    assert "output/siggroup/_forest/ (1 forest plot(s))" in log2

    capsys.readouterr()
    assert sa.project_status(proj) == 0
    st_out = capsys.readouterr().out
    assert "7:Tableau+Effects ✓" in st_out
    assert "Needs Review in major_to_school.xlsx" in st_out


def test_qa_map_and_recode_map_auto_discovery_coexistence_and_conflict_guards(tmp_path: Path, capsys, monkeypatch):
    import pytest
    import helperfunction as hf
    import survey_assess as sa

    lo_dir = tmp_path / "isolated_lo"
    lo_dir.mkdir()
    monkeypatch.setenv("SURVEY_ASSESS_LOCAL_DIR", str(lo_dir))

    proj = sa.new_project("2026_zero_edit_dropins", year=2026, dest=tmp_path)
    assert 'QA_MAP_FILE = "auto"' in (proj / "src" / "0.setup" / "0_4history.py").read_text(encoding="utf-8")
    assert 'RECODE_MAP_FILE = "auto"' in (proj / "src" / "0.setup" / "0_1.3recode_options.py").read_text(encoding="utf-8")

    # Disable charts for fast test execution
    fp = proj / "src" / "0.setup" / "0_0filepath.py"
    fp.write_text(fp.read_text(encoding="utf-8").replace("CHARTS = True", "CHARTS = False"), encoding="utf-8")

    n = 24
    ppids = [f"P0000{700 + i}" for i in range(n)]
    # Drop raw.xlsx (with a custom scale needing recode_patch.xlsx), population_2026.xlsx, history_2025.csv (reworded item needing qa_map.xlsx),
    # recode_patch.xlsx, AND qa_map.xlsx ALL into data/ with ZERO config edits!
    pd.DataFrame({
        "Institution ID": ppids,
        "Campus belonging": ["Strongly Agree"] * 16 + ["Disagree"] * 8,
        "Tutoring quality": ["Super Helpful"] * 14 + ["Not Helpful"] * 10,
        "Advising satisfaction": ["Very Satisfied"] * 15 + ["Dissatisfied"] * 9,
        "Faculty support": ["Agree"] * 18 + ["Disagree"] * 6,
    }).to_excel(proj / "data" / "raw.xlsx", index=False)

    pd.DataFrame({
        "PPID": ppids,
        "Class Level": ["FR"] * 12 + ["SR"] * 12,
        "Res Comm": ["R"] * 12 + ["C"] * 12,
    }).to_excel(proj / "data" / "population_2026.xlsx", index=False)

    pd.DataFrame([
        {"question": "Old Campus Belonging Wording", "answer": "Agree", "group": "year:2025", "percent": 0.62},
        {"question": "Tutoring quality", "answer": "Yes", "group": "year:2025", "percent": 0.55},
    ]).to_csv(proj / "data" / "history_2025.csv", index=False)

    pd.DataFrame([
        {"question": "", "raw_value": "Super Helpful", "new_value": "Yes", "notes": "Custom positive"},
        {"question": "", "raw_value": "Not Helpful", "new_value": "No", "notes": "Custom negative"},
    ]).to_excel(proj / "data" / "recode_patch.xlsx", index=False)

    pd.DataFrame([
        {"history_qa": "Old Campus Belonging Wording Agree", "current_qa": "Campus belonging Agree"},
    ]).to_excel(proj / "data" / "qa_map.xlsx", index=False)

    # Also plant pipeline-numbered artifacts that MUST be ignored by auto-discovery!
    pd.DataFrame([{"history_qa": "x", "current_qa": "y"}]).to_excel(proj / "data" / "4.1_2qa_map_template.xlsx", index=False)
    pd.DataFrame([{"column": "x"}]).to_excel(proj / "data" / "1.3_0recode_prep.xlsx", index=False)

    # 1) All 4 auto-discoverers pick ONLY their exact file with zero cross-interference
    assert hf.discover_auto_pop_file(proj, raw_file="raw.xlsx") == "population_2026.xlsx"
    assert hf.discover_auto_history_file(proj, raw_file="raw.xlsx") == "history_2025.csv"
    assert hf.discover_auto_qa_map_file(proj, raw_file="raw.xlsx") == "qa_map.xlsx"
    assert hf.discover_auto_recode_map_file(proj, raw_file="raw.xlsx") == "recode_patch.xlsx"

    # 2) survey check reports all 4 auto-detected files cleanly
    capsys.readouterr()
    assert sa.check_project(proj) == 0
    chk_out = capsys.readouterr().out
    assert "auto-detected roster: data/population_2026.xlsx" in chk_out
    assert "auto-detected history file: data/history_2025.csv" in chk_out
    assert "auto-detected QA map: data/qa_map.xlsx" in chk_out
    assert "auto-detected recode map: data/recode_patch.xlsx" in chk_out

    # 3) End-to-end pipeline runs through Stage 7 with ZERO config edits and logs both auto-detections in execution_log.md!
    sa.run_pipeline(proj, through=7)
    tab = pd.read_excel(proj / "output" / "7.1tableau.xlsx", keep_default_na=False, na_values=[""])
    yr_vals = set(tab.loc[tab["group_sec"] == "Year", "group_detail"].astype(str).str.replace(r"\.0$", "", regex=True))
    assert {"2025", "2026"}.issubset(yr_vals)
    # Verify recode_patch.xlsx collapsed "Super Helpful" -> "Yes" and matched 2025 history!
    tut_yr = tab.loc[tab["question"].eq("Tutoring quality") & tab["group_sec"].eq("Year")]
    assert len(tut_yr) == 2

    log_txt = (proj / "output" / "execution_log.md").read_text(encoding="utf-8")
    assert "recode_patch.xlsx" in log_txt and "auto-detected" in log_txt
    assert "QA_MAP_FILE=qa_map.xlsx (auto-detected from data/)" in log_txt

    # 4) Multi-file ambiguity guardrails for BOTH QA_MAP_FILE='auto' and RECODE_MAP_FILE='auto'
    pd.DataFrame([{"history_qa": "a", "current_qa": "b"}]).to_excel(proj / "data" / "qa_map_v2.xlsx", index=False)
    with pytest.raises(ValueError, match="multiple candidate QA map files"):
        hf.discover_auto_qa_map_file(proj, raw_file="raw.xlsx")
    (proj / "data" / "qa_map_v2.xlsx").unlink()

    pd.DataFrame([{"raw_value": "a", "new_value": "b"}]).to_excel(proj / "data" / "recode_map_extra.xlsx", index=False)
    with pytest.raises(ValueError, match="multiple candidate recode map files"):
        hf.discover_auto_recode_map_file(proj, raw_file="raw.xlsx")


def test_unknown_placeholder_never_leaks_into_demo_school_or_allowed_schools(tmp_path: Path, monkeypatch):
    import helperfunction as hf

    lo_dir = tmp_path / "inst_lo_unk"
    lo_dir.mkdir()
    map_path = lo_dir / "major_to_school.xlsx"
    _create_sample_institutional_map(map_path)
    monkeypatch.setenv("SURVEY_ASSESS_LOCAL_DIR", str(lo_dir))

    roster = pd.DataFrame({
        "PPID": [f"P0000{800 + i}" for i in range(10)],
        "Primary Major": ["finance"] * 6 + ["Zzzzz Quantum Folklore"] * 4,
    })

    # Run 1: auto-appends "Zzzzz Quantum Folklore" with school="Unknown (please review)"
    pop1, _, _, _, um1, _ = hf.prepare_population_with_audit(
        roster, key="ppid", columns=[], rename={}, replacements={},
        auto_append_major_map=True, auto_append_use_guessed=True,
        include_program_group=True, project_name="2026_unk_test",
    )
    assert "Zzzzz Quantum Folklore" in set(um1["curriculum"])
    # On Run 1, Unknown placeholder MUST be NA in demo_school (NOT a literal "Unknown (please review)" bar!)
    assert pop1.loc[roster["Primary Major"] == "Zzzzz Quantum Folklore", "demo_school"].isna().all()

    # Run 2 (before user edits Excel): Unknown placeholder MUST STILL be NA in demo_school,
    # MUST NOT pollute allowed_schools, and MUST NOT create a duplicate row in major_to_school.xlsx!
    merged, _ = hf.load_merged_major_lookup(use_builtin=True, strict_institutional_schools="auto")
    assert "Unknown (please review)" not in set(merged.attrs["allowed_schools"])

    pop2, _, diag2, _, _, _ = hf.prepare_population_with_audit(
        roster, key="ppid", columns=[], rename={}, replacements={},
        auto_append_major_map=True, auto_append_use_guessed=True,
        include_program_group=True, project_name="2026_unk_test_r2",
    )
    assert pop2.loc[roster["Primary Major"] == "Zzzzz Quantum Folklore", "demo_school"].isna().all()
    assert (diag2["flag"] == "INFO: MAJOR_MAP_NEEDS_REVIEW").any()
    saved = pd.read_excel(map_path, sheet_name="Major_To_School")
    assert int((saved["curriculum"] == "Zzzzz Quantum Folklore").sum()) == 1


def test_audit_guardrails_empty_remove_nacol_enum_check_and_methodology_snapshot(tmp_path: Path, capsys, monkeypatch):
    import pytest
    import helperfunction as hf
    import survey_assess as sa

    # 1) remove_nacol raises clear actionable ValueError if MIN_ROW_VALUES drops all rows
    short_raw = pd.DataFrame({"ppid": ["P1", "P2"], "Q1": ["Yes", "No"]})
    with pytest.raises(ValueError, match="Lower MIN_ROW_VALUES"):
        hf.remove_nacol(short_raw, min_row_values=4, min_col_values=2)

    # 2) recode_value_with_audit and diagnose_rename_columns handle 0-col empty DataFrames without KeyError
    empty_df = pd.DataFrame()
    _, aud_empty, _, _ = hf.recode_value_with_audit(empty_df)
    assert aud_empty.empty and "flag" in aud_empty.columns
    diag14_empty = hf.diagnose_rename_columns(empty_df)
    assert diag14_empty.empty and "flag" in diag14_empty.columns

    # 3) survey check rejects invalid enum typos in 0_7tableau.py / 0_8viz.py before running
    lo_dir = tmp_path / "isolated_lo_enum"
    lo_dir.mkdir()
    monkeypatch.setenv("SURVEY_ASSESS_LOCAL_DIR", str(lo_dir))
    proj = sa.new_project("2026_enum_check", year=2026, dest=tmp_path)
    pd.DataFrame({
        "Institution ID": [f"P0000{i:03d}" for i in range(10)],
        "Q1": ["Agree"] * 6 + ["Disagree"] * 4,
        "Q2": ["Satisfied"] * 5 + ["Dissatisfied"] * 5,
        "Q3": ["Yes"] * 7 + ["No"] * 3,
    }).to_excel(proj / "data" / "raw.xlsx", index=False)

    viz_cfg = proj / "src" / "0.setup" / "0_8viz.py"
    orig_viz = viz_cfg.read_text(encoding="utf-8")
    viz_cfg.write_text(orig_viz.replace('SIGGROUP_RULE = "both"', 'SIGGROUP_RULE = "invalid_rule"'), encoding="utf-8")
    capsys.readouterr()
    assert sa.check_project(proj) == 1
    assert "SIGGROUP_RULE" in capsys.readouterr().out

    # Restore valid config, run through 7, and verify Active IR Methodology & Guardrails Snapshot in execution_log.md
    viz_cfg.write_text(orig_viz, encoding="utf-8")
    fp = proj / "src" / "0.setup" / "0_0filepath.py"
    fp.write_text(fp.read_text(encoding="utf-8").replace("CHARTS = True", "CHARTS = False"), encoding="utf-8")
    sa.run_pipeline(proj, through=7)
    log_txt = (proj / "output" / "execution_log.md").read_text(encoding="utf-8")
    assert "Active IR Methodology &amp; Guardrails Snapshot" in log_txt
    assert "`SIGGROUP_RULE`" in log_txt and "`AUTO_APPEND_MAJOR_MAP`" in log_txt
    assert log_txt.count("<details>") == log_txt.count("</details>")
