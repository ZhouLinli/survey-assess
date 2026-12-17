YES_QUESTION_TERMS = []       # Question stem keywords split out when displaying Yes-only items
ANSWER_PATTERNS = {}          # {exact_question: [(answer_regex, display_text)]}
QUESTION_PATTERNS = []        # [(question_regex, display_text)] (also applied to group_sec labels)
# Shared default (helperfunction/0.setup/0_6.2renameRegp_Q.py): SHORTEN_ANSWERS=True (context-safe shortening).
from helperfunction import SHORTEN_ANSWERS
