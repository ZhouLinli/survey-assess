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
