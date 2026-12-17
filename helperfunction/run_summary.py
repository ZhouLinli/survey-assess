"""Execution log (`output/execution_log.md`), diagnostic impact annotations, and concise terminal summary engine.

Core design:
1. All `data/*_prep.xlsx` diagnostic workbooks automatically append `impact_if_ignored` and `impact_if_fixed`
   columns so analysts can triage issues directly inside Excel.
2. Every `survey run` overwrites a layered, collapsible Markdown report at `output/execution_log.md`:
   - Opens with a Markdown Preview tip (VS Code `Cmd + Shift + V` / `Ctrl + Shift + V`);
   - Keeps the main view scannable while folding handling steps, fixes, and impact comparisons into `<details>` blocks.
3. Terminal output stays concise (6-10 lines) with aligned `[DONE]` / `[LOG]` / `[REVIEW]` / `[NEXT]` tags.
"""
from datetime import datetime
import json
import re
from pathlib import Path
import pandas as pd

EXECUTION_LOG_REL = "output/execution_log.md"

PREP_REGISTRY = (
    {
        "filename": "1.1_0select_col_prep.xlsx",
        "stage": 1,
        "label": "1.1 Column trimming, ppid auto-detection & metadata drops",
        "sheet": 0,
        "edit_where": "src/0.setup/0_1.1kept_col.py (RENAME / KEEP / EXCLUDE / PPID_VALUE_PATTERN)",
    },
    {
        "filename": "1.2_0qualquan_prep.xlsx",
        "stage": 1,
        "label": "1.2 Open-ended (qual / please specify) vs. quantitative split",
        "sheet": 0,
        "edit_where": "src/0.setup/0_1.2name_qual.py (QUAL_COLUMNS / QUANT_COLUMNS / QUAL_PATTERNS)",
    },
    {
        "filename": "1.3_0recode_prep.xlsx",
        "stage": 1,
        "label": "1.3 Recode rules, Auto-NA denominator audit & count-item guard",
        "sheet": "Column_Recode_Audit",
        "edit_where": "src/0.setup/0_1.3recode_options.py (RECODE_MAP_FILE / RECODE_BY_QUESTION / RECODE_EXCLUDE / NA_KEEP_VALUES) or local_overrides/recode_map.xlsx",
    },
    {
        "filename": "1.4_0rename_col_prep.xlsx",
        "stage": 1,
        "label": "1.4 Cleaned question stems & duplicate stem collision check",
        "sheet": 0,
        "edit_where": "src/0.setup/0_1.3recode_options.py (COLUMN_RENAME) or 0_1.2name_qual.py (QUAL_COLUMNS)",
    },
    {
        "filename": "2.1_1_0pop_prep.xlsx",
        "stage": 2,
        "label": "2.1 Roster auto-detection, PII skip & major-to-school coverage",
        "sheet": "Pop_Diagnostics",
        "extra_sheets": ("Column_Auto_Detect", "Unmapped_Majors"),
        "edit_where": "src/0.setup/0_2population.py (POP_FILE / POP_KEY / POP_RENAME / POP_COLUMNS / POP_VALUES) or local_overrides/major_to_school.xlsx",
    },
    {
        "filename": "2.1_2_0merge_gp_prep.xlsx",
        "stage": 2,
        "label": "2.1 Roster join rate, float/leading-zero normalization & key conflicts",
        "sheet": 0,
        "edit_where": "src/0.setup/0_2population.py (POP_KEY / SURVEY_KEY / EMAIL_KEY / POP_RENAME)",
    },
    {
        "filename": "2.3_0crosstab_gp_prep.xlsx",
        "stage": 2,
        "label": "2.3 In-survey grouping candidates & GROUP_COLUMNS validation",
        "sheet": 0,
        "edit_where": "src/0.setup/0_2population.py (GROUP_COLUMNS / SKIP_QUESTIONS)",
    },
    {
        "filename": "3.0_0setup_prep.xlsx",
        "stage": 3,
        "label": "3.0 MULTI / NUMERIC / ID integrity & deduplication audit",
        "sheet": 0,
        "edit_where": "src/0.setup/0_3.0setup_questions.py (MULTI / NUMERIC / DEDUP_KEEP) or 0_0filepath.py (ID)",
    },
    {
        "filename": "4.1_1_0history_prep.xlsx",
        "stage": 4,
        "label": "4.1 Prior-year history layout, duplicate rows & year overlap check",
        "sheet": 0,
        "edit_where": "src/0.setup/0_4history.py (HISTORY_FILE / HISTORY_LAYOUT / HISTORY_RECENT_YEARS / HISTORY_EXCLUDE_YEARS)",
    },
    {
        "filename": "4.1_2map_fullqa.xlsx",
        "stage": 4,
        "label": "4.1 Historical QA alignment, missed recodes & same-year collisions",
        "sheet": 0,
        "edit_where": "src/0.setup/0_4history.py (QA_MAP_FILE) or 0_1.3recode_options.py (RECODE_MAP_FILE)",
    },
    {
        "filename": "7.1_0group_compare_prep.xlsx",
        "stage": 7,
        "label": "7.1 Subgroup significance/practical config matches & unmasked N",
        "sheet": 0,
        "edit_where": "src/0.setup/0_7tableau.py (TEST_GROUPS / PRACTICAL_GROUPS / GROUP_LABELS / INCLUDE_GROUPS / MASK_N)",
    },
)

STEP_TO_PREP_FILES = {
    "1.split_raw/1.1select_col.py": ("1.1_0select_col_prep.xlsx",),
    "1.split_raw/1.2qualquan.py": ("1.2_0qualquan_prep.xlsx",),
    "1.split_raw/1.3recode_value.py": ("1.3_0recode_prep.xlsx",),
    "1.split_raw/1.4rename_col.py": ("1.4_0rename_col_prep.xlsx",),
    "2.add_var/2.1_1pop_gp.py": ("2.1_1_0pop_prep.xlsx",),
    "2.add_var/2.1_2merge_gp.py": ("2.1_2_0merge_gp_prep.xlsx",),
    "2.add_var/2.3crosstab_gp.py": ("2.3_0crosstab_gp_prep.xlsx",),
    "3.calc_pct/3.0_1SETUP_Q.py": ("3.0_0setup_prep.xlsx",),
    "3.calc_pct/3.0_3dedupppid.py": ("3.0_0setup_prep.xlsx",),
    "4.add_pct/4.1_1prep_history.py": ("4.1_1_0history_prep.xlsx",),
    "4.add_pct/4.1_2prep_fullmap.py": ("4.1_2map_fullqa.xlsx",),
    "4.add_pct/4.2update_history.py": ("4.1_2map_fullqa.xlsx",),
    "7.tableau/7.1_1sigtest.py": ("7.1_0group_compare_prep.xlsx",),
}

