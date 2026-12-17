# Raw export headers: setting FIRST_QUESTION slices from that column to the end (plus KEEP).
# FIRST_QUESTION = None retains all columns except EXCLUDE and auto-dropped platform metadata.
FIRST_QUESTION = None
KEEP = []
EXCLUDE = []
RENAME = {}                 # e.g., {"Response ID": "ppid"} matching ID in 0_0filepath.py
PROTECTED = []              # Extra ID or verbatim columns protected from recoding/renaming
# Shared defaults (helperfunction/0.setup/0_1.1kept_col.py): MIN_ROW_VALUES=4, MIN_COL_VALUES=2.
# To override, comment out the import and assign literals directly.
from helperfunction import MIN_ROW_VALUES, MIN_COL_VALUES
