# Optional prior-year summary table: defaults to "auto" (discovers history*/prior*/prev* in data/, or skips cleanly).
# Supported layouts: long (question, answer, group, percent), item (item, year, prt), wide (item + 4-digit year cols).
# Proportions accept either 0-1 decimals (0.56) or percentage strings ("56%").
HISTORY_FILE = "auto"            # "auto" discovers data/history*/prior*/prev*; or set explicit filename / None
HISTORY_LAYOUT = "auto"          # Auto-detects "long", "item", or "wide"
QA_MAP_FILE = None               # Optional mapping table (history_qa, current_qa) for reworded/retired items
HISTORY_RECENT_YEARS = 5         # Default 5 = recent 5 years incl. current YEAR; set None to include all years
HISTORY_EXCLUDE_YEARS = []       # Optional explicit year exclusions, e.g., [2022, 2023]
