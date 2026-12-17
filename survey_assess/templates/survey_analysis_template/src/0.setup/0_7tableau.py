# Shared defaults (helperfunction/0.setup/0_7tableau.py):
#   - MASK_N = 5 (suppresses subgroups with total_n < 5 as "masked" in 7.1tableau.xlsx)
#   - WILSON_UNSTABLE_PP = 20.0 (flags 95% Wilson CIs wider than 20pp as Unstable)
#   - USE_FISHER_FALLBACK = True (falls back from chi-square to Fisher exact/MC when any observed or expected < 5)
#   - USE_DEFAULT_GROUP_LABELS = True (maps class, gender, res_comm, school, etc. to clean display labels)
#   - SIGGROUP_SOURCE = "roster_only" (official Step 2.1 roster demographics; set "all" for all demo_* groups)
#   - SIGGROUP_BLOCK_DEMO_CROSS = True (blocks demo-by-demo A x B / B x A mirror duplicates)
#   - SIGGROUP_MIN_SUBGROUP_N = 10 (subgroup n >= 10 for siggroup charts & stable 7.2 group effect estimates)
#   - FOREST_ADJUST_COVARIATES = False (set True or list[str] for G-computation covariate-adjusted Δpp)
from helperfunction import (
    MASK_N,
    WILSON_UNSTABLE_PP,
    USE_FISHER_FALLBACK,
    USE_DEFAULT_GROUP_LABELS,
    SIGGROUP_SOURCE,
    ROSTER_OFFICIAL_DEMOS,
    SIGGROUP_BLOCK_DEMO_CROSS,
    SIGGROUP_PRACTICAL_PP,
    SIGGROUP_ALPHA,
    SIGGROUP_USE_FDR,
    SIGGROUP_MIN_SUBGROUP_N,
    FOREST_ADJUST_COVARIATES,
    FOREST_MULTICLASS_MODE,
    FOREST_ORDINAL_REF,
    FOREST_MAX_ABS_BETA,
    FOREST_MAX_SE,
)

# Use "auto" to test all non-Overall/Year groups (or pass an explicit list; case/underscore/space-insensitive)
TEST_GROUPS = "auto"          # Switch to explicit list (e.g., ["class", "gender", "res_comm", "school"]) if non-exclusive groups exist
PRACTICAL_GROUPS = "auto"     # Computes max-minus-min pp range across unmasked subgroups (>=3/5/10pp)
INCLUDE_GROUPS = []           # Empty list exports all groups (Overall + Year + all demo_* groups)
GROUP_LABELS = {}             # Custom Tableau display label overrides, e.g., {"res_comm": "Housing Status"}
