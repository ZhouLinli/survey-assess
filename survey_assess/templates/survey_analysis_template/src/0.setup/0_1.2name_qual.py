QUAL_COLUMNS = []          # Raw column names (after RENAME) forced into data/1.2qual.csv
QUANT_COLUMNS = []         # Closed-ended columns with long answers forced to stay in data/1.2quan.csv
QUAL_PATTERNS = []         # Additional header-prefix regex patterns routed to open-ended comments
# Shared default (helperfunction/0.setup/0_1.2name_qual.py): MAX_ANSWER_LENGTH=100.
from helperfunction import MAX_ANSWER_LENGTH
