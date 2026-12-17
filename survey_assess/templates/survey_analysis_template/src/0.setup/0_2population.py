# Optional institutional roster: defaults to "auto" (discovers population*/roster* in data/, or skips cleanly).
# Set an explicit filename (e.g., "population_2026.xlsx") or None to disable.
POP_FILE = "auto"             # "auto" discovers data/population*/roster*; or set explicit filename / None
POP_KEY = "ppid"              # Roster join key after auto-detection or POP_RENAME
SURVEY_KEY = "ppid"           # Cleaned survey join key after Step 1.5 (see data/1.5clear_q.csv)
EMAIL_KEY = False             # Keep False for ppid merges; set True only when matching same-domain email prefixes

# Optional overrides (leave blank to rely on auto-detection; explicit values always take precedence)
POP_RENAME = {}               # e.g., {"Student Code": "ppid", "Dept": "school"}
POP_COLUMNS = []              # Blank = use auto-detected demographic columns; explicit list overrides
POP_VALUES = {}               # Value label replacements overlaid on top of USE_POP_DEFAULTS
LOOKUP_FILE = None            # Optional project-specific major-to-school table; blank uses local_overrides + built-in CSV
LOOKUP_KEY = "curriculum"     # Shared lookup key column after renaming

# Optional in-survey grouping variables copied as demo_* columns (use cleaned Step 1.5 names):
#   - Default []: Step 2.3 writes data/2.3_0crosstab_gp_prep.xlsx and suggests candidates not covered by the roster.
#   - "auto": auto-enables high-confidence in-survey demographic items (e.g., First gen status).
GROUP_COLUMNS = []            # Original item stays as a question unless also listed in SKIP_QUESTIONS
SKIP_QUESTIONS = []           # Metadata or group-only columns excluded from standalone question tabulation

# Shared defaults (helperfunction/0.setup/0_2population.py)
from helperfunction import (
    USE_POP_DEFAULTS,
    AUTO_DETECT_POP,
    USE_BUILTIN_MAJOR_MAP,
    AUTO_SUGGEST_GROUP_COLUMNS,
    STRICT_INSTITUTIONAL_SCHOOLS,
    AUTO_APPEND_MAJOR_MAP,
    AUTO_APPEND_USE_GUESSED_IMMEDIATELY,
    INCLUDE_PROGRAM_GROUP,
    PROGRAM_GROUP_MIN_N,
)
POP_DERIVED = {}              # e.g., {"athlete": lambda r: r["associations"].str.contains("Basketball|Soccer", na=False).map({True: "Athlete", False: "Non-athlete"})}
