from datetime import date
from pathlib import Path

# Paths are relative to this project folder (input filenames resolve inside data/ unless absolute).
PROJECT = Path(__file__).resolve().parents[2]
RAW_FILE = "raw.xlsx"       # Supports .xlsx and .csv (first sheet by default for Excel)
SHEET = 0
SURVEY_NAME = PROJECT.name
# Pin YEAR to a fixed integer (e.g., 2026) for reproducible reruns across calendar years.
YEAR = date.today().year
ID = "ppid"                 # Cleaned unique respondent key (must be non-null for every valid row)

# Optional downstream stages; core tabulation stages 1-7 always run.
# Advanced step options (derived scores, positive rollups, chart filters, Stage 12 composites) live in step_options.py.
CHARTS = True
REPORT_FORMATS = ()         # e.g., ("docx", "pdf"); edit src/9pdf/9.1_2dynamic.ipynb before enabling
SLIDES = False              # Edit src/10ppt/10.1dynamic.ipynb before enabling
REG_PREP = False            # True (or --through 12 / --only-reg-prep) exports output/12_student_regression_ready.xlsx
