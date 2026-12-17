# Shared Stage 8 defaults (mirrored in template src/0.setup/0_8viz.py).

CHART_GROUPS = {
    "overall": ("Overall", []),
    "year": ("Year", None),
}

AUTO_CHART_DEMO_GROUPS = True
SIGGROUP_DIR = "siggroup"
CLEAR_OLD_CHART_IMAGES = True
SIG_CHARTS_ONLY = "auto"

# Subgroup screening rule (paired with CHART_MIN_POINTS / SIGGROUP_PRACTICAL_PP = 10pp):
# - "both" (default): statistically significant (p < 0.05, or FDR q < 0.05) AND practical gap >= 10pp
# - "either": statistically significant OR practical gap >= 10pp
# - "stat": statistically significant only
# - "practical": practical gap >= 10pp only
SIGGROUP_RULE = "both"

# APA/IR sample-size annotation & unified chart sorting controls
SHOW_COUNT_ON_BAR = False          # When not same_n on 8.2, False -> (N=...) / (n=...); True -> (count/total_n)
STACKED_FULL_SUM_THRESHOLD = 99.5  # Bar cumulative sum (%) threshold distinguishing full distributions vs. Top-2-Box stacks
STACKED_FULL_SORT_MODE = "tail_anchor_asc"  # "tail_anchor_asc" (e.g., Never asc) | "top_anchor_desc"

# Stage 8.5_1 Executive Forest Plot defaults
FOREST_PLOT = True                 # Generate multi-item percentage-point difference forest plots under output/siggroup/_forest/
FOREST_EFFECT_METRIC = "diff_pp"   # "diff_pp" (default, Δpp + 95% CI) | "or" (Odds Ratio + 95% CI)
FOREST_SORT_BY = "abs_diff_pp"     # "abs_diff_pp" (sort by |Δpp| desc) | "diff_pp" (sort by signed Δpp desc)
FOREST_SHOW_OR_NOTE = True         # Append compact OR note alongside Δpp [95% CI] when FOREST_EFFECT_METRIC == "diff_pp"
FOREST_MAX_ITEMS_PER_PAGE = 22     # Global sort first, then paginate if an overview exceeds this many items

# Word chartbook exports
CHART_DOC = True
SIGGROUP_DOC = True
CHART_DOC_PAGE_BREAK = False
