"""Smoke tests covering CLI subcommands and Python API for survey-assess."""
from pathlib import Path
import pandas as pd

import survey_assess as sa
from survey_assess.cli import main as cli_main


def test_python_api_exports_and_wilson():
    assert sa.__version__ == "1.0.0"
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
    # 1) Create a synthetic project with `survey demo --setup-only` via CLI
    demo_dir = tmp_path / "demo_cli_proj"
    assert cli_main(["demo", "--dest", str(demo_dir), "--n", "50", "--setup-only"]) == 0
    assert (demo_dir / "data" / "raw.xlsx").is_file()
    assert (demo_dir / "data" / "roster.xlsx").is_file()

    # 2) Verify `survey new` separately on a fresh folder with --raw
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

    # 3) Run `survey inspect` -> `survey check` -> `survey run --through 7` -> `survey reg-prep`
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
    # Verify masking occurred for small subgroup (n < 5)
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

    # Standalone Python API helpers
    raw_df = pd.read_excel(proj / "data" / "raw.xlsx", dtype=object)
    raw_df = raw_df.rename(columns={"Response ID": "ppid", "Student Email": "email"})
    encoded, audit, meta = sa.encode_student_responses(raw_df, id_col="ppid", year=2026)
    assert len(encoded) == 60
    assert len(meta["encoded_item_cols"]) >= 6

    res = sa.explore_dimension_reduction(encoded, meta["encoded_item_cols"])
    assert "pca_loadings" in res
    assert not res["pca_loadings"].empty
