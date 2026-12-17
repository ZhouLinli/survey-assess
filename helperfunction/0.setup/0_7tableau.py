# Shared Stage 7 defaults (mirrored in template src/0.setup/0_7tableau.py).
MASK_N = 5                       # Suppresses subgroups with total_n < MASK_N as "masked" in 7.1tableau.xlsx
WILSON_UNSTABLE_PP = 20.0        # Flags 95% Wilson CIs wider than this threshold (pp) as Unstable
USE_FISHER_FALLBACK = True       # Automatically falls back from chi-square to Fisher exact/MC when any observed or expected < 5
USE_DEFAULT_GROUP_LABELS = True  # Maps canonical demographic keys to clean display labels (project GROUP_LABELS overrides)

DEFAULT_GROUP_LABELS = {
    "class": "Class Level",
    "gender": "Gender",
    "res_comm": "Residency",
    "ethnicity": "Race / Ethnicity",
    "school": "School / College",
    "program_group": "Program Group",
    "first_gen": "First-Gen Status",
    "international": "International Status",
    "transfer": "Transfer Status",
    "pell": "Pell Status",
    "athlete": "Athlete Status",
}

# Subgroup comparison & siggroup screening defaults (IR statistical best practices)
SIGGROUP_SOURCE = "roster_only"  # "roster_only" (official Step 2.1 roster demographics) | "all" (all demo_* columns)
ROSTER_OFFICIAL_DEMOS = (
    "class",
    "gender",
    "res_comm",
    "ethnicity",
    "school",
    "program_group",
    "first_gen",
    "international",
    "transfer",
    "pell",
)
SIGGROUP_BLOCK_DEMO_CROSS = True # Prevent demo_* dimensions from crossing each other as A-by-B / B-by-A mirrors
SIGGROUP_PRACTICAL_PP = 10.0     # Minimum practical difference threshold in percentage points
SIGGROUP_ALPHA = 0.05            # Statistical significance alpha threshold for siggroup & forest plots
SIGGROUP_USE_FDR = False         # When True, use Benjamini-Hochberg FDR q < SIGGROUP_ALPHA instead of raw p
SIGGROUP_MIN_SUBGROUP_N = 10     # Minimum subgroup n required for siggroup charts & stable effect estimates (MASK_N=5 stays unchanged)

# Stage 7.2 Group Effects & Forest Plot modeling options
FOREST_ADJUST_COVARIATES = False # False (unadjusted Newcombe-Wilson Δpp) | True (auto roster covariates) | list[str]
FOREST_MULTICLASS_MODE = "auto"  # "auto": binary->largest ref, ordinal->first ref, nominal->one_vs_rest
FOREST_ORDINAL_REF = "first"     # "first" (e.g., Freshman) | "largest"
FOREST_MAX_ABS_BETA = 6.0        # Separation guardrail for covariate-adjusted logistic models
FOREST_MAX_SE = 2.5              # Standard-error guardrail for covariate-adjusted logistic models
