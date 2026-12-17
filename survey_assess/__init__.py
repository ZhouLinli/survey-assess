"""survey_assess — Python toolkit for institutional research survey analysis, significance testing, and regression prep.

Quick start:
1) From any terminal via the global CLI:
     survey new 2026_student_survey --raw raw.xlsx
     cd 2026_student_survey
     survey inspect && survey check && survey run --through 7
     survey reg-prep

2) From any Jupyter Notebook or Python script:
     import survey_assess as sa
     sa.run_pipeline("./2026_student_survey", through=7)
     encoded, audit, meta = sa.encode_student_responses(df, id_col="ppid", year=2026)
     res = sa.explore_dimension_reduction(encoded, meta["encoded_item_cols"])
"""
__version__ = "1.5.0"

from .project_ops import (
    check_project,
    get_template_dir,
    inspect_raw,
    list_steps,
    new_project,
    project_status,
    run_demo,
    run_pipeline,
    run_reg_prep,
)

__all__ = [
    "__version__",
    "new_project",
    "inspect_raw",
    "check_project",
    "project_status",
    "list_steps",
    "run_demo",
    "run_pipeline",
    "run_reg_prep",
    "get_template_dir",
]


def __getattr__(name: str):
    """Forward core analysis functions and shared constants from helperfunction (e.g., single_pct, mask_small_groups, ANSWER_ORDER)."""
    import helperfunction
    return getattr(helperfunction, name)
