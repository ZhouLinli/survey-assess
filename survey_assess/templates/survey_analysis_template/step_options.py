"""Optional step-level configuration consolidated in one place.

`helperfunction/pipeline.py` automatically loads settings from this file for Stages 2, 3, 6-10, and 12,
eliminating the need to copy boilerplate step scripts into every project.

To fully override any individual step, create `src/<step_path>.py` defining `def run(p): ...`.
"""
try:
    import pandas as pd
except ImportError:
    pd = None

MUTATE_GROUP_RULES = []
SPLIT_USAGE_RULES = []
COMBINE_EXCLUSIVE = {}
COMBINE_SUMS = {}
DERIVED_ITEMS = {}
POSITIVE_ANSWERS = {}
YES_AS_QUESTION = True
REMOVE_SINGLE_DETAIL = False
CHART_MIN_COUNT = None
CHART_MIN_POINTS = None
CHART_EXCLUDE_QUESTION = None
PDF_TEMPLATE = None
REFERENCE_PPTX = None

# Stage 12: Student-Level Regression Feature Prep (output/12_student_regression_ready.xlsx)
# Run: `survey reg-prep` (after at least --through 3) or `survey run --through 12`
REG_USE_RAW_LIKERT = True
REG_EXTRA_KEYS = []
REG_INCLUDE_DEMO = False
REG_SCALE_MAP = {}
REG_REVERSE_ITEMS = []
REG_INCLUDE_COLS = []
REG_EXCLUDE_COLS = []
REG_MIN_NONNULL_RATIO = 0.30
REG_CORR_METHOD = "spearman"
REG_HIGH_CORR = 0.70
REG_N_COMPONENTS = None
REG_MAX_COMPONENTS = 8
REG_LOADING_CUTOFF = 0.45
REG_COMPOSITES = {}
REG_COMPOSITE_METHOD = "auto"
REG_MIN_ITEMS_RATIO = 0.50
REG_KEEP_STANDALONE = []
REG_INCLUDE_PCA_SCORES = "auto"
