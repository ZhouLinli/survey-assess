# Shared Stage 4 defaults (mirrored in template src/0.setup/0_4history.py).
HISTORY_FILE = None
HISTORY_LAYOUT = "auto"
QA_MAP_FILE = "auto"             # "auto" discovers data/qa_map* / history_map* / map_qa* (skips cleanly if absent); or set explicit filename / None
HISTORY_RECENT_YEARS = 5         # Default 5 = recent 5 years incl. current YEAR; set None to show all historical years
HISTORY_EXCLUDE_YEARS = []       # Optional explicit year exclusions, e.g., [2020, 2021]
