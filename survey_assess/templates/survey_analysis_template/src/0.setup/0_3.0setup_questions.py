# Use cleaned Step 1.5 column names (data/1.5clear_q.csv). Remaining columns default to single-select.
MULTI = {}                   # e.g., {"Clubs": ["Art:Clubs", "Music:Clubs"]}
MULTI_LABEL = False          # Set True if multi-select cells store generic "Yes" values needing ": Option" suffixes
# Shared defaults (helperfunction/0.setup/0_3.0setup_questions.py): FILL_UNCHECKED, AUTO_OPTIONS, DEDUP_KEEP.
from helperfunction import FILL_UNCHECKED, AUTO_OPTIONS, DEDUP_KEEP
NUMERIC = []                 # e.g., ["Weekly hours"] summarized by mean and median (check data/3.0numeric_candidates.csv)
