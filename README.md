<p align="center">
  <img src="docs/assets/banner.png" alt="survey-assess — End-to-End Institutional Research Survey Pipeline & Retention Modeling" width="100%">
</p>

<p align="center">
  <a href="https://github.com/ZhouLinli/survey-assess/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB.svg?logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/Domain-Institutional%20Research-13294B.svg" alt="Domain: Institutional Research">
  <a href="https://github.com/ZhouLinli/survey-assess/issues"><img src="https://img.shields.io/badge/Issues-Welcome-brightgreen.svg" alt="GitHub Issues"></a>
</p>

<p align="center">
  <strong>English</strong> | <a href="README_zh.md">中文文档 (Chinese)</a>
</p>

**`survey-assess`** is an open-source, end-to-end Python toolkit for higher-education Institutional Research (IR)—transforming raw exports from Alchemer or Qualtrics into privacy-masked Tableau tables (with 95% Wilson confidence intervals and automatic Fisher exact test fallback), grouped PNG charts and Word chart books, and student-level regression-ready feature tables that plug directly into longitudinal retention models.

---

## Why `survey-assess`?

Every semester, higher-education IR offices repeat the same fragile workflow across dozens of surveys (first-year impressions, student satisfaction, campus climate, co-curricular engagement, admitted student surveys):

- **Copy-paste script drift:** Duplicating 50+ scripts per survey quickly creates silent version mismatches and inconsistent recoding rules across academic years.
- **Small-subgroup privacy & statistical traps:** Naive percentage tables accidentally expose small cells (`n < 5`), hide massive sampling uncertainty in small programs, or silently skip Pearson chi-square tests whenever expected counts drop below 5.
- **Disconnected reporting & predictive modeling:** Collapsing Likert scales into binary `Yes/No` percentages is great for executive dashboards—but destroys variance needed when merging survey data with institutional enrollment and retention records, while dumping 50 raw correlated items into logistic regression triggers severe multicollinearity.

**`survey-assess` solves all three in one reproducible architecture:**
1. **Thin-shell projects + shared engine (`helperfunction`):** Configure each survey cleanly in `src/0.setup/` and `step_options.py`, while retaining per-step local overrides (`[local]`) whenever a survey requires bespoke logic.
2. **Built-in IR statistical safeguards (Stage 7):** Automatic small-cell suppression (`MASK_N = 5`), **95% Wilson score confidence intervals** with instability flags (`> 20pp` width), and **automatic Fisher exact fallback** (exact 2×2 / fixed-margin Monte Carlo Freeman-Halton for R×2 tables).
3. **Interpretable student-level regression prep (Stage 12) → Retention modeling (`examples/retention_modeling/`):** Preserves uncollapsed Likert scales, runs Spearman/Pearson correlation audits, KMO/Bartlett tests, Varimax-rotated PCA, Cronbach's α, and VIF checks—exporting a `ppid`-keyed workbook ready to left-join onto official Enrollment/GPA/Retention panels.

---

## Architecture

```mermaid
flowchart LR
    A["Raw Survey Export<br/>(Alchemer / Qualtrics .xlsx / .csv)"] --> B["Stages 1–2<br/>Clean, Quant/Qual Split,<br/>Recode & Roster Merge"]
    B --> C["Stages 3–6<br/>Single / Multi / Numeric Stats,<br/>Historical Align & Formatting"]
    C --> D["Stage 7: Tableau Export<br/>Privacy Mask (n&lt;5), Wilson 95% CI,<br/>Chi-Square / Fisher Fallback"]
    D --> E["Stages 8–11<br/>Altair PNGs, Word Chart Book,<br/>Quarto PDF / DOCX / PPTX & Qual"]
    B --> F["Stage 12: Regression Prep<br/>Uncollapsed Likert Encoding,<br/>Varimax PCA, Cronbach α & VIF"]
    F --> G["output/12_student_regression_ready.xlsx<br/>(1 Row per Student ID)"]
    H["Official Enrollment / GPA /<br/>Retention Panel"] --> I["Downstream Retention Modeling<br/>examples/retention_modeling/<br/>Left Join → Bias Check → LASSO CV → Logit OR/AME → School Compare"]
    G --> I
```

---

## Prerequisites & Installation

### Requirements
- **Python 3.10+** and **Git**.
- **Optional system tools (Quarto + LaTeX / TinyTeX):** Required only for Stage 9 PDF/DOCX report rendering and Stage 10 PPTX slide rendering. **Stages 1–8 (including PNG charts & Word `.docx` chart books), Stage 12, and downstream retention modeling run 100% in Python.**

### Installation (Recommended: Full `[all]` Install)

The `[all]` install includes core analytics, Stage 8 charts/Word chart books (`[viz]`), and downstream retention modeling (`[modeling]`) in one command—so every Python stage works out of the box without extra installs:

```bash
# Option 1: Direct full install from GitHub (recommended for standard users)
pip install "survey-assess[all] @ git+https://github.com/ZhouLinli/survey-assess.git"

# Option 2: Editable local install (recommended for IR teams using local_overrides/)
git clone https://github.com/ZhouLinli/survey-assess.git
cd survey-assess
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[all,dev]"
survey list
```

<details>
<summary><strong>Click to expand: Minimal Core Install (Stages 1–7 &amp; Stage 12 only, without charts or retention modeling)</strong></summary>

If you only need minimal dependencies (`pandas`, `numpy`, `openpyxl`, `scipy`):

```bash
pip install "git+https://github.com/ZhouLinli/survey-assess.git"
```

| Optional Extra | What It Enables |
|---|---|
| `survey-assess[viz]` | Stage 8–10 Altair PNG charts (`altair`, `vl-convert-python`), Word chart books (`python-docx`), YAML/Jupyter helpers. |
| `survey-assess[modeling]` | Downstream retention modeling (`statsmodels`, `scikit-learn`, `matplotlib`). |
| `survey-assess[all]` | Installs both `[viz]` and `[modeling]` in one command. |

</details>