ISSUE_PLAYBOOK = {
    "ERROR: FIRST_QUESTION_MATCHED_": {
        "title": "FIRST_QUESTION did not match a single unique column",
        "current_handling": "Step 1.1 halted safely before trimming any columns.",
        "if_ignored": "Pipeline stops at Step 1.1 and cannot execute downstream stages.",
        "where_to_review": "Top `ERROR` rows in `data/1.1_0select_col_prep.xlsx` and `output/0_raw_profile.csv`.",
        "solution": [
            "Open `src/0.setup/0_1.1kept_col.py`.",
            "Set `FIRST_QUESTION` to a unique header prefix (or `None` to keep all columns).",
            "Re-run `survey run --through 1`.",
        ],
        "if_solved": "Step 1.1 cleanly slices survey items and proceeds to quant/qual routing.",
    },
    "ERROR: DUPLICATE_AFTER_RENAME": {
        "title": "Duplicate column names produced after Step 1.1 RENAME",
        "current_handling": "Step 1.1 halted safely to prevent ambiguous column references.",
        "if_ignored": "Pipeline stops at Step 1.1 and cannot continue.",
        "where_to_review": "Top `ERROR: DUPLICATE_AFTER_RENAME` rows in `data/1.1_0select_col_prep.xlsx`.",
        "solution": [
            "Open `src/0.setup/0_1.1kept_col.py`.",
            "Edit `RENAME` so no two raw columns map to the same output name.",
            "Re-run `survey run --through 1`.",
        ],
        "if_solved": "All output columns are unique and proceed cleanly to Step 1.2.",
    },
    "ERROR: MISSING_KEEP_COL": {
        "title": "Column listed in KEEP not found in raw export",
        "current_handling": "Flagged as an error in `1.1_0select_col_prep.xlsx`; the missing column will not be retained.",
        "if_ignored": "Intended ID or metadata columns may be dropped (blocking Stage 3 if it is the respondent key).",
        "where_to_review": "Top `ERROR: MISSING_KEEP_COL` rows in `data/1.1_0select_col_prep.xlsx`.",
        "solution": [
            "Check exact raw headers in `output/0_raw_profile.csv`.",
            "Fix or remove the unmatched column name in `KEEP` (`src/0.setup/0_1.1kept_col.py`).",
        ],
        "if_solved": "Required ID and metadata columns are preserved accurately.",
    },
    "ERROR: MISSING_EXCLUDE_COL": {
        "title": "Column listed in EXCLUDE not found in raw export",
        "current_handling": "The typo matched nothing, so the intended column was not excluded.",
        "if_ignored": "An unintended metadata column may remain in the quantitative dataset and appear in charts.",
        "where_to_review": "`ERROR: MISSING_EXCLUDE_COL` rows in `data/1.1_0select_col_prep.xlsx`.",
        "solution": [
            "Open `src/0.setup/0_1.1kept_col.py`.",
            "Update or remove the unmatched entry in `EXCLUDE` following the `suggestion` column.",
        ],
        "if_solved": "Non-survey columns are cleanly excluded from downstream reporting.",
    },
    "WARN: ID_NOT_PRESENT_AFTER_1.1": {
        "title": "Primary respondent ID column missing after Step 1.1",
        "current_handling": "Step 1.1 finished, but the `ID` configured in `0_0filepath.py` is absent from the output.",
        "if_ignored": "Step 3.0_3 deduplication will fail and roster merging on `ppid` will not work.",
        "where_to_review": "`WARN: ID_NOT_PRESENT_AFTER_1.1` row in `data/1.1_0select_col_prep.xlsx`.",
        "solution": [
            "Open `src/0.setup/0_1.1kept_col.py`.",
            "Map the raw respondent ID header to `'ppid'` in `RENAME` (or customize `PPID_VALUE_PATTERN`).",
        ],
        "if_solved": "Primary key flows through roster merges, deduplication, and Stage 12 regression prep.",
    },
    "WARN: CANDIDATE_DROP_META": {
        "title": "Potential platform metadata column retained",
        "current_handling": "Column is currently kept and will be tabulated and charted like a survey question.",
        "if_ignored": "System timestamps, URLs, or collector fields may clutter tables and chartbooks.",
        "where_to_review": "`WARN: CANDIDATE_DROP_META` rows in `data/1.1_0select_col_prep.xlsx`.",
        "solution": [
            "Confirm the column has no analytical value, then open `src/0.setup/0_1.1kept_col.py`.",
            "Add the column name to `EXCLUDE = [...]` and re-run.",
        ],
        "if_solved": "Outputs and chartbooks contain only substantive survey items.",
    },
    "WARN: HIGH_CARDINALITY_QUAN": {
        "title": "High-cardinality text column kept in quantitative table",
        "current_handling": "Column stays in `data/1.2quan.csv` and will be tabulated as a multi-category closed item.",
        "if_ignored": "If it is actually free-text, charts will expand into dozens of sparse text bars; safe to ignore for fixed dropdowns (e.g., majors).",
        "where_to_review": "`sample_values` and `unique_n` in `data/1.2_0qualquan_prep.xlsx`.",
        "solution": [
            "If open-ended, open `src/0.setup/0_1.2name_qual.py`.",
            "Add the column name to `QUAL_COLUMNS = [...]` and re-run.",
        ],
        "if_solved": "Free-text responses route cleanly to `data/1.2qual.csv` while keeping quantitative charts clean.",
    },
    "INFO: AUTO_QUAL": {
        "title": "Column auto-routed to open-ended comments (`1.2qual.csv`)",
        "current_handling": "Excluded from quantitative percentages and saved only in `data/1.2qual.csv`.",
        "if_ignored": "Expected behavior for open-ended and `Please specify` columns; intervene only if a closed item was misrouted.",
        "where_to_review": "`INFO: AUTO_QUAL` rows in `data/1.2_0qualquan_prep.xlsx`.",
        "solution": [
            "If a quantitative item was misclassified, add it to `QUANT_COLUMNS` in `src/0.setup/0_1.2name_qual.py`.",
        ],
        "if_solved": "Item returns to quantitative tabulation and charting.",
    },
    "ERROR: PARTIAL_BINARY_RECODE": {
        "title": "Incomplete binary recode (mixed collapsed labels and raw options)",
        "current_handling": "Pipeline continues, but the column mixes collapsed labels (e.g., `Yes`/`No`) with unrecoded text; Step 3.5 filtering only `No` will distort rates.",
        "if_ignored": "Charts and Tableau percentages for this item will have inconsistent denominators and misleading labels.",
        "where_to_review": "`data/1.3_0recode_prep.xlsx` (`Column_Recode_Audit` sheet) and `data/1.3_0ai_recode_prompt.txt`.",
        "solution": [
            "Upload `data/1.3_0ai_recode_prompt.txt` to an AI assistant to generate `recode_patch.xlsx`.",
            "Drop `recode_patch.xlsx` directly into `data/` (auto-detected by default `RECODE_MAP_FILE = 'auto'`; or add reusable rules to `local_overrides/recode_map.xlsx`).",
            "Or, to preserve the full uncollapsed scale, add the column to `RECODE_EXCLUDE` in `src/0.setup/0_1.3recode_options.py`.",
        ],
        "if_solved": "All response options align cleanly for accurate top-box or full-scale reporting.",
    },
    "WARN: UNCOLLAPSED_SCALE": {
        "title": "Uncollapsed ordinal / attitude scale detected",
        "current_handling": "Full multi-level options are retained and plotted as stacked or multi-bar charts.",
        "if_ignored": "Fine if you want the full multi-level distribution; will misalign with prior years if historical data used binary top-box labels.",
        "where_to_review": "`data/1.3_0recode_prep.xlsx` (`Column_Recode_Audit` sheet).",
        "solution": [
            "To collapse to binary: use `data/1.3_0ai_recode_prompt.txt` and drop `recode_patch.xlsx` into `data/` (auto-detected by `RECODE_MAP_FILE = 'auto'`), or update `local_overrides/recode_map.xlsx`.",
            "To intentionally keep multi-level options: add the column to `RECODE_EXCLUDE` in `src/0.setup/0_1.3recode_options.py`.",
        ],
        "if_solved": "Locks in the intended reporting scale and prevents Stage 4 historical mismatches.",
    },
    "ERROR: DUPLICATE_NEW_NAME": {
        "title": "Duplicate cleaned question stems in Step 1.4",
        "current_handling": "Step 1.4 halted safely to prevent duplicate question stems from overwriting each other.",
        "if_ignored": "Pipeline stops at Step 1.4 and cannot proceed to Stages 2-8.",
        "where_to_review": "Top `ERROR: DUPLICATE_NEW_NAME` rows in `data/1.4_0rename_col_prep.xlsx`.",
        "solution": [
            "Add distinct names in `COLUMN_RENAME` (`src/0.setup/0_1.3recode_options.py`), or route write-in columns to `QUAL_COLUMNS` (`src/0.setup/0_1.2name_qual.py`).",
        ],
        "if_solved": "Every quantitative item has a unique, clean stem for downstream reporting.",
    },
    "ERROR: EMPTY_NEW_NAME": {
        "title": "Empty column name after Step 1.4 cleanup",
        "current_handling": "Step 1.4 halted safely to prevent blank headers.",
        "if_ignored": "Pipeline stops at Step 1.4.",
        "where_to_review": "`ERROR: EMPTY_NEW_NAME` rows in `data/1.4_0rename_col_prep.xlsx`.",
        "solution": [
            "Assign a clear name in `COLUMN_RENAME` (`src/0.setup/0_1.3recode_options.py`), or exclude the column in `src/0.setup/0_1.1kept_col.py`.",
        ],
        "if_solved": "Column gets a readable header and passes Step 1.4 cleanly.",
    },
    "WARN: LONG_NEW_NAME": {
        "title": "Cleaned question stem exceeds 120 characters",
        "current_handling": "Full stem is preserved; charts auto-wrap titles and truncate filenames at 75 characters.",
        "if_ignored": "No functional impact; chart titles may simply wrap onto multiple lines.",
        "where_to_review": "`WARN: LONG_NEW_NAME` rows in `data/1.4_0rename_col_prep.xlsx`.",
        "solution": [
            "Optional: shorten display stems via `COLUMN_RENAME` (`0_1.3recode_options.py`) or `QUESTION_PATTERNS` (`0_6.2renameRegp_Q.py`).",
        ],
        "if_solved": "Produces tighter, cleaner chart titles and Tableau labels.",
    },
    "INFO: MAJOR_MAP_NEEDS_REVIEW": {
        "title": "Auto-added or flagged major mappings awaiting review",
        "current_handling": "New curricula were auto-appended to `local_overrides/major_to_school.xlsx` with `review_status = 'Needs Review'` (existing rows are never overwritten) and mapped using the institution's constrained school vocabulary.",
        "if_ignored": "Pipeline runs with 100% coverage using the constrained guesses, but unverified guesses may remain until reviewed.",
        "where_to_review": "Filter `review_status == 'Needs Review'` in `local_overrides/major_to_school.xlsx` (or inspect `Unmapped_Majors` in `data/2.1_1_0pop_prep.xlsx`).",
        "solution": [
            "Open `local_overrides/major_to_school.xlsx` directly in Excel.",
            "Verify or edit `school` and `program_group` on amber-highlighted `Needs Review` rows, change `review_status` to `Approved`, and save.",
            "Re-run `survey run --through 3` — your edits take effect immediately and will never be overwritten.",
        ],
        "if_solved": "Locks in institutional ground truth across all current and future surveys.",
    },
    "WARN: UNMAPPED_MAJORS": {
        "title": "Unmapped majors in school lookup",
        "current_handling": "When `local_overrides/major_to_school.xlsx` exists and `AUTO_APPEND_MAJOR_MAP = True`, new majors are automatically appended (append-only, never overwriting existing rows) as `review_status = 'Needs Review'` using your institution's constrained school vocabulary and applied immediately; otherwise students remain `NA` under `demo_school`.",
        "if_ignored": "If auto-appended, constrained guesses are used until reviewed; if not auto-appended, `School / College` subgroup N is understated and smaller units may drop below `MASK_N` (5).",
        "where_to_review": "Filter `review_status == 'Needs Review'` in `local_overrides/major_to_school.xlsx` (amber rows) and inspect `Unmapped_Majors` in `data/2.1_1_0pop_prep.xlsx` (`curriculum`, `guessed_school`, `guessed_program_group`, `auto_appended`).",
        "solution": [
            "If `auto_appended = True`: open `local_overrides/major_to_school.xlsx` directly, filter `review_status = 'Needs Review'`, verify/edit `school` and `program_group`, change `review_status` to `Approved`, and save.",
            "If `auto_appended = False`: copy `curriculum` and `guessed_school` from `data/2.1_1_0pop_prep.xlsx` (`Unmapped_Majors`) into `local_overrides/major_to_school.xlsx` (or `helperfunction/0.setup/major_to_school.csv`).",
            "Re-run `survey run --through 3` — your approved mappings persist across all current and future surveys.",
        ],
        "if_solved": "Locks in 100% verified `School / College` and `Program Group` coverage without ever losing manual edits.",
    },
    "WARN: MAJOR_MAP_LOCKED": {
        "title": "Could not auto-append to `major_to_school.xlsx` (file open in Excel)",
        "current_handling": "Step 2.1 continued safely without modifying the locked workbook; new majors were logged in `data/2.1_1_0pop_prep.xlsx` (`Unmapped_Majors`).",
        "if_ignored": "New majors were not persisted to `local_overrides/major_to_school.xlsx` and will stay unmapped until appended.",
        "where_to_review": "`Pop_Diagnostics` and `Unmapped_Majors` sheets in `data/2.1_1_0pop_prep.xlsx`.",
        "solution": [
            "Close `local_overrides/major_to_school.xlsx` in Excel.",
            "Re-run `survey run --through 3` so Step 2.1 can append new majors cleanly as `Needs Review`.",
        ],
        "if_solved": "Auto-appends new majors safely without overwriting existing rows.",
    },
    "ERROR: DUPLICATE_POP_COLUMN": {
        "title": "Duplicate column names in roster",
        "current_handling": "Step 2.1 halted safely after writing diagnostics to avoid 2D duplicate-column pandas errors.",
        "if_ignored": "Pipeline stops at Step 2.1 and cannot merge roster demographics.",
        "where_to_review": "Top `ERROR` rows in `data/2.1_1_0pop_prep.xlsx` (`Pop_Diagnostics` & `Column_Auto_Detect`).",
        "solution": [
            "Identify which columns collide under the same renamed header.",
            "Deduplicate raw roster headers or map only one column to that name in `POP_RENAME` (`src/0.setup/0_2population.py`), then re-run.",
        ],
        "if_solved": "Eliminates column collisions so major lookup and roster merging proceed cleanly.",
    },
    "ERROR: MULTIPLE_AUTO_POP_FILES": {
        "title": "Multiple candidate roster files found in `data/`",
        "current_handling": "Step 2.1 refused to guess and halted safely.",
        "if_ignored": "Pipeline stops at Step 2.1.",
        "where_to_review": "`Pop_Diagnostics` sheet in `data/2.1_1_0pop_prep.xlsx`.",
        "solution": [
            "Set `POP_FILE` to the exact filename in `src/0.setup/0_2population.py` (or remove old roster files from `data/`), then re-run.",
        ],
        "if_solved": "Locks onto the single intended roster file and resumes auto-detection.",
    },
    "ERROR: MISSING_POP_KEY": {
        "title": "Roster merge key `POP_KEY` not found",
        "current_handling": "Step 2.1 halted safely before merging.",
        "if_ignored": "Pipeline stops at Step 2.1 and cannot attach institutional demographics.",
        "where_to_review": "`Column_Auto_Detect` sheet in `data/2.1_1_0pop_prep.xlsx` for exact roster headers.",
        "solution": [
            "Map the roster ID column to `'ppid'` in `POP_RENAME` (or update `POP_KEY`) in `src/0.setup/0_2population.py`, then re-run.",
        ],
        "if_solved": "Aligns roster primary key so student demographics merge cleanly.",
    },
    "ERROR: POP_KEY_IN_POP_COLUMNS": {
        "title": "Primary key `POP_KEY` mistakenly included in `POP_COLUMNS`",
        "current_handling": "Step 2.1 halted safely to prevent creating hundreds of single-student demographic groups.",
        "if_ignored": "Pipeline stops at Step 2.1.",
        "where_to_review": "`Pop_Diagnostics` sheet in `data/2.1_1_0pop_prep.xlsx`.",
        "solution": [
            "Open `src/0.setup/0_2population.py` and remove the ID key (e.g., `'ppid'`) from `POP_COLUMNS`.",
        ],
        "if_solved": "Generates subgroup breakouts only for meaningful demographic dimensions.",
    },
    "ERROR: MISSING_POP_COLUMN": {
        "title": "Column listed in `POP_COLUMNS` not found in roster",
        "current_handling": "Step 2.1 halted safely with closest header suggestions.",
        "if_ignored": "Pipeline stops at Step 2.1.",
        "where_to_review": "`Pop_Diagnostics` and `Column_Auto_Detect` sheets in `data/2.1_1_0pop_prep.xlsx`.",
        "solution": [
            "Check `renamed_to` in `Column_Auto_Detect` and update `POP_COLUMNS` or `POP_RENAME` in `src/0.setup/0_2population.py`.",
        ],
        "if_solved": "All requested roster demographic columns merge cleanly.",
    },
    "ERROR: INVALID_LOOKUP_FILE": {
        "title": "Invalid major-to-school lookup file format",
        "current_handling": "Step 2.1 halted safely.",
        "if_ignored": "Cannot map `demo_school`; pipeline stops at Step 2.1.",
        "where_to_review": "`Pop_Diagnostics` sheet in `data/2.1_1_0pop_prep.xlsx`.",
        "solution": [
            "Verify `LOOKUP_FILE` has at least `curriculum` and `school` columns with no extra blank header rows.",
        ],
        "if_solved": "Lookup table loads cleanly and populates `demo_school`.",
    },
    "ERROR: MISSING_LOOKUP_KEY": {
        "title": "Major lookup key `LOOKUP_KEY` not found in roster",
        "current_handling": "Step 2.1 halted safely.",
        "if_ignored": "Cannot join `LOOKUP_FILE`; pipeline stops at Step 2.1.",
        "where_to_review": "`Column_Auto_Detect` sheet in `data/2.1_1_0pop_prep.xlsx`.",
        "solution": [
            "Map the major column to `curriculum` in `POP_RENAME` (or update `LOOKUP_KEY`) in `src/0.setup/0_2population.py`.",
        ],
        "if_solved": "Maps student majors to `demo_school` cleanly.",
    },
    "ERROR: POP_DERIVED_FAILED": {
        "title": "Custom `POP_DERIVED` transformation raised an error",
        "current_handling": "Step 2.1 caught the exception and halted safely.",
        "if_ignored": "Derived demographic groups cannot be built; pipeline stops.",
        "where_to_review": "`Pop_Diagnostics` sheet in `data/2.1_1_0pop_prep.xlsx`.",
        "solution": [
            "Verify columns referenced in `POP_DERIVED` (`src/0.setup/0_2population.py`) match `renamed_to` in `Column_Auto_Detect`.",
        ],
        "if_solved": "Derived demographic groups compute cleanly and enter subgroup comparisons.",
    },
    "INFO: DUPLICATE_SEMANTIC_SKIPPED": {
        "title": "Redundant semantic roster column skipped to avoid collision",
        "current_handling": "Kept the higher-priority column (e.g., `Curriculum` over `Major`) and left the duplicate unrenamed.",
        "if_ignored": "Usually optimal; no action required unless you prefer the skipped column.",
        "where_to_review": "`Column_Auto_Detect` sheet in `data/2.1_1_0pop_prep.xlsx`.",
        "solution": [
            "To prefer the skipped column instead, map it explicitly in `POP_RENAME` (`src/0.setup/0_2population.py`).",
        ],
        "if_solved": "Uses your preferred roster source column for that demographic dimension.",
    },
    "INFO: NOT_SELECTED": {
        "title": "Additional roster columns not auto-selected as groups",
        "current_handling": "Left out of `demo_*` breakouts to keep reporting dimensions focused.",
        "if_ignored": "No impact on existing analyses; add manually only if you want breakouts by that field.",
        "where_to_review": "`Column_Auto_Detect` sheet in `data/2.1_1_0pop_prep.xlsx`.",
        "solution": [
            "To add a column as a grouping dimension, include it in `POP_RENAME` and `POP_COLUMNS` (`src/0.setup/0_2population.py`).",
        ],
        "if_solved": "Generates subgroup percentages, significance tests, and `siggroup` charts for the added field.",
    },
    "ERROR: MISSING_SURVEY_KEY": {
        "title": "Survey join key `SURVEY_KEY` not found",
        "current_handling": "Step 2.1_2 halted safely before merging.",
        "if_ignored": "Cannot join roster; pipeline stops at Step 2.1_2.",
        "where_to_review": "`data/2.1_2_0merge_gp_prep.xlsx` and headers of `data/1.5clear_q.csv`.",
        "solution": [
            "Set `SURVEY_KEY` in `src/0.setup/0_2population.py` to the exact cleaned ID column in `data/1.5clear_q.csv` (usually `'ppid'`).",
        ],
        "if_solved": "Survey responses left-join cleanly onto the institutional roster.",
    },
    "ERROR: COLUMN_OVERLAP": {
        "title": "Roster column name collides with a survey column",
        "current_handling": "Step 2.1_2 halted safely to prevent overwriting a survey question.",
        "if_ignored": "Pipeline stops at Step 2.1_2.",
        "where_to_review": "`ERROR: COLUMN_OVERLAP` row in `data/2.1_2_0merge_gp_prep.xlsx`.",
        "solution": [
            "Rename the colliding roster column in `POP_RENAME` and update `POP_COLUMNS` in `src/0.setup/0_2population.py`.",
        ],
        "if_solved": "Eliminates header conflict and merges `demo_*` columns cleanly.",
    },
    "ERROR: DUPLICATE_ROSTER_KEY": {
        "title": "Duplicate primary keys found in roster",
        "current_handling": "Step 2.1_2 halted safely to prevent a `many_to_one` merge from multiplying survey rows.",
        "if_ignored": "Pipeline stops at Step 2.1_2 (forcing the join would inflate N and corrupt percentages).",
        "where_to_review": "`roster_key_uniqueness` row in `data/2.1_2_0merge_gp_prep.xlsx` (includes sample duplicate keys).",
        "solution": [
            "Deduplicate the roster to one row per student key (or disable `EMAIL_KEY` if local-part prefixes collide), then re-run.",
        ],
        "if_solved": "Enforces a strict `many_to_one` left join with one row per respondent.",
    },
    "WARN: LEADING_ZERO_MISMATCH": {
        "title": "Leading-zero length mismatch between survey and roster numeric IDs",
        "current_handling": "Left join kept all respondents, but IDs with mismatched zero-padding failed to match and have `NA` for all `demo_*` fields.",
        "if_ignored": "Many respondents are dropped from demographic comparisons, lowering subgroup N and introducing coverage bias.",
        "where_to_review": "`key_format_normalization` row in `data/2.1_2_0merge_gp_prep.xlsx`.",
        "solution": [
            "Zero-pad numeric `ppid` values consistently as text in both survey and roster files, save, and re-run `survey run --through 3`.",
        ],
        "if_solved": "Restores near-100% roster match rates and complete demographic subgroup counts.",
    },
    "WARN: LOW_MATCH_RATE": {
        "title": "Survey-to-roster match rate below 70%",
        "current_handling": "Left join retained all survey rows; unmatched rows have `NA` for `demo_*` and are excluded from demographic denominators.",
        "if_ignored": "Demographic breakouts cover only a subset of respondents, weakening representativeness.",
        "where_to_review": "`survey_roster_match_rate` row in `data/2.1_2_0merge_gp_prep.xlsx` (with unmatched samples).",
        "solution": [
            "Inspect unmatched samples and verify `SURVEY_KEY`, `POP_KEY`, `EMAIL_KEY`, and roster population scope, then re-run.",
        ],
        "if_solved": "Recovers high match rates for reliable subgroup comparisons.",
    },
    "WARN: PARTIAL_UNMATCHED": {
        "title": "Some respondents did not match the roster",
        "current_handling": "Left join retained all responses in `Overall`/`Year`; unmatched rows are `NA` in roster breakouts.",
        "if_ignored": "Safe to ignore for test/non-enrolled records; otherwise slightly reduces demographic subgroup N.",
        "where_to_review": "`survey_roster_match_rate` row in `data/2.1_2_0merge_gp_prep.xlsx`.",
        "solution": [
            "Spot-check unmatched sample IDs; ignore expected non-enrolled cases or refresh the roster if students were omitted.",
        ],
        "if_solved": "Documents unmatched records cleanly or recovers missing student demographics.",
    },
    "WARN: EMAIL_KEY_ON_NON_EMAIL": {
        "title": "`EMAIL_KEY = True` enabled on a non-email ID key",
        "current_handling": "Merge proceeds, but needlessly checks for `@` email stripping.",
        "if_ignored": "Minimal practical effect on plain IDs, though semantically misleading.",
        "where_to_review": "`email_key_sanity` row in `data/2.1_2_0merge_gp_prep.xlsx`.",
        "solution": [
            "Set `EMAIL_KEY = False` in `src/0.setup/0_2population.py`.",
        ],
        "if_solved": "Keeps merge configuration clean with zero `survey check` warnings.",
    },
    "WARN: EMPTY_POP_COLUMNS": {
        "title": "No roster analysis columns selected (`POP_COLUMNS` is empty)",
        "current_handling": "Roster contains only the join key, adding zero `demo_*` grouping columns.",
        "if_ignored": "No roster-based demographic breakouts or `siggroup` charts will be generated.",
        "where_to_review": "`Column_Auto_Detect` sheet in `data/2.1_1_0pop_prep.xlsx`.",
        "solution": [
            "Keep `AUTO_DETECT_POP = True` or populate `POP_RENAME` and `POP_COLUMNS` in `src/0.setup/0_2population.py`.",
        ],
        "if_solved": "Merges selected demographic dimensions for breakouts and significance testing.",
    },
    "ERROR: MISSING_GROUP_COLUMN": {
        "title": "Column in `GROUP_COLUMNS` not found in cleaned survey",
        "current_handling": "Step 2.3 halted safely with closest column name suggestions.",
        "if_ignored": "Pipeline stops at Step 2.3.",
        "where_to_review": "Top `ERROR` rows in `data/2.3_0crosstab_gp_prep.xlsx` and `data/1.5clear_q.csv`.",
        "solution": [
            "Update `GROUP_COLUMNS` in `src/0.setup/0_2population.py` to match the cleaned Step 1.5 header shown in `suggestion`.",
        ],
        "if_solved": "Copies the survey item into a `demo_*` grouping dimension for cross-tabs.",
    },
    "ERROR: DUPLICATE_DEMO_COLUMN": {
        "title": "`GROUP_COLUMNS` collides with an existing roster `demo_` column",
        "current_handling": "Step 2.3 halted safely to avoid overwriting official institutional roster demographics.",
        "if_ignored": "Pipeline stops at Step 2.3.",
        "where_to_review": "Top `ERROR` row in `data/2.3_0crosstab_gp_prep.xlsx`.",
        "solution": [
            "Remove the duplicate column from `GROUP_COLUMNS` in `src/0.setup/0_2population.py` (keep the official roster `demo_*` column).",
        ],
        "if_solved": "Preserves a single authoritative demographic definition without duplicates.",
    },
    "SUGGEST: GROUP_COLUMN": {
        "title": "In-survey demographic / contextual grouping candidate detected",
        "current_handling": "Currently tabulated only as a standalone survey question; no `demo_*` breakouts or `siggroup` charts generated yet.",
        "if_ignored": "Pipeline runs normally; you simply omit subgroup breakouts by this dimension (e.g., First-Gen, Course Modality).",
        "where_to_review": "`data/2.3_0crosstab_gp_prep.xlsx` (candidate columns and subgroup counts).",
        "solution": [
            "Add desired columns to `GROUP_COLUMNS = [...]` (or set `GROUP_COLUMNS = 'auto'`) in `src/0.setup/0_2population.py`.",
            "If you want it ONLY as a grouping variable (not a standalone question chart), also add it to `SKIP_QUESTIONS = [...]`.",
        ],
        "if_solved": "Steps 3-8 automatically generate subgroup percentages, significance tests, and `output/siggroup/<group>/` charts.",
    },
    "INFO: COVERED_BY_ROSTER": {
        "title": "Self-reported survey demographic already covered by roster (auto-skipped)",
        "current_handling": "Skipped automatically to avoid creating a duplicate `demo_*` dimension alongside the official roster.",
        "if_ignored": "Recommended default (official roster is authoritative); add to `SKIP_QUESTIONS` only if you want to hide the self-report item.",
        "where_to_review": "`INFO: COVERED_BY_ROSTER` rows in `data/2.3_0crosstab_gp_prep.xlsx`.",
        "solution": [
            "Optional: add the column to `SKIP_QUESTIONS` in `src/0.setup/0_2population.py` to omit it from standalone question charts.",
        ],
        "if_solved": "Prevents redundant self-reported demographic charts in the main report.",
    },
    "INFO: CONSTANT_SKIP_CANDIDATE": {
        "title": "Constant single-value column detected",
        "current_handling": "Retained as a regular question (will render a 100% single-bar chart).",
        "if_ignored": "Harmless, but adds an uninformative 100% chart to your chartbook.",
        "where_to_review": "`INFO: CONSTANT_SKIP_CANDIDATE` rows in `data/2.3_0crosstab_gp_prep.xlsx`.",
        "solution": [
            "Add the column to `SKIP_QUESTIONS` in `src/0.setup/0_2population.py` if it does not need reporting.",
        ],
        "if_solved": "Keeps Tableau tables and chartbooks concise without constant-value charts.",
    },
    "INFO: TOO_SMALL_FOR_GROUP": {
        "title": "Candidate grouping column has fewer than 2 unmasked subgroups",
        "current_handling": "Skipped automatically as a grouping recommendation.",
        "if_ignored": "Expected safeguard; grouping would be suppressed by `MASK_N` anyway.",
        "where_to_review": "`data/2.3_0crosstab_gp_prep.xlsx`.",
        "solution": [
            "No action needed; if collapsing small categories is desired, configure `MUTATE_GROUP_RULES` in `step_options.py`.",
        ],
        "if_solved": "Collapsing categories can yield >= 2 valid subgroups for comparison.",
    },
    "ERROR: MISSING_ID_COL": {
        "title": "Unique respondent `ID` column missing in Stage 3",
        "current_handling": "Step 3.0_3 deduplication halted safely.",
        "if_ignored": "Cannot deduplicate respondents or compute item denominators; pipeline stops.",
        "where_to_review": "Top `ERROR` row in `data/3.0_0setup_prep.xlsx`.",
        "solution": [
            "Map `'ppid'` in `RENAME` (`src/0.setup/0_1.1kept_col.py`) or verify `ID` in `src/0.setup/0_0filepath.py`.",
        ],
        "if_solved": "Restores respondent-level deduplication and accurate Stage 3 denominators.",
    },
    "ERROR: NULL_ID_ROWS": {
        "title": "Blank/null values found in primary `ID` column",
        "current_handling": "Step 3.0_3 halted safely rather than collapsing multiple blank-ID rows into one respondent.",
        "if_ignored": "Pipeline stops at Step 3.0_3.",
        "where_to_review": "`data/3.0_0setup_prep.xlsx` and `data/1.1raw_selectcol.csv`.",
        "solution": [
            "Remove blank test rows or extra header rows from the raw export, or increase `MIN_ROW_VALUES` in `src/0.setup/0_1.1kept_col.py`.",
        ],
        "if_solved": "Every valid response carries a non-null unique ID for accurate counts.",
    },
    "ERROR: MISSING_MULTI_COL": {
        "title": "Column in `MULTI` does not match cleaned Step 1.5 headers",
        "current_handling": "Step 3.0_1 halted safely with closest header suggestions.",
        "if_ignored": "Pipeline stops at Step 3.0_1.",
        "where_to_review": "Top `ERROR: MISSING_MULTI_COL` rows in `data/3.0_0setup_prep.xlsx`.",
        "solution": [
            "Open `src/0.setup/0_3.0setup_questions.py` and update `MULTI` using the recommended column names in `suggestion`.",
        ],
        "if_solved": "Multi-select option columns group accurately with proper respondent denominators.",
    },
    "ERROR: EMPTY_MULTI_LIST": {
        "title": "Empty option list configured in `MULTI`",
        "current_handling": "Step 3.0_1 halted safely.",
        "if_ignored": "Pipeline stops at Step 3.0_1.",
        "where_to_review": "`data/3.0_0setup_prep.xlsx`.",
        "solution": [
            "Populate or remove the empty key in `MULTI` (`src/0.setup/0_3.0setup_questions.py`).",
        ],
        "if_solved": "Passes Stage 3 multi-select validation.",
    },
    "ERROR: DUPLICATE_MULTI_OPTION": {
        "title": "Same option column listed more than once in `MULTI`",
        "current_handling": "Step 3.0_1 halted safely.",
        "if_ignored": "Pipeline stops at Step 3.0_1.",
        "where_to_review": "`data/3.0_0setup_prep.xlsx`.",
        "solution": [
            "Ensure each option column appears in only one `MULTI` group in `src/0.setup/0_3.0setup_questions.py`.",
        ],
        "if_solved": "Prevents double-counting the same option across groups.",
    },
    "ERROR: OVERLAP_MULTI_NUMERIC": {
        "title": "Column appears in both `MULTI` and `NUMERIC`",
        "current_handling": "Step 3.0_1 halted safely.",
        "if_ignored": "Pipeline stops at Step 3.0_1.",
        "where_to_review": "`data/3.0_0setup_prep.xlsx`.",
        "solution": [
            "Keep the column in either `MULTI` or `NUMERIC` (not both) in `src/0.setup/0_3.0setup_questions.py`.",
        ],
        "if_solved": "Routes the column unambiguously to multi-select percentages or numeric summaries.",
    },
    "ERROR: MISSING_NUMERIC_COL": {
        "title": "Column listed in `NUMERIC` not found after Step 1.5",
        "current_handling": "Step 3.0_1 halted safely with closest header suggestions.",
        "if_ignored": "Pipeline stops at Step 3.0_1.",
        "where_to_review": "`data/3.0_0setup_prep.xlsx`.",
        "solution": [
            "Update `NUMERIC` in `src/0.setup/0_3.0setup_questions.py` following the `suggestion` column.",
        ],
        "if_solved": "Computes mean and median summaries for continuous numeric items.",
    },
    "ERROR: NON_NUMERIC_VALUES": {
        "title": "Non-numeric text found in a `NUMERIC` column",
        "current_handling": "Step 3.2_5 numeric aggregation will fail on non-numeric strings.",
        "if_ignored": "Pipeline stops at Step 3.2_5.",
        "where_to_review": "`data/3.0_0setup_prep.xlsx` (lists sample invalid text values).",
        "solution": [
            "Clean text tokens in `RECODE_BY_QUESTION` (`src/0.setup/0_1.3recode_options.py`), or remove the column from `NUMERIC` to treat it as categorical.",
        ],
        "if_solved": "Ensures clean numeric parsing for accurate means and medians.",
    },
    "WARN: DUPLICATE_ID_ROWS": {
        "title": "Duplicate submissions detected for the same respondent ID",
        "current_handling": "Step 3.0_3 automatically deduplicates using `DEDUP_KEEP` (default `'last'`).",
        "if_ignored": "Keeping the latest submission is standard practice; no action required unless you prefer the first response.",
        "where_to_review": "`data/3.0_0setup_prep.xlsx` (shows duplicate row count).",
        "solution": [
            "To keep the first submission instead, set `DEDUP_KEEP = 'first'` in `src/0.setup/0_3.0setup_questions.py`.",
        ],
        "if_solved": "Aligns deduplication policy with your survey protocol.",
    },
    "ERROR: MULTIPLE_AUTO_HISTORY_FILES": {
        "title": "Multiple candidate history files found in `data/`",
        "current_handling": "Step 4.1_1 refused to guess and halted safely.",
        "if_ignored": "Pipeline stops at Step 4.1_1.",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx`.",
        "solution": [
            "Set `HISTORY_FILE` to an explicit filename (or `None` to skip) in `src/0.setup/0_4history.py`.",
        ],
        "if_solved": "Locks onto the single intended prior-year summary file.",
    },
    "ERROR: DUPLICATE_HISTORY_COLUMNS": {
        "title": "Duplicate column headers in history file",
        "current_handling": "Step 4.1_1 halted safely.",
        "if_ignored": "Cannot parse historical table; pipeline stops.",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx`.",
        "solution": [
            "Remove or rename duplicate column headers in the source history file and re-run `survey run --through 4`.",
        ],
        "if_solved": "Loads historical summary cleanly into Stage 4 alignment.",
    },
    "ERROR: INVALID_HISTORY_LAYOUT": {
        "title": "Unrecognized history table layout (`long` / `item` / `wide`)",
        "current_handling": "Step 4.1_1 halted safely.",
        "if_ignored": "Pipeline stops at Step 4.1_1.",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx`.",
        "solution": [
            "Verify the history file matches `long`, `item`, or `wide` format (easiest: copy last year's `data/4.3merged.csv` as `data/history_2025.csv`).",
        ],
        "if_solved": "Standardizes prior-year data into long format for trend comparisons.",
    },
    "ERROR: MISSING_HISTORY_COLUMNS": {
        "title": "Required columns missing from history file",
        "current_handling": "Step 4.1_1 halted safely.",
        "if_ignored": "Pipeline stops at Step 4.1_1.",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx`.",
        "solution": [
            "Add the missing required columns or replace with last year's `data/4.3merged.csv`.",
        ],
        "if_solved": "History file loads cleanly into QA matching.",
    },
    "ERROR: NON_NUMERIC_HISTORY_PERCENT": {
        "title": "Non-numeric values found in historical percent column",
        "current_handling": "Step 4.1_1 will halt when parsing percentages.",
        "if_ignored": "Pipeline stops at Step 4.1_1.",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx` (lists sample offending rows).",
        "solution": [
            "Clear text markers (`'N/A'`, `'masked'`, `'-'`) to blank cells and store rates as `0-1` decimals or `'56%'` strings.",
        ],
        "if_solved": "Parses historical percentages cleanly for trend charts.",
    },
    "ERROR: DUPLICATE_HISTORY_SOURCE_ROWS": {
        "title": "Duplicate `(year, history_qa)` rows in source history file",
        "current_handling": "Step 4.1_1 halted safely (common cause: passing demographic-expanded `4.4` or `7.1tableau.xlsx` instead of an overall summary).",
        "if_ignored": "Pipeline stops at Step 4.1_1.",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx` (shows duplicate samples).",
        "solution": [
            "Use an overall-by-year summary file (such as prior `data/4.3merged.csv`) or deduplicate the source file first.",
        ],
        "if_solved": "Guarantees one unique historical value per item-answer-year.",
    },
    "ERROR: INVALID_YEAR_FILTER": {
        "title": "Invalid `HISTORY_RECENT_YEARS` setting",
        "current_handling": "Step 4.1_1 halted safely.",
        "if_ignored": "Pipeline stops at Step 4.1_1.",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx`.",
        "solution": [
            "Set `HISTORY_RECENT_YEARS` in `src/0.setup/0_4history.py` to a positive integer (default `5`) or `None`.",
        ],
        "if_solved": "Applies the desired historical year window cleanly.",
    },
    "WARN: PERCENT_OUTSIDE_0_1": {
        "title": "Historical values outside `[0, 1]` range detected",
        "current_handling": "Step 4.1_1 warns first; if the item is not numeric (`num_sum`), Step 4.2 will halt.",
        "if_ignored": "Bare percentage numbers like `56` (instead of `0.56` or `'56%'`) will halt Step 4.2; numeric item means pass normally.",
        "where_to_review": "`WARN: PERCENT_OUTSIDE_0_1` row in `data/4.1_1_0history_prep.xlsx`.",
        "solution": [
            "If values are percentages, divide by 100 (`0.56`) or append `%` (`'56%'`) and re-run.",
        ],
        "if_solved": "Prevents 100x scaling errors and passes Step 4.2 validation.",
    },
    "WARN: CURRENT_YEAR_IN_HISTORY": {
        "title": "History file already contains current survey `YEAR`",
        "current_handling": "Step 4.1 warns; Step 4.3 will halt with a duplicate-year collision when merging current and prior years.",
        "if_ignored": "Step 4.3 will fail.",
        "where_to_review": "`history_year_overlap` row in `data/4.1_1_0history_prep.xlsx`.",
        "solution": [
            "Verify `YEAR` in `src/0.setup/0_0filepath.py` is updated to the current year, or add the overlapping year to `HISTORY_EXCLUDE_YEARS` in `0_4history.py`.",
        ],
        "if_solved": "Eliminates year collisions so multi-year trend merges succeed.",
    },
    "WARN: EMPTY_AFTER_YEAR_FILTER": {
        "title": "No historical rows remain after year filtering",
        "current_handling": "Keeps 0 historical rows; `output/year/` will contain only the current year.",
        "if_ignored": "Pipeline finishes, but multi-year trend charts will show only a single bar for this year.",
        "where_to_review": "`data/4.1_1_0history_prep.xlsx` (lists available source years).",
        "solution": [
            "Increase `HISTORY_RECENT_YEARS` (or set `None` to include all years) in `src/0.setup/0_4history.py`.",
        ],
        "if_solved": "Restores multi-year trend lines in charts and Tableau.",
    },
    "ERROR: RECODE_MISMATCH_WITH_HISTORY": {
        "title": "Current-year missed recode conflicts with prior-year binary label",
        "current_handling": "Step 4.2 paused safely and generated `data/4.1_2ai_recode_prompt.txt`.",
        "if_ignored": "Cannot complete Stage 4 historical merge.",
        "where_to_review": "Top `ERROR: RECODE_MISMATCH_WITH_HISTORY` rows in `data/4.1_2map_fullqa.xlsx`.",
        "solution": [
            "Upload `data/4.1_2ai_recode_prompt.txt` to an AI assistant and drop `recode_patch.xlsx` into `data/` (auto-detected by `RECODE_MAP_FILE = 'auto'`, no config edit needed), then re-run `survey run --through 4`.",
        ],
        "if_solved": "Aligns current and historical scales automatically without manual multi-row mapping.",
    },
    "ERROR: UNMATCHED_HISTORY_QA": {
        "title": "Unmatched historical question-answer keys (reworded or retired)",
        "current_handling": "Step 4.2 paused safely and generated `data/4.1_2qa_map_template.xlsx` and `data/4.1_2ai_match_prompt.txt`.",
        "if_ignored": "Pipeline pauses at Step 4.2 until every unmatched historical item is mapped or explicitly excluded.",
        "where_to_review": "`data/4.1_2map_fullqa.xlsx` and `data/4.1_2qa_map_template.xlsx`.",
        "solution": [
            "Edit `data/4.1_2qa_map_template.xlsx` (leave retired items blank) or upload `data/4.1_2ai_match_prompt.txt` to AI and drop `qa_map.xlsx` directly into `data/` (auto-detected by default `QA_MAP_FILE = 'auto'`, no config edit needed), then re-run `survey run --through 4`.",
        ],
        "if_solved": "Links reworded items across years and cleanly excludes retired items.",
    },
    "ERROR: DUPLICATE_TARGET_SAME_YEAR": {
        "title": "Same-year many-to-one historical mapping collision",
        "current_handling": "Step 4.2 halted safely to prevent duplicate points or invalid aggregation within the same year.",
        "if_ignored": "Pipeline stops at Step 4.2.",
        "where_to_review": "Top `ERROR: DUPLICATE_TARGET_SAME_YEAR` rows in `data/4.1_2map_fullqa.xlsx`.",
        "solution": [
            "Keep only one 1-to-1 match in `qa_map.xlsx` and leave extra/retired rows blank (or aggregate mutually exclusive options with identical denominators in the source history file first).",
        ],
        "if_solved": "Maintains strict 1-to-1 annual trend alignment.",
    },
    "ERROR: INVALID_MAPPED_CURRENT_QA": {
        "title": "`QA_MAP_FILE` points to a non-existent current-year QA string",
        "current_handling": "Step 4.2 halted safely.",
        "if_ignored": "Pipeline stops at Step 4.2.",
        "where_to_review": "`data/4.1_2map_fullqa.xlsx` and `data/4.0current.xlsx`.",
        "solution": [
            "Fix the spelling in `qa_map.xlsx` to match `data/4.0current.xlsx` verbatim (or leave blank to exclude), following `suggestion`.",
        ],
        "if_solved": "All explicit mappings resolve cleanly for historical merging.",
    },
    "WARN: UNMATCHED_": {
        "title": "Unmatched group name in Stage 7 comparison config",
        "current_handling": "Unmatched names are ignored; tests run only on matched groups.",
        "if_ignored": "The intended group shows `Not tested` / `Not compared` in `7.1tableau.xlsx` and will not appear in `output/siggroup/`.",
        "where_to_review": "Top `WARN` rows and available `group_sec` list in `data/7.1_0group_compare_prep.xlsx`.",
        "solution": [
            "Open `src/0.setup/0_7tableau.py`, fix the group spelling (or set `'auto'`), and re-run `survey run --through 7`.",
        ],
        "if_solved": "Runs chi-square/Fisher tests on all target groups and populates `output/siggroup/report_for_siggroup.docx`.",
    },
    "INFO: INSUFFICIENT_UNMASKED_SUBGROUPS": {
        "title": "Fewer than 2 unmasked subgroups remain after `MASK_N`",
        "current_handling": "Skipped significance testing per privacy/sample-size rules (`Not tested` / `Not compared`).",
        "if_ignored": "Expected privacy protection; no intervention required.",
        "where_to_review": "`data/7.1_0group_compare_prep.xlsx` (unmasked vs. masked subgroup counts).",
        "solution": [
            "No action needed; optionally collapse tiny subgroups via `POP_VALUES` in `src/0.setup/0_2population.py`.",
        ],
        "if_solved": "Enables group testing if collapsed categories yield >= 2 subgroups meeting `MASK_N`.",
    },
    "INFO: NOT_IN_TEST_OR_PRACTICAL": {
        "title": "Group excluded from statistical and practical testing",
        "current_handling": "Percentages are still exported, but p-values, pp gaps, and `siggroup` selection are skipped.",
        "if_ignored": "Expected for non-mutually-exclusive groups; if omitted by mistake, significance flags will be missing.",
        "where_to_review": "`data/7.1_0group_compare_prep.xlsx`.",
        "solution": [
            "Add the group to `TEST_GROUPS` / `PRACTICAL_GROUPS` (or set `'auto'`) in `src/0.setup/0_7tableau.py`.",
        ],
        "if_solved": "Includes the group in significance testing and `output/siggroup/` screening.",
    },
}


def _match_playbook(flag: str, filename: str = "") -> dict:
    """Match a diagnostic flag against `ISSUE_PLAYBOOK` by exact key or prefix."""
    f = str(flag or "").strip()
    if f in ISSUE_PLAYBOOK:
        return ISSUE_PLAYBOOK[f]
    for prefix, entry in ISSUE_PLAYBOOK.items():
        if f.startswith(prefix):
            return entry
    is_err = f.startswith("ERROR:")
    return {
        "title": f or f"Review item in {filename}",
        "current_handling": "Pipeline halted safely after writing diagnostics." if is_err else "Pipeline continued using safe default behavior.",
        "if_ignored": "Must be resolved before downstream stages can run." if is_err else "Pipeline finishes, but affected items or groups may deviate from your intended definition.",
        "where_to_review": f"Top `{f}` rows in `data/{filename}`.",
        "solution": ["Open the diagnostic workbook and follow the `suggestion` column step by step, then re-run."],
        "if_solved": "Resolves the flag and ensures accurate denominators, groupings, and charts.",
    }


def annotate_prep_impacts(df: pd.DataFrame, filename: str = "") -> pd.DataFrame:
    """Append `impact_if_ignored` and `impact_if_fixed` columns to any diagnostic prep DataFrame."""
    if df is None or "flag" not in df.columns:
        return df
    out = df.copy()
    saved_attrs = dict(getattr(df, "attrs", {}))
    if out.empty:
        out["impact_if_ignored"] = pd.Series(dtype="object")
        out["impact_if_fixed"] = pd.Series(dtype="object")
        out.attrs = saved_attrs
        return out

    ignored_list = []
    fixed_list = []
    for raw_flag in out["flag"]:
        f = "" if pd.isna(raw_flag) else str(raw_flag).strip()
        if not f or f.startswith("OK"):
            ignored_list.append("")
            fixed_list.append("")
            continue
        first_flag = f.split(";", 1)[0].strip()
        pb = _match_playbook(first_flag, filename)
        ignored_list.append(pb["if_ignored"])
        fixed_list.append(pb["if_solved"])

    out["impact_if_ignored"] = ignored_list
    out["impact_if_fixed"] = fixed_list
    out.attrs = saved_attrs
    return out


def add_run_note(p, stage: str, title: str, detail: str, review_file: str | None = None, edit_where: str | None = None, severity: str = "info") -> None:
    """Append a structured auto-detection or review note to the Project instance."""
    notes = getattr(p, "run_notes", None)
    if not isinstance(notes, list):
        return
    notes.append({
        "stage": str(stage),
        "title": str(title),
        "detail": str(detail),
        "review_file": str(review_file) if review_file else "",
        "edit_where": str(edit_where) if edit_where else "",
        "severity": str(severity),
    })


def _safe_read_prep_sheet(path: Path, sheet):
    try:
        return pd.read_excel(path, sheet_name=sheet)
    except Exception:
        try:
            return pd.read_excel(path, sheet_name=0)
        except Exception:
            return None


def scan_prep_diagnostics(project_dir: Path, max_stage: int | None = None) -> list[dict]:
    """Scan all generated `data/*_prep.xlsx` diagnostic workbooks for a project."""
    data_dir = Path(project_dir) / "data"
    if not data_dir.is_dir():
        return []

    results: list[dict] = []
    for meta in PREP_REGISTRY:
        if max_stage is not None and meta["stage"] > max_stage:
            continue
        path = data_dir / meta["filename"]
        if not path.is_file():
            continue
        df = _safe_read_prep_sheet(path, meta["sheet"])
        if df is None or "flag" not in df.columns:
            continue

        flags = df["flag"].fillna("").astype(str).str.strip()
        n_err = int(flags.str.startswith("ERROR:").sum())
        n_warn = int(flags.str.startswith("WARN:").sum())
        n_suggest = int(flags.str.startswith("SUGGEST:").sum())
        n_info = int(flags.str.startswith("INFO:").sum())

        unmapped_majors_n = 0
        auto_appended_majors_n = 0
        unmapped_majors_preview: list[str] = []
        if meta["filename"] == "2.1_1_0pop_prep.xlsx":
            um_df = _safe_read_prep_sheet(path, "Unmapped_Majors")
            if um_df is not None and not um_df.empty:
                unmapped_majors_n = int(len(um_df))
                if "auto_appended" in um_df.columns:
                    auto_appended_majors_n = int(um_df["auto_appended"].fillna(False).astype(bool).sum())
                for _, r in um_df.head(5).iterrows():
                    curr_v = str(r.iloc[0])
                    guess_v = str(r.iloc[1]) if len(r) > 1 else ""
                    pg_v = str(r["guessed_program_group"]).strip() if "guessed_program_group" in um_df.columns and pd.notna(r.get("guessed_program_group")) else ""
                    cnt_v = f"n={int(r['student_count'])}" if "student_count" in um_df.columns and pd.notna(r.get("student_count")) else ""
                    app_v = "auto-appended" if ("auto_appended" in um_df.columns and bool(r.get("auto_appended"))) else ""
                    target_v = f"`{guess_v}` / `{pg_v}`" if (pg_v and pg_v != guess_v) else f"`{guess_v}`"
                    meta_bits = ", ".join(x for x in (cnt_v, app_v) if x)
                    unmapped_majors_preview.append(f"`{curr_v}` → {target_v}" + (f" ({meta_bits})" if meta_bits else ""))

        findings: list[dict] = []
        for prefix in ("ERROR:", "WARN:", "SUGGEST:", "INFO: MAJOR_MAP_NEEDS_REVIEW"):
            sub = df.loc[flags.str.startswith(prefix)]
            for _, row in sub.iterrows():
                f_str = str(row.get("flag", "")).strip()
                s_str = str(row.get("suggestion", "")).strip() if "suggestion" in sub.columns and pd.notna(row.get("suggestion")) else ""
                m_str = ""
                for col_cand in ("metric_value", "column", "target", "raw_column", "group_sec", "history_qa"):
                    if col_cand in sub.columns and pd.notna(row.get(col_cand)):
                        val = str(row.get(col_cand)).strip()
                        if val:
                            m_str = val
                            break
                findings.append({"flag": f_str, "detail": m_str, "suggestion": s_str})

        top_flag = findings[0]["flag"] if findings else ""
        top_suggestion = findings[0]["suggestion"] if findings else ""

        suggested_group_cols: list[str] = []
        if meta["filename"] == "2.3_0crosstab_gp_prep.xlsx" and "column" in df.columns:
            suggested_group_cols = df.loc[flags.str.startswith("SUGGEST:"), "column"].astype(str).tolist()

        results.append({
            "filename": meta["filename"],
            "rel_path": f"data/{meta['filename']}",
            "stage": meta["stage"],
            "label": meta["label"],
            "edit_where": meta["edit_where"],
            "n_err": n_err,
            "n_warn": n_warn,
            "n_suggest": n_suggest,
            "n_info": n_info,
            "unmapped_majors_n": unmapped_majors_n,
            "auto_appended_majors_n": auto_appended_majors_n,
            "needs_review_majors_n": int(flags.eq("INFO: MAJOR_MAP_NEEDS_REVIEW").sum()),
            "unmapped_majors_preview": unmapped_majors_preview,
            "suggested_group_cols": suggested_group_cols,
            "findings": findings,
            "top_flag": top_flag,
            "top_suggestion": top_suggestion,
            "needs_attention": bool(n_err or n_warn or n_suggest or unmapped_majors_n or flags.eq("INFO: MAJOR_MAP_NEEDS_REVIEW").any()),
        })
    return results


def _collect_key_outputs(project_dir: Path) -> list[str]:
    out_dir = Path(project_dir) / "output"
    if not out_dir.is_dir():
        return []
    found = []
    for rel in (
        "7.1tableau.xlsx",
        "7.2group_effects.xlsx",
        "siggroup/report_for_siggroup.docx",
        "overall/report_for_overall.docx",
        "year/report_for_year.docx",
        "9.0_report_draft.ipynb",
        "12_student_regression_ready.xlsx",
    ):
        if (out_dir / rel).is_file():
            found.append(f"output/{rel}")
    forest_dir = out_dir / "siggroup" / "_forest"
    if forest_dir.is_dir():
        f_pngs = [p for p in forest_dir.glob("*.png") if not p.name.startswith("._")]
        if f_pngs:
            found.append(f"output/siggroup/_forest/ ({len(f_pngs)} forest plot(s))")
    return found


def _recommend_next_step(through: int, only_reg_prep: bool, prep_items: list[dict], project_dir: Path) -> list[str]:
    has_err = any(item["n_err"] > 0 for item in prep_items)
    if has_err:
        err_files = ", ".join(item["rel_path"] for item in prep_items if item["n_err"] > 0)
        return [
            f"Preview `{EXECUTION_LOG_REL}` (`Cmd+Shift+V`) and resolve top `ERROR` rows in `{err_files}`.",
            f"Re-run: `survey run --through {through}`",
        ]

    tips = [f"Open `{EXECUTION_LOG_REL}` in Markdown Preview (VS Code: `Cmd+Shift+V` / `Ctrl+Shift+V`) to review flagged items."]
    if only_reg_prep or through >= 12:
        tips.append("Review `output/12_student_regression_ready.xlsx` and `output/12_reg_prep_guide.txt` before modeling.")
    elif through == 1:
        tips.append("Run `survey run --through 3` (roster merge, major lookup & current-year stats)")
    elif through in (2, 3):
        tips.append("Run `survey run --through 4` (with history) or `survey run --through 7` (without history)")
    elif through == 4:
        tips.append("Run `survey run --through 7` (Tableau export) or `survey run --through 8` (charts & `report_for_siggroup.docx`)")
    elif through in (5, 6, 7):
        tips.append("Run `survey run --through 8` (charts, `report_for_siggroup.docx` & draft report) or `survey reg-prep`")
    elif through == 8:
        tips.append("Review `output/siggroup/report_for_siggroup.docx` & `output/9.0_report_draft.ipynb`, then proceed to Stage 9-10 or `survey reg-prep`")
    else:
        tips.append("Run `survey status` to inspect overall project progress.")
    return tips


def _md_escape(text: str) -> str:
    return str(text or "").replace("|", "\|").replace("\n", " ")


def _extract_active_methodology_snapshot(p) -> dict:
    """Capture active IR statistical, sorting, and data-governance settings for auditability in execution_log.md."""
    if p is None:
        return {}
    keys = (
        ("MASK_N", "Tableau privacy mask threshold"),
        ("WILSON_UNSTABLE_PP", "Wilson 95% CI instability width (pp)"),
        ("USE_FISHER_FALLBACK", "Auto Fisher exact fallback when expected < 5"),
        ("SIGGROUP_SOURCE", "Subgroup chart source scope"),
        ("SIGGROUP_BLOCK_DEMO_CROSS", "Block demo-by-demo mirror pairs"),
        ("SIGGROUP_RULE", "Siggroup breakdown inclusion rule"),
        ("SIGGROUP_ALPHA", "Significance alpha threshold"),
        ("SIGGROUP_USE_FDR", "Use Benjamini-Hochberg FDR q < alpha"),
        ("SIGGROUP_MIN_SUBGROUP_N", "Min subgroup n for siggroup & forest stability"),
        ("FOREST_EFFECT_METRIC", "Forest plot effect metric"),
        ("FOREST_ADJUST_COVARIATES", "Covariate-adjusted G-computation"),
        ("SHOW_COUNT_ON_BAR", "Show (count/total_n) on differing-n bars"),
        ("STACKED_FULL_SORT_MODE", "Full ~100% stacked chart sort rule"),
        ("STRICT_INSTITUTIONAL_SCHOOLS", "Constrain major guesses to institutional schools"),
        ("AUTO_APPEND_MAJOR_MAP", "Append-only auto-growth to local_overrides/major_to_school.xlsx"),
        ("INCLUDE_PROGRAM_GROUP", "Build two-tier demo_program_group"),
        ("PROGRAM_GROUP_MIN_N", "Small-cell rollup threshold for program_group"),
        ("QA_MAP_FILE", "Stage 4 QA map setting"),
        ("RECODE_MAP_FILE", "Stage 1.3 recode patch map setting"),
    )
    snap = {}
    for k, desc in keys:
        if hasattr(p, k):
            snap[k] = (getattr(p, k), desc)
    return snap


def write_execution_log(
    project_dir: Path,
    through: int,
    only_reg_prep: bool,
    total_steps: int,
    elapsed_s: float,
    notes: list[dict],
    prep_items: list[dict],
    failed_step: str | None = None,
    error_msg: str | None = None,
    active_config: dict | None = None,
) -> Path:
    """Generate a layered, collapsible English Markdown log at `output/execution_log.md` (overwritten each run)."""
    log_path = Path(project_dir) / EXECUTION_LOG_REL
    log_path.parent.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    scope_label = "Step 12 (`--only-reg-prep`)" if only_reg_prep else f"Step 1–{through}"
    status_badge = f"❌ Halted at `{failed_step}`" if failed_step else "✅ Completed"

    total_err = sum(x["n_err"] for x in prep_items)
    total_warn = sum(x["n_warn"] for x in prep_items)
    total_unmapped = sum(x["unmapped_majors_n"] for x in prep_items)
    total_sugg = sum(x["n_suggest"] for x in prep_items)
    health_parts = []
    if total_err:
        health_parts.append(f"❌ **{total_err} ERROR**")
    if total_warn:
        health_parts.append(f"⚠️ **{total_warn} WARN**")
    if total_unmapped:
        health_parts.append(f"⚠️ **{total_unmapped} Unmapped Majors**")
    if total_sugg:
        health_parts.append(f"💡 **{total_sugg} SUGGEST**")
    health_str = " · ".join(health_parts) if health_parts else "✅ **0 ERROR / 0 WARN / 0 SUGGEST**"

    outputs = _collect_key_outputs(project_dir)
    out_str = " · ".join(f"`{o}`" for o in outputs) if outputs else "Intermediate & diagnostic tables under `data/` only"

    lines: list[str] = [
        f"# Execution Log — `{Path(project_dir).name}`",
        "",
        "> **How to read this log (use Markdown Preview, not raw text):**",
        "> - **VS Code / Cursor:** Press **`Cmd + Shift + V`** (Windows/Linux: **`Ctrl + Shift + V`**) or click the preview icon to expand/collapse cards interactively.",
        "> - **GitHub / Typora / Obsidian:** Renders collapsible blocks automatically.",
        "> - *Automatically overwritten on every `survey run`; click `▶` below to inspect details on demand.*",
        "",
        "### At a Glance",
        "",
        f"- **Status:** {status_badge} ({scope_label} · `{total_steps}` steps · `{elapsed_s:.2f}s` · `{ts}`)",
        f"- **Health:** {health_str}",
        f"- **Key Outputs:** {out_str}",
        "",
    ]

    if failed_step:
        lines.extend([
            f"> **❌ Pipeline halted at `{failed_step}`:** `{error_msg or 'see terminal traceback'}`",
            "",
        ])

    attn_items = [x for x in prep_items if x["needs_attention"]]
    lines.extend([
        "---",
        "",
        "## 1. Priority Review (Actionable Items Only)",
        "",
    ])

    if not attn_items:
        lines.extend(["- ✅ All diagnostic workbooks passed (**0 ERROR / 0 WARN / 0 SUGGEST**). No action required.", ""])
    else:
        card_idx = 0
        for item in attn_items:
            grouped_by_flag: dict[str, list[dict]] = {}
            for f in item["findings"]:
                grouped_by_flag.setdefault(f["flag"], []).append(f)
            if not grouped_by_flag and item["unmapped_majors_n"] > 0:
                grouped_by_flag["WARN: UNMAPPED_MAJORS"] = [{
                    "flag": "WARN: UNMAPPED_MAJORS",
                    "detail": f"{item['unmapped_majors_n']} unmapped majors",
                    "suggestion": "",
                }]

            for flag_key, entries in grouped_by_flag.items():
                card_idx += 1
                pb = _match_playbook(flag_key, item["filename"])
                icon = "❌" if flag_key.startswith("ERROR:") else ("⚠️" if flag_key.startswith("WARN:") else "💡")
                cnt_tag = f" ({len(entries)} items)" if len(entries) > 1 else ""
                if flag_key == "WARN: UNMAPPED_MAJORS" and item["unmapped_majors_n"]:
                    cnt_tag = f" ({item['unmapped_majors_n']} majors)"

                lines.append(
                    f"- {icon} **1.{card_idx} {pb['title']}{cnt_tag}** — Review `{item['rel_path']}` · Edit `{item['edit_where']}`"
                )
                lines.append("")

                sample_details = [e["detail"] for e in entries[:4] if e.get("detail")]
                detail_str = " · ".join(f"`{d}`" for d in sample_details) if sample_details else f"`{flag_key}`"
                if flag_key == "WARN: UNMAPPED_MAJORS" and item.get("unmapped_majors_preview"):
                    detail_str = " · ".join(item["unmapped_majors_preview"])

                sol_steps = pb["solution"] if isinstance(pb["solution"], (list, tuple)) else [str(pb["solution"])]

                lines.extend([
                    "<details>",
                    f"<summary>Expand details: handling, review location &amp; recommended fix (<code>{flag_key}</code>)</summary>",
                    "",
                    f"- **Detected items:** {detail_str}",
                    f"- **Current handling:** {pb['current_handling']}",
                    f"- **Where to review:** {pb['where_to_review']}",
                    "- **Recommended fix:**",
                ])
                for step_txt in sol_steps:
                    lines.append(f"  - {step_txt}")
                raw_sugg = entries[0].get("suggestion", "")
                if raw_sugg:
                    lines.append(f"- **Exact row hint:** `{raw_sugg}`")

                if item["filename"] == "2.3_0crosstab_gp_prep.xlsx" and item.get("suggested_group_cols"):
                    s_cols = item["suggested_group_cols"]
                    lines.extend([
                        "",
                        "```python",
                        "# Copy into src/0.setup/0_2population.py:",
                        f"GROUP_COLUMNS = {s_cols!r}",
                        f"# To use ONLY as a grouping variable (not a standalone question), also add: SKIP_QUESTIONS = {s_cols!r}",
                        '# Or set GROUP_COLUMNS = "auto" to auto-enable high-confidence in-survey demographic items',
                        "```",
                    ])

                lines.extend([
                    "",
                    "<details>",
                    "<summary>Impact comparison: if left as-is vs. if fixed</summary>",
                    "",
                    f"- **If left as-is:** {pb['if_ignored']}",
                    f"- **Impact if fixed:** {pb['if_solved']}",
                    "",
                    "</details>",
                    "",
                    "</details>",
                    "",
                ])

    lines.extend([
        "---",
        "",
        "## 2. What Ran &amp; Auto-Detection Audit",
        "",
    ])
    if notes:
        for n in notes:
            icon = "⚠️" if n.get("severity") == "warn" else ("💡" if n.get("severity") == "suggest" else "✅")
            lines.append(f"- {icon} **Step {n.get('stage', '')} · {n.get('title', '')}:** {n.get('detail', '')}")
        lines.extend([
            "",
            "<details>",
            f"<summary>Expand full auto-detection audit table ({len(notes)} items — with review &amp; override paths)</summary>",
            "",
            "| Stage | Auto-Detected Item | Result | Review File | Override Location |",
            "|---|---|---|---|---|",
        ])
        for n in notes:
            rev = f"`{n['review_file']}`" if n.get("review_file") else "—"
            ed = f"`{n['edit_where']}`" if n.get("edit_where") else "—"
            lines.append(
                f"| Step {n.get('stage', '')} | **{_md_escape(n.get('title', ''))}** | {_md_escape(n.get('detail', ''))} | {_md_escape(rev)} | {_md_escape(ed)} |"
            )
        lines.extend(["", "</details>"])
    else:
        lines.append(f"- Completed all scheduled steps in {scope_label}.")

    lines.extend([
        "",
        "---",
        "",
        "## 3. Diagnostic Workbooks Index (`data/*_prep.xlsx`)",
        "",
        "> Every diagnostic workbook includes `flag`, `suggestion`, `impact_if_ignored`, and `impact_if_fixed` columns.",
        "",
    ])
    ok_items = [x for x in prep_items if not x["needs_attention"]]
    if attn_items:
        lines.extend([
            "| Diagnostic Workbook | Status | Edit Location |",
            "|---|---|---|",
        ])
        for item in attn_items:
            parts = []
            if item["n_err"]:
                parts.append(f"❌ {item['n_err']} ERROR")
            if item["n_warn"]:
                parts.append(f"⚠️ {item['n_warn']} WARN")
            if item["unmapped_majors_n"]:
                parts.append(f"⚠️ {item['unmapped_majors_n']} Unmapped Majors")
            if item["n_suggest"]:
                parts.append(f"💡 {item['n_suggest']} SUGGEST")
            if item.get("needs_review_majors_n"):
                parts.append("🔍 Needs Review in major_to_school.xlsx")
            lines.append(f"| `{item['rel_path']}` | {' / '.join(parts)} | `{_md_escape(item['edit_where'])}` |")
        lines.append("")

    if ok_items:
        lines.extend([
            "<details>",
            f"<summary>Show {len(ok_items)} passed diagnostic workbook(s) (0 ERROR / 0 WARN)</summary>",
            "",
        ])
        for item in ok_items:
            lines.append(f"- ✅ `{item['rel_path']}` — {item['label']}")
        lines.extend(["", "</details>"])
    elif not attn_items:
        lines.append("- (No diagnostic workbooks generated yet)")

    if active_config:
        lines.extend([
            "",
            "<details>",
            f"<summary>Active IR Methodology &amp; Guardrails Snapshot ({len(active_config)} settings)</summary>",
            "",
            "| Parameter | Active Value | Purpose |",
            "|---|---|---|",
        ])
        for k, (val, desc) in active_config.items():
            lines.append(f"| `{k}` | `{_md_escape(repr(val))}` | {_md_escape(desc)} |")
        lines.extend(["", "</details>"])

    lines.extend([
        "",
        "---",
        "",
        "## 4. Next Steps",
        "",
    ])
    for idx, tip in enumerate(_recommend_next_step(through, only_reg_prep, prep_items, project_dir), 1):
        lines.append(f"{idx}. {tip}")
    lines.append("")

    log_path.write_text("\n".join(lines), encoding="utf-8")
    return log_path


def save_last_run_audit(
    project_dir: Path,
    through: int,
    only_reg_prep: bool,
    total_steps: int,
    elapsed_s: float,
    notes: list[dict],
    failed_step: str | None = None,
    error_msg: str | None = None,
) -> Path:
    out_path = Path(project_dir) / "data" / "0_last_run_audit.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "through": int(through),
        "only_reg_prep": bool(only_reg_prep),
        "total_steps": int(total_steps),
        "elapsed_s": round(float(elapsed_s), 2),
        "status": "failed" if failed_step else "completed",
        "failed_step": failed_step or "",
        "error_msg": error_msg or "",
        "execution_log": EXECUTION_LOG_REL,
        "notes": list(notes or []),
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path


def load_last_run_audit(project_dir: Path) -> dict | None:
    path = Path(project_dir) / "data" / "0_last_run_audit.json"
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _build_high_level_done_line(through: int, only_reg_prep: bool, project_dir: Path) -> str:
    if only_reg_prep:
        return "Step 12 Student Regression Encoding, PCA/Reliability & Feature Export"
    parts = []
    if through >= 1:
        parts.append("Step 1 Clean/Recode")
    if through >= 2:
        parts.append("Step 2 Roster Match")
    if through >= 3:
        parts.append("Step 3 Current Stats")
    if through >= 4:
        parts.append("Step 4 History Align")
    if through >= 7:
        parts.append("Step 5-7 Order/Tests/Tableau")
    if through >= 8 and (Path(project_dir) / "output" / "9.0_report_draft.ipynb").is_file():
        parts.append("Step 8 Charts/Siggroup/Draft Report")
    return " -> ".join(parts)


def print_post_run_summary(
    project_dir: Path,
    p,
    through: int,
    only_reg_prep: bool,
    total_steps: int,
    elapsed_s: float,
) -> None:
    """Overwrite `output/execution_log.md` and print a concise 6-10 line terminal summary."""
    notes = list(getattr(p, "run_notes", []) or [])
    max_stage = 12 if only_reg_prep else through
    prep_items = scan_prep_diagnostics(project_dir, max_stage=max_stage)
    save_last_run_audit(project_dir, through, only_reg_prep, total_steps, elapsed_s, notes)
    write_execution_log(project_dir, through, only_reg_prep, total_steps, elapsed_s, notes, prep_items, active_config=_extract_active_methodology_snapshot(p))

    attn = [x for x in prep_items if x["needs_attention"]]
    clean_n = len(prep_items) - len(attn)
    done_line = _build_high_level_done_line(through, only_reg_prep, project_dir)

    print(f"\n{'-' * 64}", flush=True)
    print(f"[DONE]   {done_line}", flush=True)
    print(f"[LOG]    {EXECUTION_LOG_REL}  (auto-detections, impacts & fixes)", flush=True)
    print("         Preview in VS Code: Cmd+Shift+V (Win/Linux: Ctrl+Shift+V)", flush=True)
    if attn:
        print(f"[REVIEW] {len(attn)} workbook(s) need attention ({clean_n} other *_prep.xlsx passed):", flush=True)
        for idx, item in enumerate(attn[:4], 1):
            badges = []
            if item["n_err"]:
                badges.append(f"ERROR: {item['n_err']}")
            if item["n_warn"]:
                badges.append(f"WARN: {item['n_warn']}")
            if item["unmapped_majors_n"]:
                badges.append(f"Unmapped Majors: {item['unmapped_majors_n']}")
            if item["n_suggest"]:
                badges.append(f"SUGGEST: {item['n_suggest']}")
            if item.get("needs_review_majors_n"):
                badges.append("Needs Review in major_to_school.xlsx")
            print(f"           {idx}. [{', '.join(badges)}] {item['rel_path']}", flush=True)
        if len(attn) > 4:
            print(f"           ... {len(attn) - 4} more item(s) in {EXECUTION_LOG_REL}", flush=True)
    else:
        print(f"[REVIEW] All {len(prep_items)} data/*_prep.xlsx workbooks passed (0 ERROR / 0 WARN).", flush=True)

    next_tips = _recommend_next_step(through, only_reg_prep, prep_items, project_dir)
    cmd_tip = re.sub(r"^Run\s+", "", next_tips[-1].replace("**", "").replace("`", ""))
    print(f"[NEXT]   Review {EXECUTION_LOG_REL}, then -> {cmd_tip}", flush=True)
    print(f"{'-' * 64}", flush=True)


def print_failure_guidance(
    project_dir: Path,
    p,
    relative_step: str,
    exc: Exception,
    through: int,
    only_reg_prep: bool,
    completed_steps: int,
    elapsed_s: float,
) -> None:
    """Overwrite `output/execution_log.md` on failure and print concise troubleshooting pointers."""
    notes = list(getattr(p, "run_notes", []) or [])
    prep_items = scan_prep_diagnostics(project_dir)
    save_last_run_audit(
        project_dir,
        through,
        only_reg_prep,
        completed_steps,
        elapsed_s,
        notes,
        failed_step=relative_step,
        error_msg=str(exc),
    )
    write_execution_log(
        project_dir,
        through,
        only_reg_prep,
        completed_steps,
        elapsed_s,
        notes,
        prep_items,
        failed_step=relative_step,
        error_msg=str(exc),
        active_config=_extract_active_methodology_snapshot(p),
    )

    prep_names = STEP_TO_PREP_FILES.get(relative_step, ())
    all_preps = {item["filename"]: item for item in prep_items}
    matched_preps = [all_preps[nm] for nm in prep_names if nm in all_preps]

    print(f"\n[ERROR]  Pipeline halted at {relative_step}.", flush=True)
    print(f"[LOG]    {EXECUTION_LOG_REL}  (VS Code preview: Cmd+Shift+V)", flush=True)
    if matched_preps:
        for item in matched_preps:
            print(f"[REVIEW] Open diagnostic workbook first: {item['rel_path']}", flush=True)
            if item["top_flag"]:
                print(f"         - Top issue : {item['top_flag']}", flush=True)
            print(f"         - Edit file : {item['edit_where']}", flush=True)
    else:
        print(f"[NEXT]   Preview {EXECUTION_LOG_REL} or run `survey status` for diagnostics.", flush=True)
