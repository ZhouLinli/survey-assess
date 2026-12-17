# Default Stage 8 exports:
#   - output/overall/ and output/year/ (recent 5 years by default via HISTORY_RECENT_YEARS in 0_4history.py)
#   - output/siggroup/<group>/ (significant demographic/crosstab charts)
#   - output/siggroup/report_for_siggroup.docx (consolidated Word chartbook across all significant groups)
CHART_GROUPS = {
    "overall": ("Overall", []),
    "year": ("Year", None),
}
AUTO_CHART_DEMO_GROUPS = True
SIGGROUP_DIR = "siggroup"        # Groups significant subgroup folders under output/siggroup/<group>/; None flattens to output/<group>/
CLEAR_OLD_CHART_IMAGES = True    # Clears only stale .png/.jpg/.jpeg images before re-rendering (preserves .docx/.xlsx/.pdf)
SIG_CHARTS_ONLY = "auto"         # "auto" = significant items only for demo groups; [] = plot all items; or explicit list
SIGGROUP_RULE = "either"         # "either" (p<0.01 or >=10pp) | "both" | "stat" | "practical"
CHART_DOC = True                 # Build per-folder Word chartbooks (report_for_<folder>.docx)
SIGGROUP_DOC = True              # Build consolidated master Word chartbook (output/siggroup/report_for_siggroup.docx)
CHART_DOC_PAGE_BREAK = False     # False = compact flow; True = one chart per page