> **Which installation method should I choose?**
> - **Standard GitHub install:** Best if you only run the default pipeline (if you also use `local_overrides/`, set `export SURVEY_ASSESS_LOCAL_DIR=/path/to/local_overrides`).
> - **Editable install (`-e ".[all,dev]"`):** **Recommended** if you store institutional logos/masters/rules in `local_overrides/`, or want edits to `helperfunction/` to take effect immediately across all projects.
> - Need to verify your active version/path or cleanly upgrade? See [FAQ #6](#faq--troubleshooting).

---

## 10-Second Quick Demo

Try the entire pipeline immediately using 100% synthetic data—no institutional files required:

```bash
# 1) End-to-end synthetic survey (60 students: Likert, multi-select, numeric, open-ended + roster)
survey demo --dest ./demo_survey_run

# 2) Downstream multi-cohort retention modeling demo (600 synthetic students across 2 cohorts)
python examples/retention_modeling/run_retention.py --demo
```

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/assets/demo_roc_comparison.png" alt="Cross-Validated ROC Comparison" width="100%"><br/>
      <sub><strong>Nested CV ROC Comparison</strong> (M1 Baseline → M2 +Response → M3 +Survey LASSO)</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/assets/demo_odds_ratio_forest.png" alt="Odds Ratio Forest Plot" width="100%"><br/>
      <sub><strong>Interpretable Logistic Regression</strong> (Odds Ratios &amp; 95% CIs)</sub>
    </td>
  </tr>
  <tr>
    <td colspan="2" align="center">
      <img src="docs/assets/demo_school_retention.png" alt="Raw vs Covariate-Adjusted School Retention" width="76%"><br/>
      <sub><strong>Cross-School Comparison</strong> (Raw Retention vs. G-Computation Covariate-Adjusted Retention)</sub>
    </td>
  </tr>
</table>

<details>
<summary><strong>Click to expand: Real <code>survey demo</code> Table Previews (<code>output/7.1tableau.xlsx</code> &amp; <code>output/12_student_regression_ready.xlsx</code>)</strong></summary>

**Preview 1: `output/7.1tableau.xlsx` (Step 7 — Privacy Masking + 95% Wilson CI + Fisher Fallback)**

| question | answer | group_sec | group_detail | total_n | percent_txt | wilson_ci_txt | unstable_ci | test_method | p_value |
|---|---|---|---|---:|---|---|---|---|---:|
| Advising satisfaction | Satisfied | Overall | Overall | 50 | 56% | 42%–69% | Unstable (>20pp) | not_tested | — |
| Faculty support satisfaction | Satisfied | Overall | Overall | 48 | 62% | 48%–75% | Unstable (>20pp) | not_tested | — |
| Advising satisfaction | Satisfied | Class Level | Sophomore | 16 | 50% | 28%–72% | Unstable (>20pp) | fisher_mc | 0.161 |
| Advising satisfaction | Satisfied | Class Level | Junior | 12 | 75% | 47%–91% | Unstable (>20pp) | fisher_mc | 0.161 |
| Advising satisfaction | Satisfied | Class Level | Non-Matriculant | 4 | **masked** | — | — | not_tested | — |

**Preview 2: `output/12_student_regression_ready.xlsx` (Step 12 — One Row per Student + Cronbach's α + VIF)**

| ppid | email | survey_year | survey_answered_n | survey_completion_rate | dim_academic_support | dim_campus_belonging | multi_cnt_campus_clubs | item_Weekly_study_hours |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `001001` | student1001@university.edu | 2026 | 10 | 1.00 | 3.6667 | 1.3333 | 3 | 13 |
| `001002` | student1002@university.edu | 2026 | 8 | 0.80 | 3.0000 | 2.6667 | 1 | 16 |
| `001003` | student1003@university.edu | 2026 | 7 | 0.70 | 3.6667 | 3.6667 | 0 | 11 |
| `001004` | student1004@university.edu | 2026 | 8 | 0.80 | 5.0000 | 3.0000 | 1 | 21 |

</details>

---

## Step-by-Step Single-Hub Operational Manual (Numbered 1-to-1 with `src/` & `data/`)

Everything you need lives in this single page—top-level sections stay crisp and command-focused, while detailed tables, troubleshooting, regression code, QA checklist, and defaults sit inside collapsible blocks:

```text
Step 0     Initialize, Inspect & Check            → src/0.setup/ & output/0_*
Step 1–3   Clean, Auto-NA, Roster & Current Stats → data/1.*–3.*          (survey run --through 1 / --through 3)
Step 4     [Optional] Historical Alignment        → 0_4history.py & data/4.* (survey run --through 4)
Step 5–8   Tableau, Chart Books & Draft Prep      → output/7.1*, <group>/, 9.0_report_draft.ipynb (--through 7 / 8)
Step 9–11  [Optional] Reports / Slides / Qual     → src/9pdf–11qual       (survey run --through 9 / --through 10)
Step 12    [Optional] Regression & Retention      → output/12_*           (survey reg-prep)
```

---

### Step 0: Project Setup, Inspection & Pre-Flight Check (`src/0.setup/`, `output/0_*`)

#### 0.1 Create a Project (Wire Up Raw + Population + History in One Command, then `cd` into it)

```bash
# Option A: Brand-new survey (import raw export + optional demographic roster upfront)
survey new 2026_student_survey \
  --raw path/to/raw_export.xlsx \
  --population path/to/population_2026.xlsx
cd 2026_student_survey

# Option B: Recurring annual survey (import all 3 files + safely inherit prior-year rules + lock year)
survey new 2027_student_survey \
  --template path/to/2026_student_survey \
  --raw path/to/2027_raw.csv \
  --population path/to/population_2027.xlsx \
  --history path/to/2026_student_survey/data/4.3merged.csv \
  --year 2027
cd 2027_student_survey
```

> Scaffolds ~25 files with zero boilerplate step scripts (aborts safely without overwriting existing folders). `--population` (alias `--pop`) and `--history` copy files into `data/` and wire up `0_2population.py` / `0_4history.py` automatically (renaming `4.3merged.csv` → `history_4.3merged.csv` so Step 4.3 never overwrites its own input). **Both `POP_FILE = "auto"` and `HISTORY_FILE = "auto"` are enabled by default**—if you omit any flag during `survey new`, expand below to add it anytime.

<details>
<summary><strong>Click to expand: Forgot <code>--raw</code> / <code>--population</code> / <code>--history</code> / <code>--year</code> / <code>--template</code>? How to add them anytime</strong></summary>

- **Forgot `--raw` (or swapping in an updated raw export):** Drop your `.xlsx` / `.csv` into **`data/`**, set `RAW_FILE = "your_export.xlsx"` in **`src/0.setup/0_0filepath.py`** (and `SHEET = "Sheet2"` for multi-sheet Excel files), then run `survey inspect && survey check`.
- **Forgot `--population` (adding a roster later):**
  - *Zero-edit path:* Because **`POP_FILE = "auto"`** is the default, simply drop a file named `population_*.xlsx` or `roster*.csv` into **`data/`** and run `survey check` (if no roster is present, Step 2.1 skips cleanly).
  - *Custom filename:* Drop any filename into **`data/`** and set `POP_FILE = "your_roster.xlsx"` in **`src/0.setup/0_2population.py`** (or `None` to disable explicitly). See the **Step 1–3** collapsible guide below for dynamic column auto-detection and growing `major_to_school`.
- **Forgot `--history` (adding prior-year data later):**
  - *Zero-edit path:* Because **`HISTORY_FILE = "auto"`** is the default, simply drop an overall-by-year file named `history_*.csv` or `prior_*.xlsx` into **`data/`** (if copying last year's `data/4.3merged.csv`, rename it to `history_2025.csv` so Step 4.3 doesn't overwrite it) and run `survey check` (skips cleanly if absent).
  - *Custom filename:* Drop any filename into **`data/`** and set `HISTORY_FILE = "your_history.csv"` in **`src/0.setup/0_4history.py`** (or `None` to disable). See **Step 4** below for QA matching and troubleshooting.
- **Forgot `--year` (or folder name uses a different year):** Set `YEAR` to a fixed integer in **`src/0.setup/0_0filepath.py`** (e.g., `YEAR = 2026`).
- **Forgot `--template`:**
  - *No edits made yet:* Delete the empty folder and re-run `survey new` with `--template`.
  - *Already added data or edits:* Scaffold a sibling folder with `--template` (e.g., `2027_student_survey_v2`) and move `data/` over—or copy only the needed rule dicts (`RECODE`, `MULTI`, `SECTIONS`, `TEST_GROUPS`, and `step_options.py`) from last year's `src/0.setup/` (**never overwrite this year's `0_0filepath.py`**).
- **How `--template` works (Fresh Skeleton + AST Whitelist):** Always builds from the latest built-in template and statically inherits non-empty uppercase variables from 9 whitelisted rule files (`0_1.1`, `0_1.2`, `0_1.3`, `0_3.0`, `0_5.1`, `0_6.2`, `0_7`, `0_8`, `step_options.py`), never copying old `data/` or `output/`.

</details>

#### 0.2 Profile Raw Headers & Adjust Config

```bash
survey inspect
```

Runs a read-only scan and writes a column profile and setup draft to `output/` (`0_raw_profile.csv`, `0_setup_draft.txt`); edit only the relevant files in `src/0.setup/` (everything else inherits shared defaults from `helperfunction`), then proceed to **0.3**.

<details>
<summary><strong>Click to expand: <code>output/0_*</code> Draft Guide &amp; Project File-by-File Manual</strong></summary>

- **`output/0_raw_profile.csv`:** Missing rates, unique counts, and sample values for every raw column.
- **`output/0_setup_draft.txt`:** Auto-detected `ID`, metadata drops, open-ended items, numeric items, and multi-select groups.

| File Path in Your Project | Step | Purpose | What You Should Do (Action) |
|---|---|---|---|
| `src/0.setup/0_0filepath.py` | Global | Raw filename, year, ID key, and stage toggles | **Verify first:** confirm `RAW_FILE`, integer `YEAR`, and `ID`; enable `CHARTS` (`True` by default), `REPORT_FORMATS`, `SLIDES`, or `REG_PREP` when ready. |
| `src/0.setup/0_1contact.py` | Step 1 (Fielding) | *Optional:* non-respondent reminder lists | Fill `CONTACT_ROSTER` / `CONTACT_RESPONSES` during fielding only; leave `None` to skip. |
| `src/0.setup/0_1.1kept_col.py` | Step 1.1 | Column selection, exclusions & ID renaming | Use `0_setup_draft.txt` to set `RENAME`, `EXCLUDE`, or `FIRST_QUESTION`; override `PPID_VALUE_PATTERN` if needed. |
| `src/0.setup/0_1.2name_qual.py` | Step 1.2 | Manual overrides for open-ended vs. quant routing | Usually leave empty; add columns to `QUAL_COLUMNS` or `QUANT_COLUMNS` only if misrouted. |
| `src/0.setup/0_1.3recode_options.py` | Step 1.3–1.5 | Value recoding, patch maps, Auto-NA exemptions & stem renames | Set `RECODE` / `RECODE_BY_QUESTION`, `RECODE_MAP_FILE`, `NA_KEEP_VALUES`, `RECODE_EXCLUDE`, `COLUMN_RENAME`, `LOGIC_PATTERNS`. |
| `src/0.setup/0_2population.py` | Step 2 | *Optional:* auto-discover & merge roster on `ppid` + survey group items | Defaults to **`POP_FILE = "auto"`** (pass `--population` or drop `data/population_*.xlsx` for zero-hardcoding detection of `^P0000`, demographics & 3-layer `major_to_school`); Step 2.3 auto-prints `GROUP_COLUMNS` suggestions and supports `GROUP_COLUMNS = "auto"`. |
| `src/0.setup/0_3.0setup_questions.py` | Step 3 | Multi-select groups & continuous numeric items | Fill `MULTI` and `NUMERIC` using `0_setup_draft.txt` and `data/3.0numeric_candidates.csv` (all others auto-single). |
| `src/0.setup/0_4history.py` | Step 4 | *Optional:* prior-year table, year filters & QA map | Defaults to **`HISTORY_FILE = "auto"`** and **`QA_MAP_FILE = "auto"`** (drop `data/history_*.csv` or `data/qa_map.xlsx` for zero-edit discovery; skips cleanly if absent); adjust `HISTORY_RECENT_YEARS` / `HISTORY_EXCLUDE_YEARS` as needed. |
| `src/0.setup/0_5.1nameOrder_sec.py` | Step 5 | Report `SECTIONS` & custom display sort orders | Add keyword rules to `SECTIONS`; answer/group orders inherit shared defaults unless overridden. |
| `src/0.setup/0_6.2renameRegp_Q.py` | Step 6 | Shorten verbose labels via regex | Add `QUESTION_PATTERNS` or `ANSWER_PATTERNS` if labels wrap awkwardly. |
| `src/0.setup/0_7tableau.py` | Step 7 | Privacy masking, significance/practical tests & group labels | Defaults to `TEST_GROUPS = "auto"`, `PRACTICAL_GROUPS = "auto"`, and `USE_DEFAULT_GROUP_LABELS = True` (case/underscore/space-insensitive); switch to an explicit list if any group is non-mutually-exclusive; `MASK_N` defaults to `5`. |
| `src/0.setup/0_8viz.py` | Step 8 | Grouped PNGs, stale-image cleanup & Word chart books | `AUTO_CHART_DEMO_GROUPS = True` and `CHART_DOC = True` by default; optionally restrict to significant/high-gap items via `SIG_CHARTS_ONLY`. |
| `step_options.py` | 2/3/6–10/12 | Advanced options (derived scores, rollups, templates, PCA) | Leave defaults for standard surveys; edit `DERIVED_ITEMS`, `POSITIVE_ANSWERS`, `REG_COMPOSITES`, etc. when needed. |
| `src/9pdf/9.1_2dynamic.ipynb` | Step 9 | *Optional:* Quarto formal report source | Auto-populated by Step 8 if untouched; or upload `data/9.0_ai_report_prompt.txt` to AI, drop downloaded notebook here, and run `--through 9`. |
| `src/10ppt/10.1dynamic.ipynb` | Step 10 | *Optional:* structured `slides` list for PPTX | Upload `data/10.0_ai_ppt_prompt.txt` to AI, drop downloaded notebook here (or edit manually), set `SLIDES = True`, and run `--through 10`. |
| `src/11qual/11.1_1rawtx.txt` | Step 11 | *Optional:* open-ended themes & anonymized quotes | Summarize relevant comments from `data/1.2qual.csv`, fold into Step 9 & 10 notebooks, and re-run `--through 10`. |

</details>

#### 0.3 Pre-Flight Check & Dry Run

```bash
survey check
survey run --dry-run --through 8
```

Validate syntax, types, and paths after any edit; proceed once there are zero `[FAIL]` items.

---

### Step 1–3: Clean, Adaptive Auto-NA, Roster Merge & Current-Year Stats (`data/1.*`–`3.*`)

```bash
survey run --through 1    # Step 1: clean, split, strip HTML & non-substantive NA, write 1.3_0recode_prep.xlsx audit
survey run --through 3    # Step 2–3: roster merge, derived vars & all current-year percentages (before history)
```

> **English-First Transparency & Readability (`output/execution_log.md`):** Every `survey run --through X` (on completion or failure) overwrites a layered, collapsible English **`output/execution_log.md`** (open in VS Code Markdown Preview via `Cmd+Shift+V` / `Ctrl+Shift+V`). Each issue card uses structured labels (`**Current handling:**`, `**Where to review:**`, `**Recommended fix:**`, `**If left as-is:**`, `**Impact if fixed:**`), every `data/*_prep.xlsx` workbook appends `impact_if_ignored` / `impact_if_fixed` columns with uniform `Step 1 [OPEN]: ... Step 2 [EDIT]: ... Step 3 [RERUN]: ...` action prefixes, and the terminal prints a compact aligned summary (`[DONE]` / `[LOG]` / `[REVIEW]` / `[NEXT]`).
>
> **Built-In Safeguards:** ① Step 1.3 automatically strips cell HTML tags (e.g., `<strong>Not Applicable</strong>`) and converts non-substantive options (`Not Applicable`, `N/A`, `Not used` / `Did not use` / `Have not used`, `Does not apply`, `Prefer not to say`, `Don't know`, `Unsure`, and `(Please specify)` write-in placeholders) to `NA` so they never inflate denominators—while preserving substantive answers (`"None"`, `"No"`, `"Never"`, `"0"`, and 5-point `"Neutral"`), protecting count/bucket distributions like `None / 1 / 2 / 3 / 4 or more` from accidental binary recoding, and auto-sorting numeric/range buckets in natural ascending order in Step 5.3. ② Before every high-risk step, `survey-assess` writes a **`data/*_prep.xlsx` diagnostic workbook** (`ERROR` rows sorted to the top with copy-pasteable fixes).

<details>
<summary><strong>Click to expand: Built-In Diagnostic Prep Checkpoints (<code>data/*_prep.xlsx</code>) &amp; Privacy Best Practice</strong></summary>

| Diagnostic Table (in `data/`) | Runs Before | What It Checks & Suggests (`flag` + `suggestion`) |
|---|---|---|
| **`1.1_0select_col_prep.xlsx`** | `1.1select_col` | Auto-detects `ppid` (`PPID_VALUE_PATTERN`, default `^P0000`), drops platform metadata (`Time Started`, `IP Address`, `Country`, `Is Manager`, `Job Title`, `Source`, etc.) & redundant IDs, and flags candidate `EXCLUDE` columns. |
| **`1.2_0qualquan_prep.xlsx`** | `1.2qualquan` | Quant/qual routing audit (`decision`, `reason`, `unique_n`, `unique_ratio`); routes any option/column containing `Please specify`, `Write In`, `::`, or free-text to `1.2qual.csv` (override via `QUANT_COLUMNS` if needed) while protecting regular checkboxes & numeric items. |
| **`1.3_0recode_prep.xlsx`** | `1.3recode_value` | 3-sheet recode audit (`Column_Recode_Audit` incl. `dropped_to_na_n` count + `Active_Rule_Sources` + `Active_Rules_Detail`); flags **incomplete binary recodes** (`ERROR: PARTIAL_BINARY_RECODE`) and **uncollapsed ordinal scales** (`WARN: UNCOLLAPSED_SCALE`), and writes `data/1.3_0ai_recode_prompt.txt`. |
| **`1.4_0rename_col_prep.xlsx`** | `1.4rename_col` | Full `old_name` → `after_exact_rename` → `new_name` table with `sample_values`; flags duplicate cleaned stems (e.g., two `"Other"` columns) or empty stems with `QUAL_COLUMNS` / `COLUMN_RENAME` fixes. |
| **`2.1_1_0pop_prep.xlsx`** | `2.1_1pop_gp` (always written before error) | 4-sheet dynamic roster diagnostics (**`Pop_Diagnostics`** sorts `ERROR`s first—duplicate renamed columns `DUPLICATE_POP_COLUMN`, multiple auto files, missing keys/columns & lookup errors with step-by-step fixes + `Column_Auto_Detect` for `ppid`/demographics/PII skip + **`Unmapped_Majors`** with `guessed_school` + `Active_Major_Sources` coverage). |
| **`2.1_2_0merge_gp_prep.xlsx`** | `2.1_2merge_gp` | Flags roster-survey column overlaps, duplicate roster keys, missing merge keys, Excel `.0`/whitespace key normalization counts, leading-zero mismatches (`LEADING_ZERO_MISMATCH`), `EMAIL_KEY` misconfiguration, and match rates/unmatched samples (runs when `POP_FILE` is set). |
| **`2.3_0crosstab_gp_prep.xlsx`** | `2.3crosstab_gp` (always written before error) | Flags missing/duplicate `GROUP_COLUMNS` at the top with fuzzy matches, auto-scans survey demographic/context items (excluding attitude scales, numeric items, and roster-covered `demo_*` columns), and prints copy-pasteable `GROUP_COLUMNS` / `SKIP_QUESTIONS` recommendations (also supports `"auto"`). |
| **`3.0_0setup_prep.xlsx`** | `3.0_1SETUP_Q` | Flags missing `MULTI`/`NUMERIC` column names (with fuzzy suggestions from `1.5clear_q.csv`), non-numeric strings in `NUMERIC`, null `ID`s, and duplicate respondent counts. |
| **`4.1_1_0history_prep.xlsx`** | `4.1_1prep_history` (always written before error) | Pre-flight audit for `HISTORY_FILE = "auto"` multi-file ambiguity, invalid/missing layout columns (`long`/`item`/`wide`), duplicate `(year, history_qa)` source rows, non-numeric or out-of-range percentages, and current-`YEAR` overlap—with step-by-step fixes. |
| **`4.1_2map_fullqa.xlsx`** | `4.2update_history` | Flags current-year missed recodes (`RECODE_MISMATCH_WITH_HISTORY`), unmatched historical keys (`UNMATCHED_HISTORY_QA`), invalid mapped targets (`INVALID_MAPPED_CURRENT_QA`), and same-year collisions (`DUPLICATE_TARGET_SAME_YEAR`). |
| **`7.1_0group_compare_prep.xlsx`** | `7.1_1sigtest` | Flags unmatched typos in `TEST_GROUPS` / `PRACTICAL_GROUPS` / `INCLUDE_GROUPS` (with fuzzy suggestions) and summarizes display labels plus unmasked vs. masked subgroup counts for every `group_sec` (explaining any `Not tested` / `Not compared` rows). |

> **Privacy & Column-Drop Best Practice:** Redundant IDs (`Response ID`), direct PII (`First Name`, `Last Name`, and `Email` when `POP_FILE` is unset), and platform metadata are dropped in Step 1.1 rather than copied into `1.2qual.csv` (reserved for open-ended comments) or a separate PII workbook.

</details>

<details>
<summary><strong>Click to expand: 4-Layer Recode Rules, Auto-NA Exemptions &amp; AI Drop-In <code>recode_patch.xlsx</code> (Project vs. Permanent Pickup)</strong></summary>

1. **Inspect active rules & denominator exclusions:** Open **`data/1.3_0recode_prep.xlsx`**:
   - **`Column_Recode_Audit`:** Review `dropped_to_na_n` and `value_mapping` (`-> (auto-NA)`), and resolve any `ERROR: PARTIAL_BINARY_RECODE` or `WARN: UNCOLLAPSED_SCALE` rows at the top.
   - **`Active_Rule_Sources` & `Active_Rules_Detail`:** Displays every rule across all layers (0 HTML Strip & Auto-NA → ① project `RECODE_BY_QUESTION` → ② project `RECODE_MAP_FILE` → ③ persistent institutional `local_overrides/recode_map.xlsx` → ④ regex rules; high-priority matches lock cells against lower-priority overrides).
   - **Keep a specific Auto-NA value in the denominator?** Set `NA_KEEP_VALUES = ["Unsure"]` in `src/0.setup/0_1.3recode_options.py` (or `USE_AUTO_NA = False`).
2. **Generate a drop-in `recode_patch.xlsx` with AI:** Upload **`data/1.3_0ai_recode_prompt.txt`** to an AI assistant and download **`recode_patch.xlsx`** (`question`, `raw_value`, `new_value`, `notes`; blank `question` = global, blank `new_value` = drop).
3. **Choose scope:**
   - **Current project only (zero-edit drop-in):** Simply drop `recode_patch.xlsx` into **`data/`** and re-run `survey run --through 1` — default **`RECODE_MAP_FILE = "auto"`** auto-detects `recode_patch*` / `recode_map*` (ignoring pipeline artifacts like `1.3_0recode_prep.xlsx`) and logs it in `output/execution_log.md`.
   - **Permanent pickup across ALL future projects (recommended):** Put universal rows into **`local_overrides/recode_map.xlsx`** (gitignored, no Python editing, auto-loaded everywhere).

</details>

<details>
<summary><strong>Click to expand: Zero-Hardcoding Guide to Merging a Population File (<code>ppid</code> Auto-Detect + Growing <code>major_to_school</code>)</strong></summary>

1. **Add your institutional roster (either zero-friction option):**
   - Pass `--population path/to/population_2026.xlsx` during `survey new`;
   - Or drop a file named `population_*.xlsx` / `roster*.csv` into **`data/`** anytime (default **`POP_FILE = "auto"`** discovers it automatically, or skips cleanly if absent).
2. **Minimal setup in `src/0.setup/0_2population.py` (works out of the box without hardcoding every column):**
   - **`POP_FILE = "auto"`**, **`AUTO_DETECT_POP = True`**, and **`USE_BUILTIN_MAJOR_MAP = True`** are all enabled by default:
   ```python
   POP_FILE = "auto"                   # Auto-discovers population*/roster* in data/ (or set filename / None)
   POP_KEY = "ppid"                    # Auto-detects ^P0000 (or standard ID header); handles .0 floats & leading zeros
   SURVEY_KEY = "ppid"                 # Survey join key after Step 1.5
   EMAIL_KEY = False                   # Keep False for ppid merges; True only for same-domain email prefixes

   # Leave blank for automatic detection: auto-renames & includes class level, gender, res_comm/residency,
   # ethnicity/race, major/curriculum, school/college, first_gen, international, transfer, pell, etc.
   # Automatically skips direct PII (First Name, Last Name, Email, Phone, Address)!
   POP_RENAME = {}                     # Optional overrides only when needed, e.g. {"Banner Dept": "school"}
   POP_COLUMNS = []                    # Blank = use auto-detected demographic columns; explicit list overrides
   POP_VALUES = {}                     # Custom code labels overlaid on top of USE_POP_DEFAULTS
   LOOKUP_FILE = None                  # Blank = auto-load 3-layer major_to_school; or point to a project file
   LOOKUP_KEY = "curriculum"

   # Optional: copy survey background/context items as demo_ grouping variables
   # Default [] prints copy-pasteable suggestions in Step 2.3; set "auto" to auto-enable high-confidence
   # survey demographic items not already covered by the roster (e.g., First gen status)
   GROUP_COLUMNS = []                  # Or "auto" / ["First gen status"]
   SKIP_QUESTIONS = []                 # Add item here if you want it ONLY as a group, not as a standalone question
   ```
3. **Validate and run through Step 3:**
   ```bash
   survey check
   survey run --through 3
   ```
4. **Review both prep workbooks before moving on (confirm zero `ERROR` rows):**
   - **`data/2.1_1_0pop_prep.xlsx` (4-sheet pre-flight audit + `major_to_school` loop, always written before errors):**
     - **`Pop_Diagnostics`:** Sorts all `ERROR` / `WARN` checks (duplicate columns `DUPLICATE_POP_COLUMN`, multiple auto roster files, missing `POP_KEY`, etc.) to the top with step-by-step fixes.
     - **`Column_Auto_Detect`:** Verify `ppid_key`, `auto_demo` selections, and that PII columns are marked `skipped_pii`.
     - **`Unmapped_Majors` & Append-Only Institutional `major_to_school.xlsx` (Step-by-Step Maintenance):**
       - **Where your master map lives (never overwritten by upgrades, never pushed to GitHub):** **`local_overrides/major_to_school.xlsx`** (gitignored and auto-loaded across every survey project on your machine). Recommended schema: `curriculum`, `school`, `program_group` (optional sub-school discipline cluster), `school_num`, `review_status` (`Approved` / `Needs Review`), `added_date`, `added_by_project`, and `notes` (plus optional `School_Reference` sheet).
       - **Step A — Constrained Guessing (`STRICT_INSTITUTIONAL_SCHOOLS = "auto"`):** As soon as `local_overrides/major_to_school.xlsx` contains your institution's schools (`>= 10` rows, `>= 3` schools, or `review_status` column), Step 2.1 skips the generic built-in CSV and dynamically routes unmapped curricula **strictly within your institution's exact school vocabulary** (or `"Unknown (please review)"` — never inventing external school names).
       - **Step B — Strictly Append-Only Auto-Growth (`AUTO_APPEND_MAJOR_MAP = True`):** Any newly encountered curriculum is **automatically appended** to the bottom of `local_overrides/major_to_school.xlsx` (case-insensitive deduplication; **existing rows, manual edits, and extra sheets are NEVER overwritten**), amber-highlighted with `review_status = "Needs Review"`, today's `added_date`, `added_by_project`, and rationale in `notes`, and applied immediately (`AUTO_APPEND_USE_GUESSED_IMMEDIATELY = True`).
       - **Step C — 30-Second Human Sign-Off:** Open `local_overrides/major_to_school.xlsx` directly in Excel → filter `review_status == "Needs Review"` → verify or edit `school` and `program_group` → change `review_status` to `Approved` and save → re-run `survey run --through 3` (all future surveys inherit your approved edits automatically; `output/execution_log.md` and `survey check` remind you if any active rows remain `Needs Review`).
       - **Step D — Two-Tier `school` + `program_group` Breakouts (`INCLUDE_PROGRAM_GROUP = True`):** Whenever your lookup includes `program_group`, Step 2.1 automatically adds `demo_program_group` alongside `demo_school` and rolls up tiny sub-groups (`n < PROGRAM_GROUP_MIN_N`, default `10`) into `"{School} - Other"` to prevent noisy small cells.
     - **`Active_Major_Sources`:** Shows active 3-layer precedence (① project `LOOKUP_FILE` > ② `local_overrides/major_to_school.xlsx` > ③ built-in `helperfunction/0.setup/major_to_school.csv`, automatically bypassed when strict institutional mode is active) and student coverage rate.
   - **`data/2.1_2_0merge_gp_prep.xlsx` (Join quality audit):**
     - Verify `column_overlap`, `roster_key_uniqueness`, `key_format_normalization` (auto-cleaned float `.0`/whitespace counts and any `WARN: LEADING_ZERO_MISMATCH`), and `survey_roster_match_rate`.
   - **`data/2.3_0crosstab_gp_prep.xlsx` (Dynamic survey-item group suggestions + terminal snippet):**
     - Step 2.3 automatically identifies survey demographic/context questions (filtering out attitude scales, numeric items, and roster-covered `demo_*` dimensions) and prints a ready-to-paste `GROUP_COLUMNS` / `SKIP_QUESTIONS` snippet for `src/0.setup/0_2population.py`—or simply set `GROUP_COLUMNS = "auto"` to enable all high-confidence non-duplicate candidates automatically.

</details>

---

### Step 4 (Optional): Add Historical Data & Match Wording Changes (`0_4history.py`, `data/4.*`)

> **`HISTORY_FILE = "auto"` by default:** if no history file is in `data/`, Step 4 skips cleanly straight to **Step 5–8**; if you passed `--history` during `survey new` or dropped `history_*.csv` into `data/`, running `survey run --through 4` picks it up automatically.

1. **Add your prior-year table to `data/` (either way):**
   - Pass `--history path/to/last_year/data/4.3merged.csv` in `survey new` (automatically saved as `data/history_4.3merged.csv` so Step 4.3 never overwrites its own input);
   - Or drop a file named `history_2025.csv` / `prior_year.xlsx` into **`data/`** anytime (auto-discovered by `HISTORY_FILE = "auto"`; external files must be **overall-by-year summaries**, NOT demographic-expanded `4.4full_pct.xlsx` / `7.1tableau.xlsx`, supporting `long` / `item` / `wide` and `0.56` or `"56%"`).
2. **Optionally adjust `src/0.setup/0_4history.py` (no edit required when auto-discovered):**
   ```python
   HISTORY_FILE = "auto"               # Auto-discovers history*/prior*/prev* in data/ (or set filename / None)
   HISTORY_LAYOUT = "auto"             # Auto-detects long / item / wide
   QA_MAP_FILE = "auto"                # Auto-discovers data/qa_map* / history_map* (skips cleanly on Round 1; drop in qa_map.xlsx and re-run)
   HISTORY_RECENT_YEARS = 5            # Default 5 = show recent 5 years (incl. current); set None to show ALL years
   HISTORY_EXCLUDE_YEARS = []          # Optional: exclude specific years, e.g. [2022]
   ```
3. **Run Round 1 auto-matching:** Execute `survey run --through 4`:
   - **Finishes cleanly:** 100% matched automatically—proceed to **Step 5–8**.
   - **Halts at `4.2`:**
     - If flagged as missed recode: upload **`data/4.1_2ai_recode_prompt.txt`** to AI, drop `recode_patch.xlsx` into `data/`, and re-run.
     - If reworded/retired: edit **`data/4.1_2qa_map_template.xlsx`** (leave retired blank) as `data/qa_map.xlsx`, or upload **`data/4.1_2ai_match_prompt.txt`** to AI to **download a ready-to-drop `qa_map.xlsx`**.
4. **Apply mapping & verify (zero config edits):** Just drop **`qa_map.xlsx`** into **`data/`** and re-run `survey run --through 4` — default **`QA_MAP_FILE = "auto"`** picks it up automatically (strictly ignoring `4.1_2qa_map_template.xlsx` and `4.1_2map_fullqa.xlsx`) and logs it in `output/execution_log.md` and `survey check`. (Set an explicit filename or `None` in `0_4history.py` only if needed.)

<details>
<summary><strong>Click to expand: Step 4 Troubleshooting (Missed Recodes, Same-Year Collisions, Duplicate Source Rows, Percentage Scale)</strong></summary>

| Error / Diagnostic Flag | Root Cause | Exact Fix |
|---|---|---|
| **Stage `4.1_2` flag: `ERROR: RECODE_MISMATCH_WITH_HISTORY`**<br/>(exports `data/4.1_2ai_recode_prompt.txt`) | Prior year collapsed this item to binary (`... enroll here Yes`), while this year still has uncollapsed options (`Definitely` + `Probably`). | **Do NOT force-map multiple rows in `qa_map.xlsx`!** Upload **`data/4.1_2ai_recode_prompt.txt`** to AI to download **`recode_patch.xlsx`**, drop into `data/` (or `local_overrides/recode_map.xlsx`), and re-run `survey run --through 4` (`RECODE_MAP_FILE = "auto"` picks it up automatically). |
| **Stage `4.2` error: Same-year many-to-one collision**<br/>(`ERROR: DUPLICATE_TARGET_SAME_YEAR` in `4.1_2map_fullqa.xlsx`) | 2+ `history_qa` rows **from the same year** mapped to the same `current_qa`. *Note: Different years mapping to the same `current_qa` is valid.* | Open **`data/4.1_2map_fullqa.xlsx`**:<br/>1. **Extra/retired item:** Keep 1 true 1-to-1 match in `qa_map.xlsx`, leave colliding rows **blank**.<br/>2. **Uncollapsed prior-year single-select levels:** Combine inside the source history file first only if identical `total_n` (sum `count`, recompute `percent`); otherwise leave blank. |
| **Stage `4.1_1` error: duplicate `(year, history_qa)` in source** | Source `HISTORY_FILE` has duplicate rows in the same year (often demographic-expanded `4.4full_pct.xlsx` / `7.1tableau.xlsx`). | Use an overall-by-year summary file (such as last year's `data/4.3merged.csv`), or deduplicate first. |
| **`ERROR: INVALID_MAPPED_CURRENT_QA`** or **duplicate `history_qa` in `QA_MAP_FILE`** | Target not in `data/4.0current.xlsx`, or duplicate `history_qa` rows in `qa_map.xlsx`. | Follow `suggestion` in `4.1_2map_fullqa.xlsx` to fix exact verbatim string (or leave blank) and remove duplicates. |
| **Stage `4.2` error: historical percentage outside `[0, 1]`** | Rates stored as bare numbers like `56` instead of `0.56` or `"56%"`. | Divide by 100 (`0.56`) or format with `%` (`"56%"`) and re-run. |
| **Stage `4.3` error: duplicate `(question, answer, year)`** | `HISTORY_FILE` contains current year, or `YEAR` in `0_0filepath.py` wasn't updated. | Confirm integer `YEAR` in `0_0filepath.py` or remove current-year rows from `HISTORY_FILE`. |

</details>

---

### Step 5–8: Export Tableau Tables, Grouped Chart Books & Auto-Draft Reports (`5.*`–`8.*`, `output/`)

```bash
survey run --through 7    # Step 5–7: export output/7.1tableau.xlsx (MASK_N=5 + Wilson CI + Fisher + BH-FDR) & output/7.2group_effects.xlsx (Δpp + 95% CI + OR)
survey run --through 8    # Step 8: APA N=/n= sorted PNGs + multi-item Δpp Forest Plots + two-part report_for_siggroup.docx + Step 9/10 drafts
survey status             # Inspect completed milestones, last execution log, pending Needs Review majors & next step
```

- **What Steps 7–8 produce automatically** (`CHARTS = True`, `AUTO_CHART_DEMO_GROUPS = True`, `FOREST_PLOT = True`, `CHART_DOC = True` by default):
  - **Stage 7 Tables:** `output/7.1tableau.xlsx` (privacy mask `MASK_N = 5`, 95% Wilson CIs, chi-square/Fisher exact + BH-FDR `q_value_fdr`) and **`output/7.2group_effects.xlsx`** (3-sheet subgroup effect-size workbook: `diff_pp` + 95% Newcombe-Wilson CI, BH-FDR `q_value_fdr`, Haldane-Anscombe OR, optional G-computation covariate adjustment, and `Unstable / Small n` guardrails).
  - **Overall, trend & two-part `siggroup` chart books:** `output/overall/`, `output/year/` (recent 5 years via `HISTORY_RECENT_YEARS = 5`), **`output/siggroup/_forest/`** (multi-item `Δpp` + 95% CI Forest Plots), **`output/siggroup/report_for_siggroup.docx`** (**Part 1: Executive Forest Plot Overview** + **Part 2: Selected Subgroup Breakdowns** passing `SIGGROUP_RULE = "both"` & `n >= 10`), and per-group folders `output/siggroup/<group>/`.
  - **Step 9/10 Starter Kit (100% pure Python):** `output/9.0_report_draft.ipynb` (embeds `Δpp [95% CI]` highlights & forest plots; auto-populates `src/9pdf/9.1_2dynamic.ipynb` if untouched), `data/9.0_ai_report_prompt.txt`, and `data/10.0_ai_ppt_prompt.txt`.
- **Next:** Spot-check key numbers in `output/7.1tableau.xlsx`, `output/7.2group_effects.xlsx`, and Word chart books. If Tableau + chart books are your deliverables, you are done; otherwise proceed to **Step 9–11**.

<details>
<summary><strong>Click to expand: Group Comparison Analysis Guide (Significance &amp; Practical Tests → Grouped Chart Books &amp; <code>SIG_CHARTS_ONLY</code>)</strong></summary>

1. **Enable statistical & practical significance and clean labels in `src/0.setup/0_7tableau.py`** (`TEST_GROUPS`, `PRACTICAL_GROUPS`, `INCLUDE_GROUPS`, and `GROUP_LABELS` are all **case-, underscore-, and space-insensitive**—writing `"class"`, `"Class"`, `"res_comm"`, `"Res Comm"`, or `"Res comm"` all match reliably even after Step 6.5 title/space formatting):
   ```python
   from helperfunction import MASK_N, WILSON_UNSTABLE_PP, USE_FISHER_FALLBACK, USE_DEFAULT_GROUP_LABELS

   # 1) Statistical significance: "auto" tests every non-Overall/Year group automatically
   #    (switch to an explicit list if any group has non-mutually-exclusive categories).
   #    Auto-excludes masked tiny cells (total_n < MASK_N); runs chi2 when all observed & expected >= 5,
   #    and automatically falls back to Fisher's exact (fisher_exact / fisher_mc) otherwise.
   TEST_GROUPS = "auto"          # Or explicit list: ["class", "gender", "res_comm", "school"]

   # 2) Practical difference: "auto" computes max-minus-min pp gap across unmasked subgroups (>=3/5/10pp -> ' / '' / ''')
   PRACTICAL_GROUPS = "auto"

   # 3) Export filter & Tableau display labels (defaults map class->Class Level, res_comm->Residency, school->School / College, etc.)
   INCLUDE_GROUPS = []
   GROUP_LABELS = {}             # Add only custom overrides, e.g. {"first gen status": "First-Gen Status"}
   ```
   > After `survey run --through 7`, inspect **`output/7.1tableau.xlsx`**: check `group_sec`, `group_detail`, `total_n`, `percent_txt` (`masked` when `< MASK_N`), `wilson_ci_txt` / `unstable_ci`, `test_method` (`chi2` / `fisher_exact` / `fisher_mc`), `p_value`, `statistical significance` (`p < 0.001` / `p < 0.01` / `p ≥ 0.01` / `Not tested`), `range_pp`, and `practical significance`.
2. **Review subgroup effect sizes (`output/7.2group_effects.xlsx`) and the two-part `output/siggroup/report_for_siggroup.docx`:**
   - **Stage 7.2 (`output/7.2group_effects.xlsx`):** Automatically computes percentage-point differences (**`Δpp` + 95% Newcombe-Wilson CI**), two-sided `p_value`, **BH-FDR `q_value_fdr`**, and **Haldane-Anscombe corrected Odds Ratios** across official Step 2.1 roster demographics (`SIGGROUP_SOURCE = "roster_only"` by default; set `"all"` to include all `demo_*` groups), automatically blocking `demo_* × demo_*` mirror duplicates (`SIGGROUP_BLOCK_DEMO_CROSS = True`). Reference groups are chosen automatically (binary → largest `n`; ordinal such as Class Level → first level; nominal such as School → **One-vs-Rest**), and small-sample or separated models are flagged `Unstable / Small n`. Set `FOREST_ADJUST_COVARIATES = True` (or a list of covariate columns) in `0_7tableau.py` to switch to G-computation covariate-standardized `Δpp`.
   - **Stage 8 (`survey run --through 8`):** Enforces APA/IR sample-size notation (**uppercase `(N=...)`** for full-sample `Overall`/`Year`; **lowercase `(n=...)`** for demographic subgroups; optional `SHOW_COUNT_ON_BAR = True` formats differing-denominator bar labels as `(count/total_n)` without ever conflating numerators with `n=`), unified global chart sorting before pagination/2-column splits (inherent order preserved for Year, Class Level, `ANSWER_ORDER`, and Step 5.3 buckets; unordered items descending by Overall / latest Year / largest-`n` subgroup; full ~100% stacked distributions sorted ascending by tail anchor such as `Never`), and clean multi-tier outputs:
     - `output/overall/` + `output/overall/report_for_overall.docx`
     - `output/year/` + `output/year/report_for_year.docx` (default recent 5 years)
     - **`output/siggroup/_forest/`**: Publication-grade multi-item **Forest Plots** (`FOREST_EFFECT_METRIC = "diff_pp"` default; optional `"or"`), highlighting significant gaps in deep navy with right-aligned `Δpp [95% CI]` annotations.
     - **`output/siggroup/report_for_siggroup.docx`**: **Two-part master Word chartbook** — **Part 1: Executive Forest Plot Overview** (summary table + multi-item forest plots across official roster demographics) followed by **Part 2: Selected Subgroup Breakdowns** (only items passing strict `SIGGROUP_RULE = "both"`).
     - **`output/siggroup/<group>/`**: Per-group selected breakdown PNGs & chartbooks, automatically linked in `output/9.0_report_draft.ipynb` and Step 9/10 AI prompts.
3. **Customize significance criteria, forest plots, or plot all items:**
   - Default **`SIGGROUP_RULE = "both"`** requires **statistical significance (`p < 0.05`, or BH-FDR `q < 0.05` when `SIGGROUP_USE_FDR = True`) AND practical difference `>= 10pp`** with independent subgroup sample-size floor **`SIGGROUP_MIN_SUBGROUP_N = 10`** (Tableau privacy masking `MASK_N = 5` remains unchanged). Switch to `"either"`, `"stat"`, or `"practical"` in `0_8viz.py`, or set `SIG_CHARTS_ONLY = []` to plot all items.

</details>

---

### Step 9–11 (Optional): One-Click Formal Reports, Executive Slides & Qualitative Synthesis (`src/9pdf/`, `src/10ppt/`, `src/11qual/`)

> **System tool prerequisite:** Rendering PDF/DOCX/PPTX in Steps 9–10 requires **Quarto** (plus LaTeX / TinyTeX for PDF). Without Quarto, deliver Step 8's pure-Python Word chart books (`report_for_<group>.docx`).

**Choose either ultra-simple workflow (zero manual image-path hunting or number copying):**

1. **Route A (Fastest · Zero-AI instant draft report):**
   - Step 8 already pre-populated `src/9pdf/9.1_2dynamic.ipynb` with exact chart paths and verified numbers (also backed up at `output/9.0_report_draft.ipynb`).
   - Set `REPORT_FORMATS = ("docx", "pdf")` in `src/0.setup/0_0filepath.py` and run `survey run --through 9` → instant report in `output/`.
2. **Route B (Executive-Ready · AI exports drop-in `.ipynb` files directly):**
   - **Step 9 Formal Report:** Upload **`data/9.0_ai_report_prompt.txt`** to an AI assistant → download **`9.1_2dynamic.ipynb`** into **`src/9pdf/`** → set `REPORT_FORMATS = ("docx", "pdf")` in `0_0filepath.py` → run **`survey run --through 9`**.
   - **Step 10 Executive PPTX:** Upload **`data/10.0_ai_ppt_prompt.txt`** to an AI assistant → download **`10.1dynamic.ipynb`** into **`src/10ppt/`** → set `SLIDES = True` in `0_0filepath.py` → run **`survey run --through 10`**.
   - **Step 11 Qualitative Integration (Optional):** Summarize anonymized quotes from `data/1.2qual.csv` in `src/11qual/11.1_1rawtx.txt` → fold into both `.ipynb` notebooks → re-run **`survey run --through 10`** for final deliverables.

<details>
<summary><strong>Click to expand: Step 9–11 Detailed Reference (Manual Edits, PPT <code>slides</code> Schema &amp; Step 11 De-Identification)</strong></summary>

- **Step 9 Manual Edits & Brand Overrides:**
  - Keep figure paths relative to `src/9pdf/`: `![](../../output/<group>/<filename>.png)`.
  - Once you edit `src/9pdf/9.1_2dynamic.ipynb`, future `--through 8` runs **never overwrite** it (they only refresh `output/9.0_report_draft.ipynb`).
  - PDF rendering auto-prefers `local_overrides/assets/IR.png` and `report.tex` (per-project override: `PDF_TEMPLATE` / `PDF_LOGO` in `step_options.py`).
- **Step 10 Manual Edits (`src/10ppt/10.1dynamic.ipynb`):**
  - Keep the code cell pure Python literals (`ast.literal_eval`—no imports or f-strings); `image` is relative to `output/` (`""` for text-only slides):
    ```python
    survey_title = "2026 Student Experience Survey"
    author = "Office of Institutional Research"
    author_email = "ir@university.edu"
    slides = [
        {
            "title": "Advising satisfaction rose 6pp",
            "points": [
                "62% satisfied overall (N = 310), up from 56% in 2025.",
                "Opportunity: Sophomore satisfaction trails at 50%.",
                "Action: Expand peer advising outreach before spring registration.",
            ],
            "image": "year/regular_1_Advising_satisfaction.png",
        },
    ]
    ```
  - Auto-prefers `local_overrides/assets/reference.pptx` (per-project override: `REFERENCE_PPTX` in `step_options.py`).
- **Step 11 Qualitative Comment Workflow (Human + AI-Assisted):**
  1. List quantitative findings needing "why" context in `src/11qual/11.1_1rawtx.txt`.
  2. Search matching open-ended columns in **`data/1.2qual.csv`** (each column is compacted independently—**row numbers do not represent respondent IDs**). Summarize themes and quotes into `11.1_1rawtx.txt`, strictly stripping names, emails, or identifying subgroup combinations.
  3. Fold verified qualitative paragraphs into `9.1_2dynamic.ipynb` and `10.1dynamic.ipynb` (removing redundant "gather future feedback" action items) and re-run `survey run --through 10`.

</details>

---

### Step 12 (Optional): Student-Level Regression Prep & Retention Modeling (`12.*`, `output/12_*`)

After running at least **Step 1–3**, use the two-round workflow to export one-row-per-student **`output/12_student_regression_ready.xlsx`** (reads uncollapsed `1.2quan.csv` automatically to preserve full Likert variance):

```bash
survey reg-prep   # Round 1: review Encoding_Audit / PCA_Loadings / output/12_reg_prep_guide.txt draft
                  # Round 2: confirm cleanly named REG_COMPOSITES in step_options.py & re-run (~1s; verify α & VIF < 5)
```

<details>
<summary><strong>Click to expand: Step 12 Two-Round Guide, Workbook Sheets &amp; Python Left-Join Logistic Regression Template</strong></summary>

1. **Round 1 inspection (`output/12_student_regression_ready.xlsx`):**
   - `Encoding_Audit`: verify numeric scale direction (add stress/concern items to `REG_REVERSE_ITEMS`; custom text scales to `REG_SCALE_MAP`).
   - `PCA_Variance` & `PCA_Loadings`: verify **KMO** (≥ 0.60), **Bartlett p** (< 0.05), and Varimax-rotated loadings.
   - `High_Corr_Pairs` & `Dimension_Reliability`: identify redundant pairs ($|r| \ge 0.70$) and review **Cronbach's α** (≥ 0.70 strong).
2. **Round 2 finalization in `step_options.py` (then re-run `survey reg-prep`):**
   ```python
   REG_COMPOSITES = {
       "dim_academic_support": ["Advising satisfaction", "Faculty availability", "Course quality"],
       "dim_campus_belonging": ["Sense of belonging", "Peer connection", "Campus community"],
   }
   REG_REVERSE_ITEMS = ["Financial stress concern"]
   REG_KEEP_STANDALONE = ["Weekly study hours", "Overall satisfaction"]
   ```
   Confirm predictors show **VIF < 5** in `Variable_Dictionary`.
3. **Minimal Python Left-Join + Odds Ratio Logit Template:**
   ```python
   import numpy as np, pandas as pd, statsmodels.formula.api as smf

   enroll = pd.read_excel("enrollment_retention_2026.xlsx", dtype={"ppid": str})
   survey = pd.read_excel("output/12_student_regression_ready.xlsx", sheet_name="Student_Features", dtype={"ppid": str})
   enroll["ppid"], survey["ppid"] = enroll["ppid"].str.strip(), survey["ppid"].str.strip()

   df = enroll.merge(survey, on="ppid", how="left", validate="one_to_one")
   df["survey_responded"] = df["survey_completion_rate"].notna().astype(int)

   resp = df.loc[df["survey_responded"] == 1].dropna(subset=["retained_next_fall", "dim_academic_support", "hs_gpa"])
   m = smf.logit("retained_next_fall ~ dim_academic_support + dim_campus_belonging + hs_gpa + first_gen", data=resp).fit()
   print(pd.DataFrame({"OR": np.exp(m.params), "p": m.pvalues}).round(3))
   ```

</details>

<details>
<summary><strong>Click to expand: Connecting to Full Downstream Retention Modeling (<code>examples/retention_modeling/</code>)</strong></summary>

1. Place your official Enrollment / GPA / Retention table in **`examples/retention_modeling/data/`**.
2. Point `SURVEY_SOURCES` in **`examples/retention_modeling/config.py`** to `../2026_student_survey/output/12_student_regression_ready.xlsx`:
   - **Longitudinal waves of the same survey:** use the **same `prefix`** (stacks vertically on `(ppid, cohort_year)`).
   - **Multiple distinct surveys in the same year:** use **different `prefix`** values (merges horizontally with automatic prefixes).
3. Run pre-flight check and full 6-step modeling (non-response bias → 5-fold stratified LASSO CV → OR/AME/VIF logit → covariate-standardized school comparisons):
   ```bash
   python examples/retention_modeling/run_retention.py --check
   python examples/retention_modeling/run_retention.py
   ```

</details>

---

<details>
<summary><strong>Click to expand: Pre-Delivery QA &amp; Privacy Checklist</strong></summary>

- [ ] **Step 0:** Fixed integer `YEAR`; ran `survey inspect` and `survey check` with zero `[FAIL]` items.
- [ ] **Step 1–3:** Reviewed `1.1_0`–`1.4_0`, `2.1_2_0`, `3.0_0` prep workbooks; verified `dropped_to_na_n` in `1.3_0recode_prep.xlsx` (non-applicable options excluded from denominators) and zero `ERROR: PARTIAL_BINARY_RECODE`; verified deduplicated `N`.
- [ ] **Step 4** (if using history): Complete `QA_MAP_FILE`, zero same-year collisions, expected year range.
- [ ] **Step 5–8:** Verified `local_overrides/major_to_school.xlsx` has no unverified `Needs Review` rows; spot-checked `output/7.1tableau.xlsx` (`n < MASK_N` masked), `output/7.2group_effects.xlsx` (`Δpp [95% CI]`, `Unstable / Small n`), APA `N=`/`n=` labels, and two-part `output/siggroup/report_for_siggroup.docx`.
- [ ] **Step 9–11** (if rendering reports/slides): All cited numbers match `7.1tableau.xlsx`; open-ended quotes de-identified (no names, emails, or identifying subgroup combinations).
- [ ] **Step 12** (if modeling): Verified `Encoding_Audit` direction, `Dimension_Reliability` (α), and `Variable_Dictionary` (VIF < 5); merged using `dtype={"ppid": str}` and `how="left", validate="one_to_one"`.

</details>

---

## Python API Usage (Jupyter Notebook / Scripts)

```python
import pandas as pd
import survey_assess as sa

# A. Orchestrate an entire project programmatically
sa.inspect_raw("./2026_student_survey")
sa.check_project("./2026_student_survey")
sa.run_pipeline("./2026_student_survey", through=8)
sa.run_reg_prep("./2026_student_survey")

# B. Call statistical & dimensionality-reduction helpers directly on any DataFrame
lo, hi = sa.wilson_ci_bounds(8, 10)
print(f"8/10 Wilson 95% CI: {lo:.1%}–{hi:.1%}")

df = pd.read_excel("raw.xlsx", dtype=object)
encoded, audit, meta = sa.encode_student_responses(df, id_col="ppid", year=2026)
res = sa.explore_dimension_reduction(encoded, meta["encoded_item_cols"])
print(res["pca_loadings"].head())
```

---

## Customization & Shared Defaults (Single-Repo + Gitignored `local_overrides/`)

Precedence is strictly **Project `src/0.setup/` & `step_options.py` > `local_overrides/` (all projects on this machine, never pushed to Git) > `helperfunction/` shared defaults**:

| Customization Goal | Recommended Local Override (Gitignored) | Per-Project Alternative |
|---|---|---|
| **PDF Report Logo & LaTeX Template** | `local_overrides/assets/IR.png` (and optional `report.tex`) | `PDF_TEMPLATE` / `PDF_LOGO` in `step_options.py` |
| **PowerPoint Slide Master** | `local_overrides/assets/reference.pptx` | `REFERENCE_PPTX` in `step_options.py` |
| **Institutional Recode Rules & Persistent Map** | **`local_overrides/recode_map.xlsx`** (no-code Excel) or `local_overrides/recode_rules.py` | `RECODE_MAP_FILE` / `RECODE` in `0_1.3recode_options.py` |
| **Private Internal Notes & Prompts** | `local_overrides/notes/` (never tracked by Git) | Public neutral notes live in `helperfunction/` |
| **Grow Persistent Major-to-School & Program Group Map** | Append-only institutional master in `local_overrides/major_to_school.xlsx` (gitignored, constrains guessing to your schools, auto-appends new curricula as `Needs Review`, supports two-tier `program_group`); generic fallback in `helperfunction/0.setup/major_to_school.csv` | `LOOKUP_FILE` in project `src/0.setup/0_2population.py` |
| **Extend Default Answer & Group Display Orders** | `ANSWER_ORDER` / `GROUP_ORDER` / `SUBANSWER_ORDER` in `helperfunction/0.setup/0_5.1nameOrder_sec.py` (instant under `-e`) | Comment out import in project `0_5.1nameOrder_sec.py` and override |
| **Override Any Single Pipeline Step** | Create `src/<step_path>.py` in a project defining `def run(p): ...` | Runs automatically with a `[local]` tag |

> `.gitignore` already excludes `local_overrides/*` (keeping only `README.md` and `recode_rules.example.py`) and `examples/**/data|output/*`. Check `git status -uall` before pushing and never run `git add -f` on private folders.

<details>
<summary><strong>Click to expand: Per-Project Standalone Settings Cheat Sheet (Customize ONE survey without affecting others)</strong></summary>

| Standalone Customization Need | Project File to Edit | Example Setting |
|---|---|---|
| **Override any shared imported constant** (mask threshold, answer order, label shortening, dedup keep) | Matching `src/0.setup/0_*.py` | Comment out `from helperfunction import ...` and assign a literal: `MASK_N = 10`, `SHORTEN_ANSWERS = False`, `DEDUP_KEEP = "first"`. |
| **Keep raw uncollapsed Likert scale on 1–2 items only** | `src/0.setup/0_1.3recode_options.py` | Keep `USE_DEFAULT_RECODE = True` and set `RECODE_EXCLUDE = ["Overall satisfaction"]`. |
| **Override recode for ONE item / exempt Auto-NA value** | `src/0.setup/0_1.3recode_options.py` | `RECODE_BY_QUESTION = {"Question": {"Acceptable": "Yes"}}`, `RECODE_MAP_FILE = "recode_patch.xlsx"`, or `NA_KEEP_VALUES = ["Unsure"]`. |
| **Filter historical years for this project only** | `src/0.setup/0_4history.py` | `HISTORY_RECENT_YEARS = 3` (recent 3 years incl. current) or `HISTORY_EXCLUDE_YEARS = [2022]`. |
| **Control chart groups / significant-only charts / Word page breaks** | `src/0.setup/0_8viz.py` | `AUTO_CHART_DEMO_GROUPS = False`, custom `CHART_GROUPS`, `SIG_CHARTS_ONLY = ["class_level"]`, `CHART_DOC_PAGE_BREAK = True`. |
| **Multi-sheet Excel, custom ID pattern, or sparse-row threshold** | `0_0filepath.py`, `0_1.1kept_col.py` | `SHEET = "Sheet2"`, `PPID_VALUE_PATTERN = r"^U\d{7}$"`, `MIN_ROW_VALUES = 2`. |
| **Per-project PDF template, logo, or PowerPoint master** | Root `step_options.py` | Set `PDF_TEMPLATE`, `PDF_LOGO`, or `REFERENCE_PPTX`. |

</details>

<details>
<summary><strong>Click to expand: Shared <code>helperfunction/0.setup/</code> Defaults Cheat Sheet (Edit once under <code>-e</code>, applies everywhere)</strong></summary>

| Shared Default to Update Globally | File (in `helperfunction/0.setup/`) | Key Variables |
|---|---|---|
| ID regex, sparse row/col thresholds, metadata drops | `0_1.1kept_col.py` | `PPID_VALUE_PATTERN`, `MIN_ROW_VALUES`, `MIN_COL_VALUES` |
| Open-ended max length threshold | `0_1.2name_qual.py` | `MAX_ANSWER_LENGTH` |
| Shared recode rules, drop-in `RECODE_MAP_FILE="auto"` & Adaptive Auto-NA | `0_1.3recode_options.py` | `USE_DEFAULT_RECODE`, `RECODE_MAP_FILE`, `FIS_RULES`, `USE_AUTO_NA`, `DEFAULT_NA_PATTERNS` |
| Roster defaults, strict institutional schools, append-only major map & `program_group` | `0_2population.py` | `USE_POP_DEFAULTS`, `STRICT_INSTITUTIONAL_SCHOOLS`, `AUTO_APPEND_MAJOR_MAP`, `INCLUDE_PROGRAM_GROUP`, `PROGRAM_GROUP_MIN_N` |
| Unchecked-as-No / auto options / dedup keep | `0_3.0setup_questions.py` | `FILL_UNCHECKED`, `AUTO_OPTIONS`, `DEDUP_KEEP` |
| Default history year range, exclusions & drop-in `QA_MAP_FILE="auto"` | `0_4history.py` | `QA_MAP_FILE`, `HISTORY_RECENT_YEARS`, `HISTORY_EXCLUDE_YEARS` |
| Global answer, group & subanswer display orders | `0_5.1nameOrder_sec.py` | `ANSWER_ORDER`, `GROUP_ORDER`, `SUBANSWER_ORDER` |
| Context-safe answer shortening | `0_6.2renameRegp_Q.py` | `SHORTEN_ANSWERS` |
| Privacy mask, Wilson CI, Fisher fallback, siggroup & forest modeling | `0_7tableau.py` | `MASK_N`, `WILSON_UNSTABLE_PP`, `USE_FISHER_FALLBACK`, `SIGGROUP_SOURCE`, `SIGGROUP_MIN_SUBGROUP_N`, `SIGGROUP_USE_FDR`, `FOREST_ADJUST_COVARIATES` |
| Grouped charts, APA N=/n=, sorting, forest plots & Word chart books | `0_8viz.py` | `SIGGROUP_RULE`, `SHOW_COUNT_ON_BAR`, `STACKED_FULL_SORT_MODE`, `FOREST_PLOT`, `FOREST_EFFECT_METRIC`, `CHART_DOC`, `SIGGROUP_DOC` |

</details>

<details>
<summary><strong>Click to expand: Complete Repository Directory Tree (<code>survey_assess/</code>, <code>helperfunction/</code>, <code>local_overrides/</code>, <code>examples/</code>)</strong></summary>

```text
survey-assess/
├── survey_assess/                  # Installable CLI (`survey`) & high-level Python API
│   ├── cli.py                      # Entrypoint: new, inspect, check, run, reg-prep, status, demo, list
│   ├── project_ops.py              # Scaffolding, raw profiling, preflight checks & synthetic demo generator
│   └── templates/
│       └── survey_analysis_template/  # Thin-shell project skeleton copied by `survey new`
├── helperfunction/                 # Shared 12-stage analytics engine & institutional defaults
│   ├── pipeline.py                 # Unified stage orchestrator (supports [local] single-step overrides)
│   ├── 0.setup/                    # Shared defaults (ANSWER_ORDER, MASK_N, recode & Auto-NA rules)
│   ├── 1.contact_Collect/ ... 7.tableau/  # Cleaning, audits, roster merge, pct engine, masking, Wilson & Fisher
│   ├── 8.pdf_viz/ 9pdf/ 10ppt/ 11qual/    # Altair charts, Word books, auto draft/AI prompts & Quarto renderers
│   ├── 12.reg_prep/                # Student-level Likert encoding, Varimax PCA, Cronbach's α & VIF export
│   └── add/                        # Standalone Bayesian & covariate-adjusted survey methodology templates
├── local_overrides/                # Gitignored private institutional branding, recode_map & internal notes
├── examples/
│   └── retention_modeling/         # Downstream 6-step retention modeling template (excluded from pip wheel)
├── tests/                          # Pytest test suite covering CLI, Python API, audits & charts
├── docs/assets/                    # Banner & real synthetic demo charts for documentation
├── pyproject.toml                  # PEP 621 package metadata & extras ([viz], [modeling], [all], [dev])
└── CONTRIBUTING.md                 # Development workflow, testing & release checklist
```

</details>

---

## FAQ & Troubleshooting

1. **After a major upgrade to `survey-assess`, do I need to delete and recreate existing survey projects with `survey new`?**
   **Usually no.** Thin-shell projects automatically run the latest `helperfunction` engine, diagnostic workbooks, and shared defaults after `git pull` (editable `-e` install) or `pip install --upgrade`. To customize a newly added option (e.g., `HISTORY_RECENT_YEARS = 3`, `RECODE_MAP_FILE`, `NA_KEEP_VALUES`), simply add that line to the matching `0_*.py` file; or migrate a legacy project cleanly via `survey new <new_name> --template <old_dir> --raw <raw_file> --year <year>`.
2. **We extended survey fielding and got updated raw data, or our Excel file has multiple sheets—what should I do?**
   For multi-sheet Excel files, set `SHEET = "Sheet2"` (or a 0-based index) in `0_0filepath.py`. For updated raw data, replace the file in `data/` (or update `RAW_FILE`) and re-run `survey run --through 8`—all tables and PNGs refresh while preserving your rules and history map.
3. **Why are `Not Applicable` / `<strong>Not Applicable</strong>` automatically excluded from denominators? What if I want to keep `Unsure` in the denominator?**
   Step 1.3 strips cell HTML and converts non-substantive options (`Not Applicable`, `N/A`, `Does not apply`, `Prefer not to say`, `Don't know`, `Unsure`) to `NA` (tracked in `dropped_to_na_n` inside `1.3_0recode_prep.xlsx`), while keeping `"None"`, `"No"`, `"Never"`, `"0"`, and 5-point `"Neutral"` in the denominator. Exempt any specific option via `NA_KEEP_VALUES = ["Unsure"]` in `0_1.3recode_options.py`.
4. **Why is there no `.docx` chart book after `--through 7`? Will re-running Step 8 delete my `.docx` files?**
   PNGs, Word chart books (`output/<group>/report_for_<group>.docx`), and Step 9/10 starter drafts/prompts are generated in **Step 8** (`survey run --through 8`; only minimal core installs need `pip install "survey-assess[viz]"`). With `CLEAR_OLD_CHART_IMAGES = True`, re-running Step 8 deletes **only** stale `.png`/`.jpg`/`.jpeg` files and never deletes `.docx`, `.xlsx`, or `.pdf`.
5. **How do I skip slow chart rendering while iterating on cleaning, roster, or history rules?**
   Run `survey run --through 1`, `--through 4`, or `--through 7` (finishes in seconds), run `survey reg-prep` (~1s) for Stage 12, or temporarily set `CHARTS = False` in `0_0filepath.py`.
6. **How do I verify which version/path of `survey-assess` is active, or perform a clean upgrade?**
   ```bash
   pip show survey-assess && which survey
   python -c "import survey_assess as sa, helperfunction as hf; print('version:', sa.__version__); print('pkg:', sa.__file__); print('helper:', hf.__file__); print('overrides:', hf.describe_active_local_overrides())"
   ```
   To cleanly replace an older installation, run `pip uninstall -y survey-assess` and reinstall.

<details>
<summary><strong>Click to expand: More FAQs (Privacy, Leading Zeros, Likert Folding, Wilson/Fisher, VIF, Quarto, Qualtrics, Multi-Year Retention)</strong></summary>

7. **Will running `survey` or `run_retention.py --demo` accidentally commit real student data to GitHub?**
   No—root and project `.gitignore` files exclude `data/*`, `output/*`, `examples/**/data|output/*`, and `local_overrides/*`. Never run `git add -f` on student PII, and always de-identify open-ended comments before sharing externally.
8. **My student IDs (`ppid`) have leading zeros (e.g., `001042`) or Excel reads them as `10042.0`—will roster merges drop matches?**
   No silent mismatches: `survey-assess` reads CSV IDs as text, strips whitespace and trailing numeric `.0` floats during roster merges while strictly preserving leading zeros (`"001042.0"` → `"001042"`), and raises `WARN: LEADING_ZERO_MISMATCH` in `data/2.1_2_0merge_gp_prep.xlsx` if one source file already lost leading zeros in Excel. `12_student_regression_ready.xlsx` also enforces text cell formatting (`@`); when opening CSVs manually in Excel, import ID columns as Text.
9. **Why does Step 1 collapse my 1–6 Likert items to binary labels? Does that affect Step 12?**
   Default `USE_DEFAULT_RECODE = True` produces clean executive percentages and consistent multi-year trends; add any item you want uncollapsed to `RECODE_EXCLUDE`. Step 12 reads pre-recode `1.2quan.csv` (`REG_USE_RAW_LIKERT = True`), preserving full Likert variance.
10. **Why do some rows show `masked` and `fisher_mc` in `7.1tableau.xlsx`?**
    Subgroups with `total_n < MASK_N` (default `5`) are masked and excluded from significance tests so tiny cells never block larger-group comparisons. Whenever any unmasked observed or expected count is `< 5`, Step 7 automatically falls back from chi-square to Fisher's exact test (`fisher_exact` for 2×2, `fisher_mc` for R×2).
11. **Why did Step 12 flag `High (VIF ≥ 5)` on `survey_completion_rate` or `multi_cnt_*`?**
    When all respondents finish single-select items and missingness varies only across multi-selects, the two can be collinear. Review `Variable_Dictionary` before modeling and adjust `REG_EXCLUDE_COLS` / `REG_COMPOSITES`.
12. **Do I need Quarto or LaTeX installed to use `survey-assess`?**
    No. Steps 1–8 (including PNGs, Word `.docx` chart books, and auto-generated report drafts/AI prompts), Step 12, and `examples/retention_modeling/` run 100% in Python. Only rendering formal PDF/DOCX/PPTX in Steps 9–10 invokes Quarto (plus LaTeX for PDF).
13. **Does `survey-assess` work with Qualtrics as well as Alchemer?**
    Yes. `survey inspect` recognizes both Alchemer (`Option:Question`) and Qualtrics (`Question - Option` / `Question:Option`). Remove Qualtrics's extra second ImportId header row before placing files in `data/`.
14. **Can I merge multiple academic years AND multiple distinct surveys into `examples/retention_modeling/`?**
    Yes. In `examples/retention_modeling/config.py`, use the **same `prefix`** for longitudinal waves of one survey (stacked vertically) and **different `prefix`** values for distinct surveys in the same year (merged horizontally), always left-joining onto the official Enrollment/Retention table.
15. **How do I update shared rules once and have all my projects inherit the change?**
    Install in editable mode (`pip install -e ".[all,dev]"`). Edits to `helperfunction/0.setup/` or rows added to `local_overrides/recode_map.xlsx` apply immediately to every project on your machine.

</details>

---

## Contributing, Feature Requests & Support

- Found a bug or have a question? Please open an issue via [GitHub Issues](https://github.com/ZhouLinli/survey-assess/issues).
- Want to request a feature or contribute code? See [CONTRIBUTING.md](CONTRIBUTING.md) and our GitHub issue/PR templates.

---

## Citation

If you use `survey-assess` in institutional assessment reports, conference presentations (AIR, NEAIR, etc.), or academic publications, please cite:

```bibtex
@software{zhou2026surveyassess,
  author       = {Zhou, Linli},
  title        = {survey-assess: End-to-End Institutional Research Survey Pipeline and Retention Modeling Toolkit},
  year         = {2026},
  version      = {1.6.0},
  url          = {https://github.com/ZhouLinli/survey-assess},
  license      = {MIT}
}
```

## License

Copyright © 2026 Linli Zhou. Released under the [MIT License](LICENSE).
