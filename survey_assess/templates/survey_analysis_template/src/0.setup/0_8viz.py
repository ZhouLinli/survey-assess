# Default Stage 8 exports:
#   - output/overall/ and output/year/ (recent 5 years by default via HISTORY_RECENT_YEARS in 0_4history.py)
#   - output/siggroup/_forest/ (executive multi-item Δpp + 95% CI forest plots)
#   - output/siggroup/<group>/ (selected subgroup breakdowns meeting SIGGROUP_RULE="both": p<0.05 AND >=10pp, n>=10)
#   - output/siggroup/report_for_siggroup.docx (two-part Word chartbook: Part 1 Forest Plots + Part 2 Breakdowns)
from helperfunction import (
    SHOW_COUNT_ON_BAR,
    STACKED_FULL_SUM_THRESHOLD,
    STACKED_FULL_SORT_MODE,
    FOREST_PLOT,
    FOREST_EFFECT_METRIC,
    FOREST_SORT_BY,
    FOREST_SHOW_OR_NOTE,
    FOREST_MAX_ITEMS_PER_PAGE,
)

CHART_GROUPS = {
    "overall": ("Overall", []),
    "year": ("Year", None),
}
AUTO_CHART_DEMO_GROUPS = True
SIGGROUP_DIR = "siggroup"        # Groups significant subgroup folders under output/siggroup/<group>/; None flattens to output/<group>/
CLEAR_OLD_CHART_IMAGES = True    # Clears only stale .png/.jpg/.jpeg images before re-rendering (preserves .docx/.xlsx/.pdf)
SIG_CHARTS_ONLY = "auto"         # "auto" = significant items only for demo groups; [] = plot all items; or explicit list
SIGGROUP_RULE = "both"           # "both" (p<0.05 AND >=10pp) | "either" | "stat" | "practical"
CHART_DOC = True                 # Build per-folder Word chartbooks (report_for_<folder>.docx)
SIGGROUP_DOC = True              # Build two-part master Word chartbook (output/siggroup/report_for_siggroup.docx)
CHART_DOC_PAGE_BREAK = False     # False = compact flow; True = one chart per page
