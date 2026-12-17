# Shared recode rules live in helperfunction/0.setup/0_1.3recode_options.py (FIS_RULES).
# Machine-wide private rules can live in local_overrides/recode_rules.py or local_overrides/recode_map.xlsx.
from helperfunction import USE_DEFAULT_RECODE

RECODE = {}                 # Regex overrides, e.g., {r"^Excellent$": "High"} (takes precedence over shared rules)
RECODE_EXCLUDE = []         # Pre-clean column names kept uncollapsed (e.g., raw Likert or numeric sum inputs)
COLUMN_RENAME = {}          # Exact column renames applied before Step 1.4 pattern cleanup
LOGIC_PATTERNS = []         # Follow-up question fragments appended with the preceding question stem in Step 1.5
RECODE_PROFILE = None       # Optional named profile, e.g., "example_student_satisfaction"

# Per-question exact value replacements (highest precedence, locked against lower-layer regex rules)
RECODE_BY_QUESTION = {}     # {raw_question_header: {raw_option: new_option}}

# Optional Excel/CSV recode patch table inside data/ (defaults to "auto": drops like recode_patch.xlsx are picked up automatically)
# Required columns: raw_value, new_value (optional `question` blank = global; blank `new_value` = drop to NA)
RECODE_MAP_FILE = "auto"   # "auto" discovers data/recode_patch* / recode_map*; or set explicit filename / None

# Non-substantive values (Not Applicable, N/A, Not used, Prefer not to say, Don't know) are auto-converted to NA.
# List any option text here to explicitly retain it in the denominator (5-point "Neutral" is already retained).
NA_KEEP_VALUES = []
