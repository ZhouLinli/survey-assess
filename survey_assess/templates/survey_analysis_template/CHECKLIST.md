# Project QA & Privacy Checklist

Complete each checkpoint before delivering survey tables, chartbooks, reports, or regression datasets.

## 1. Setup & Preflight
- [ ] Created project via `survey new <name> --raw <file>` and pinned integer `YEAR`.
- [ ] Ran `survey inspect` and updated `src/0.setup/` using `output/0_raw_profile.csv` and `output/0_setup_draft.txt`.
- [ ] Ran `survey check` with zero `[FAIL]` items.

## 2. Cleaning, Auto-NA & Recode Audit (`survey run --through 1`)
- [ ] Reviewed `output/execution_log.md` (VS Code Markdown Preview: `Cmd+Shift+V` / `Ctrl+Shift+V`).
- [ ] Checked `data/1.1_0select_col_prep.xlsx`: valid primary `ID`, redundant IDs, direct PII, and metadata dropped.
- [ ] Checked `data/1.2_0qualquan_prep.xlsx` and `data/1.2qual.csv` / `1.2quan.csv`.
- [ ] Checked `data/1.3_0recode_prep.xlsx` (`Column_Recode_Audit` & `Active_Rule_Sources`): resolved any `ERROR: PARTIAL_BINARY_RECODE`, verified `dropped_to_na_n`, and updated `RECODE_EXCLUDE` where needed.
- [ ] Checked `data/1.4_0rename_col_prep.xlsx`: zero duplicate or blank question stems.

## 3. Roster Merge, Derived Variables & Current Stats (`survey run --through 3`)
- [ ] If using a roster: reviewed `data/2.1_1_0pop_prep.xlsx` and `data/2.1_2_0merge_gp_prep.xlsx`; opened `local_overrides/major_to_school.xlsx` to confirm any `Needs Review` rows (setting `review_status` to `Approved`) and checked `demo_school` / `demo_program_group`.
- [ ] Reviewed `data/2.3_0crosstab_gp_prep.xlsx` for in-survey `GROUP_COLUMNS` candidates.
- [ ] Checked `data/3.0_0setup_prep.xlsx` and verified deduplicated respondent `N`.

## 4. Historical Alignment, Ordering & Tableau (`survey run --through 4` -> `--through 7`)
- [ ] Resolved any `ERROR` rows in `data/4.1_1_0history_prep.xlsx` and `data/4.1_2map_fullqa.xlsx`.
- [ ] Verified `MASK_N=5` in `output/7.1tableau.xlsx` and reviewed `output/7.2group_effects.xlsx` (`diff_pp`, 95% Newcombe-Wilson CI, BH-FDR `q_value_fdr`, OR, and `Unstable / Small n` flags).

## 5. Chartbooks, Reports & Qualitative Synthesis (`survey run --through 8` & Stages 9-11)
- [ ] Reviewed `output/overall/`, `output/year/`, `output/siggroup/_forest/` (Δpp Forest Plots), and two-part `output/siggroup/report_for_siggroup.docx` (Part 1 Forest Plots + Part 2 Selected Breakdowns; APA `N=` vs `n=`).
- [ ] De-identified open-ended quotes (Step 11) before embedding into reports or slides.
- [ ] Cross-checked all cited numbers against `output/7.1tableau.xlsx`.

## 6. Student-Level Regression Prep (Optional, `survey reg-prep`)
- [ ] Verified `Encoding_Audit`, `PCA_Loadings`, `Dimension_Reliability` (Cronbach's alpha), and `VIF < 5`.
- [ ] Merged onto official Enrollment/Retention records with `dtype={"ppid": str}` and `how="left", validate="one_to_one"`.
