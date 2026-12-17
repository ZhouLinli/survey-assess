"""Configuration for downstream student retention modeling (edit this file per project)."""
from pathlib import Path

PROJECT = Path(__file__).resolve().parent

ENROLLMENT_FILE = "enrollment_retention.xlsx"
ENROLLMENT_SHEET = 0
ID_COL = "ppid"
COHORT_YEAR_COL = "cohort_year"
TARGET_COL = "retained_next_fall"

SURVEY_SOURCES = [
    {
        "prefix": "entry_survey",
        "path": "../2026_student_survey/output/12_student_regression_ready.xlsx",
        "sheet": "Student_Features",
        "id_col": "ppid",
        "year_col": "survey_year",
        "keep_cols": None,
    },
]

BASELINE_NUMERIC_COLS = ["hs_gpa", "term1_gpa", "credits_attempted", "unmet_need_k"]
BASELINE_CAT_COLS = ["first_gen", "res_comm", "school"]
SCHOOL_COL = "school"
MASK_N = 5

CV_FOLDS = 5
RANDOM_STATE = 2026
MISSING_INDICATOR_MIN_RATE = 0.05
LASSO_C_GRID = [0.05, 0.1, 0.25, 0.5, 1.0, 2.0]
LASSO_MIN_ABS_COEF = 0.03
FORCE_KEEP_IN_FINAL = ["hs_gpa", "first_gen"]
MANUAL_FINAL_FEATURES = []

EXPORT_INTERNAL_RISK_SCORES = True
HIGH_RISK_DROPOUT_PROB = 0.35
MED_RISK_DROPOUT_PROB = 0.20
