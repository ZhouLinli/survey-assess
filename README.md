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
<summary><strong>Minimal Core Install (Stages 1–7 & Stage 12 only, without charts or retention modeling)</strong></summary>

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
> - Need to verify your active version/path or cleanly upgrade? See [FAQ #7](#faq--troubleshooting).

---

## 10-Second Quick Demo

Try the entire pipeline immediately using 100% synthetic data—no institutional files required:

```bash
# 1) End-to-end synthetic survey (60 students: Likert, multi-select, numeric, open-ended + roster)
survey demo --dest ./demo_survey_run

# 2) Downstream multi-cohort retention modeling demo (600 synthetic students across 2 cohorts)
python examples/retention_modeling/run_retention.py --demo
```

### Real Output Preview: `output/7.1tableau.xlsx` (Stage 7)

Generated directly by `survey demo`—showing 95% Wilson intervals, instability flags, automatic Fisher exact fallback (`fisher_mc`), and privacy suppression (`masked` when `total_n < 5`):

| question | answer | group_sec | group_detail | total_n | percent_txt | wilson_ci_txt | unstable_ci | test_method | p_value |
|---|---|---|---|---:|---|---|---|---|---:|
| Advising satisfaction | Satisfied | Overall | Overall | 50 | 56% | 42%–69% | Unstable (>20pp) | not_tested | — |
| Faculty support satisfaction | Satisfied | Overall | Overall | 48 | 62% | 48%–75% | Unstable (>20pp) | not_tested | — |
| Advising satisfaction | Satisfied | Class Level | Sophomore | 16 | 50% | 28%–72% | Unstable (>20pp) | fisher_mc | 0.161 |
| Advising satisfaction | Satisfied | Class Level | Junior | 12 | 75% | 47%–91% | Unstable (>20pp) | fisher_mc | 0.161 |
| Advising satisfaction | Satisfied | Class Level | Non-Matriculant | 4 | **masked** | — | — | not_tested | — |

### Real Output Preview: `output/12_student_regression_ready.xlsx` (Stage 12)

One row per student (`Student_Features` sheet), paired with `Dimension_Reliability` (Cronbach's α = **0.94** for `dim_academic_support`, **0.93** for `dim_campus_belonging`) and `Variable_Dictionary` (VIF diagnostics):

| ppid | email | survey_year | survey_answered_n | survey_completion_rate | dim_academic_support | dim_campus_belonging | multi_cnt_campus_clubs | item_Weekly_study_hours |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `001001` | student1001@university.edu | 2026 | 10 | 1.00 | 3.6667 | 1.3333 | 3 | 13 |
| `001002` | student1002@university.edu | 2026 | 8 | 0.80 | 3.0000 | 2.6667 | 1 | 16 |
| `001003` | student1003@university.edu | 2026 | 7 | 0.70 | 3.6667 | 3.6667 | 0 | 11 |
| `001004` | student1004@university.edu | 2026 | 8 | 0.80 | 5.0000 | 3.0000 | 1 | 21 |

### Real Visual Outputs: Downstream Retention Modeling (`examples/retention_modeling/`)

Running `python examples/retention_modeling/run_retention.py --demo` stacks 2 synthetic cohorts (`N = 600`), evaluates non-response bias, runs 5-fold stratified LASSO cross-validation (**Full Cohort ROC-AUC improves from 0.618 → 0.697** when adding survey participation and dimensions), fits interpretable logistic regression (OR + AME + VIF), and produces covariate-standardized school comparisons:

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/assets/demo_roc_comparison.png" alt="Cross-Validated ROC Comparison" width="100%"><br/>
      <sub><strong>Nested CV ROC Comparison</strong> (M1 Baseline → M2 +Response → M3 +Survey LASSO)</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/assets/demo_odds_ratio_forest.png" alt="Odds Ratio Forest Plot" width="100%"><br/>
      <sub><strong>Interpretable Logistic Regression</strong> (Odds Ratios & 95% CIs)</sub>
    </td>
  </tr>
  <tr>
    <td colspan="2" align="center">
      <img src="docs/assets/demo_school_retention.png" alt="Raw vs Covariate-Adjusted School Retention" width="76%"><br/>
      <sub><strong>Cross-School Comparison</strong> (Raw Retention vs. G-Computation Covariate-Adjusted Retention)</sub>
    </td>
  </tr>
</table>

---

## Step-by-Step Operational Manual (Running Your Own Survey)

Follow an end-to-end **8-step linear workflow** from raw export to final reports, slide decks, qualitative integration, and retention modeling (Steps 5, 7, and 8 are optional per project):

```text
Step 1 Create Project → Step 2 Inspect & Configure Files → Step 3 Pre-Flight Check → Step 4 Clean & Finalize (Stages 1–3)
  → Step 5 (Optional) Add Historical Data (Stage 4) → Step 6 Tableau & Grouped Chart Books (Stages 5–8)
  → Step 7 (Optional) Reports, Slides & Qualitative Integration (Stages 9–11) → Step 8 (Optional) Regression Prep & Retention (Stage 12)
```

---

### Step 1: Create a Clean New Project

Run the command from **any directory** where you want to store your survey project:

```bash
# Option A: Brand-new survey (from the built-in minimal template)
survey new 2026_student_survey --raw path/to/raw_export.xlsx
cd 2026_student_survey

# Option B: Recurring annual survey (inherit prior-year rules + import raw data + lock year)
survey new 2027_student_survey \
  --template path/to/2026_student_survey \
  --raw path/to/2027_raw.csv \
  --year 2027
cd 2027_student_survey
```

- **Minimal skeleton:** ~25 files, zero boilerplate step scripts, backed by the shared `helperfunction` engine.
- **Important:** Always `cd` into the newly created project folder before running the commands below; if the target folder already exists, `survey new` aborts safely without overwriting files.

**Forgot `--raw`, `--year`, or `--template` when creating the project? Here is how to add them later:**
- **Forgot `--raw` (or swapping in an updated raw export):** Drop your `.xlsx` / `.csv` file into **`data/`**, open **`src/0.setup/0_0filepath.py`** and update `RAW_FILE = "your_export.xlsx"` (for multi-sheet Excel files, also set `SHEET = "Sheet2"`), then run `survey inspect && survey check`.
- **Forgot `--year` (or folder name uses a different year):** Open **`src/0.setup/0_0filepath.py`** and set `YEAR` to a fixed integer (e.g., `YEAR = 2026` instead of `date.today().year`).
- **Forgot `--template`:**
  - *No edits made in the new folder yet:* Delete the empty folder and re-run `survey new` with `--template`.
  - *Already added data or edits:* Scaffold a fresh sibling folder with `--template` (e.g., `2027_student_survey_v2`) and move your `data/` files over—or copy only the needed rule dictionaries (`RECODE`, `MULTI`, `SECTIONS`, `TEST_GROUPS`, and `step_options.py`) from last year's `src/0.setup/` into this year's matching files (**never overwrite this year's `0_0filepath.py`**).

<details>
<summary><strong>How <code>--template</code> works &amp; which annual files still need updates</strong></summary>

`--template` uses **"Fresh Package Skeleton + Whitelisted Rule Inheritance"** rather than blindly copying an old directory:
1. Builds the skeleton from the latest built-in template so parameters and docs always match your installed package version.
2. Statically parses 9 whitelisted rule files via Python AST (`0_1.1`, `0_1.2`, `0_1.3`, `0_3.0`, `0_5.1`, `0_6.2`, `0_7`, `0_8`, and `step_options.py`) without executing old code—inheriting only non-empty uppercase variables that exist in the new template, and never copying old `data/` or `output/`.
3. **Annual files to update for this year:** `0_0filepath.py` (if `--raw`/`--year` were omitted), `0_2population.py` (this year's `POP_FILE`), `0_4history.py` (`HISTORY_FILE`), and any newly added survey items—see the **Project File-by-File Manual** in Step 2 below.

</details>

---

### Step 2: Profile Your Raw Export & Configure Project Files

```bash
survey inspect
```

This read-only scan creates two helper files in `output/`:
- **`output/0_raw_profile.csv`:** Missing rates, unique counts, and sample values for every raw column.
- **`output/0_setup_draft.txt`:** Auto-detected `ID`, metadata drops, open-ended text items, numeric items, and multi-select groups.

Use both files together with the file-by-file reference below—**only edit files relevant to your survey** (everything else inherits shared defaults from `helperfunction`), then proceed to **Step 3**.

<details>
<summary><strong>Project File-by-File Manual (Every file in <code>src/0.setup/*</code>, <code>step_options.py</code>, and <code>src/9pdf–11qual</code> &amp; what to do)</strong></summary>

| File Path in Your Project | Stage | Purpose | What You Should Do (Action) |
|---|---|---|---|
| `src/0.setup/0_0filepath.py` | Global | Raw filename, year, ID key, and stage toggles | **Verify first:** confirm `RAW_FILE`, integer `YEAR`, and `ID`; enable `CHARTS` (`True` by default), `REPORT_FORMATS`, `SLIDES`, or `REG_PREP` when ready. |
| `src/0.setup/0_1contact.py` | 1 (Fielding) | *Optional:* generate non-respondent reminder lists during survey collection | Populate `CONTACT_ROSTER` / `CONTACT_RESPONSES` only during active survey fielding; leave `None` to skip. |
| `src/0.setup/0_1.1kept_col.py` | 1.1 Columns | Column selection, exclusions, and ID renaming | Use `0_setup_draft.txt` to set `RENAME` (e.g., map ID column to `ppid`), `EXCLUDE`, or `FIRST_QUESTION`; override `PPID_VALUE_PATTERN` if needed. |
| `src/0.setup/0_1.2name_qual.py` | 1.2 Split | Manual overrides for open-ended vs. quantitative routing | Usually leave empty (auto-detected); add columns to `QUAL_COLUMNS` or `QUANT_COLUMNS` only if Stage 1 misroutes an item. |
| `src/0.setup/0_1.3recode_options.py` | 1.3–1.5 Clean | Value recoding, duplicate stem renames, and display-logic suffixes | Set `RECODE` / `RECODE_BY_QUESTION`, `RECODE_EXCLUDE` (keep raw scales), `COLUMN_RENAME` (resolve duplicate stems), or `LOGIC_PATTERNS`. |
| `src/0.setup/0_2population.py` | 2 Roster | *Optional:* merge institutional demographic roster & grouping vars | Drop roster into `data/` and configure `POP_FILE`, `POP_KEY`, `SURVEY_KEY`, `POP_COLUMNS` (plus optional `GROUP_COLUMNS`, `LOOKUP_FILE`). |
| `src/0.setup/0_3.0setup_questions.py` | 3 Stats | Define multi-select groups and continuous numeric items (others auto-single) | Fill `MULTI` and `NUMERIC` using `0_setup_draft.txt` and Stage 1's `data/3.0numeric_candidates.csv`. |
| `src/0.setup/0_4history.py` | 4 History | *Optional:* connect prior-year summary table & QA mapping | Configure right after Stages 1–3 stabilize (see **Step 5**): set `HISTORY_FILE`, `HISTORY_LAYOUT = "auto"`, and `QA_MAP_FILE`. |
| `src/0.setup/0_5.1nameOrder_sec.py` | 5 Order | Group items into report `SECTIONS` and customize sort orders | Add keyword rules to `SECTIONS`; answer/group orders inherit shared defaults unless overridden. |
| `src/0.setup/0_6.2renameRegp_Q.py` | 6 Format | Shorten verbose question/answer labels via regex | Add `QUESTION_PATTERNS` or `ANSWER_PATTERNS` if labels wrap awkwardly in Tableau or charts. |
| `src/0.setup/0_7tableau.py` | 7 Tableau | Privacy masking, significance tests, and display group labels | Set `TEST_GROUPS` (mutually exclusive subgroups only), `PRACTICAL_GROUPS`, `GROUP_LABELS`; `MASK_N` defaults to `5`. |
| `src/0.setup/0_8viz.py` | 8 Charts | Grouped PNG charts, stale-image cleanup, and Word chart books | `AUTO_CHART_DEMO_GROUPS = True` and `CHART_DOC = True` by default; customize `CHART_GROUPS` or `SIG_CHARTS_ONLY` as needed. |
| `step_options.py` | 2/3/6–10/12 | Advanced step-level options (derived scores, positive rollups, PCA dims) | Leave defaults for standard surveys; edit `DERIVED_ITEMS`, `POSITIVE_ANSWERS`, `REG_COMPOSITES`, etc. when needed. |
| `src/9pdf/9.1_1rawtxt.txt` & `9.1_2dynamic.ipynb` | 9 Report | *Optional:* draft narrative notes & Quarto report source notebook | Edit after verifying Stage 8 charts, set `REPORT_FORMATS`, and run `survey run --through 9` (see **Step 7**). |
| `src/10ppt/10.1_1rawtxt.txt` & `10.1dynamic.ipynb` | 10 Slides | *Optional:* slide outline notes & structured `slides` list | Fill slide titles, bullets, and `output/` image paths, set `SLIDES = True`, and run `survey run --through 10` (see **Step 7**). |
| `src/11qual/11.1_1rawtx.txt` | 11 Qual | *Optional:* open-ended theme cards & anonymized quotes workspace | Summarize relevant comments from `data/1.2qual.csv`, fold them into Stage 9 & 10 notebooks, and re-render (see **Step 7**). |
| `CHECKLIST.md` / `REG_PREP_GUIDE.md` | QA / Stage 12 | Project QA & privacy checklist / Stage 12 regression prep manual | Check off before delivery; follow `REG_PREP_GUIDE.md` for two-round `survey reg-prep`. |

</details>

---

### Step 3: Run Pre-Flight Checks & Preview Execution Plan

Always validate syntax, types, and paths after editing configuration files:

```bash
survey check
survey run --dry-run --through 8
```

---

### Step 4: Clean & Finalize Current-Year Data (Stages 1–3)

Run Stage 1 first to verify cleaning/recoding, then run through Stage 3 so current-year question stems and response labels are finalized:

```bash
survey run --through 1    # Clean & split quant/qual; inspect data/1.2qual.csv, 1.2quan.csv & 3.0numeric_candidates.csv
survey run --through 3    # Roster merge, derived variables & all current-year percentages (before historical alignment)
```

#### Built-In Diagnostic Prep Checkpoints (`data/*_prep.xlsx`)

Before any high-risk cleaning, merging, or matching step executes, `survey-assess` automatically writes a diagnostic Excel checkpoint with **`ERROR` rows sorted to the top** and copy-pasteable **`suggestion`** fixes. Even if the next step halts on a configuration conflict, the prep table is already saved in `data/` for instant troubleshooting:

| Diagnostic Table (in `data/`) | Runs Before | What It Checks & Suggests (`flag` + `suggestion`) |
|---|---|---|
| **`1.1_0select_col_prep.xlsx`** | `1.1select_col` | Auto-detects `ppid` (`PPID_VALUE_PATTERN`, default `^P0000`), drops platform metadata (`Time Started`, `IP Address`, `Country`, `Is Manager`, `Job Title`, `Source`, etc.) & redundant IDs, and flags candidate `EXCLUDE` columns. |
| **`1.2_0qualquan_prep.xlsx`** | `1.2qualquan` | Full quant/qual routing audit (`decision`, `reason`, `unique_n`, `unique_ratio`); auto-routes write-in cues (`Please specify`, `self-describe`, `Write In`, `::`), long text, and arbitrary free-text to `1.2qual.csv` while protecting pure checkboxes & numeric items. |
| **`1.3_0recode_prep.xlsx`** | `1.3recode_value` | 3-sheet recode audit (`Column_Recode_Audit`, `Active_Rule_Sources`, `Active_Rules_Detail`); flags **incomplete binary recodes** (`ERROR: PARTIAL_BINARY_RECODE`, e.g., leftover `Acceptable`) and **uncollapsed ordinal scales** (`WARN: UNCOLLAPSED_SCALE`), and writes `data/1.3_0ai_recode_prompt.txt`. |
| **`1.4_0rename_col_prep.xlsx`** | `1.4rename_col` | Full `old_name` → `after_exact_rename` → `new_name` table with `sample_values`; flags duplicate cleaned stems (e.g., two `"Other"` columns) or empty stems with ready-to-paste `QUAL_COLUMNS` or `COLUMN_RENAME` fixes. |
| **`2.1_2_0merge_gp_prep.xlsx`** | `2.1_2merge_gp` | Flags roster-survey column overlaps, duplicate roster keys, missing merge keys, and low match rates (runs when `POP_FILE` is set). |
| **`3.0_0setup_prep.xlsx`** | `3.0_1SETUP_Q` | Flags missing `MULTI`/`NUMERIC` column names (with fuzzy-matched suggestions from `1.5clear_q.csv`), non-numeric strings in `NUMERIC`, null `ID`s, and duplicate respondent counts. |
| **`4.1_2map_fullqa.xlsx`** | `4.2update_history` | Flags unmatched historical keys (`UNMATCHED_HISTORY_QA`), invalid mapped targets (`INVALID_MAPPED_CURRENT_QA`), and **same-year many-to-one collisions (`DUPLICATE_TARGET_SAME_YEAR`)** with actionable fixes (runs when `HISTORY_FILE` is set). |

> **Privacy & Column-Drop Best Practice:** Redundant IDs (`Response ID`), direct PII (`First Name`, `Last Name`, and `Email` when `POP_FILE` is unset), and platform metadata are dropped in Stage 1.1 rather than copied into `1.2qual.csv` (reserved for open-ended comments) or a separate PII workbook—minimizing sensitive data sprawl while `0_raw_profile.csv` and `1.1_0select_col_prep.xlsx` preserve column-level audit logs.

<details>
<summary><strong>Where are recode rules stored? How do I fix missed recodes (e.g., <code>Acceptable</code> / <code>Definitely</code>) with AI &amp; keep them for future projects?</strong></summary>

1. **Inspect every active rule transparently (4-layer precedence with cell locking):** Open **`data/1.3_0recode_prep.xlsx`** after `survey run --through 1`:
   - **`Column_Recode_Audit`:** Shows before/after value mappings per column, sorting **`ERROR: PARTIAL_BINARY_RECODE`** (e.g., `Yes` + leftover `Acceptable`) and **`WARN: UNCOLLAPSED_SCALE`** (uncollapsed Likert scales, while automatically ignoring standalone count/categorical items) to the top.
   - **`Active_Rule_Sources` & `Active_Rules_Detail`:** Lists every active rule across all 4 layers (① project `RECODE_BY_QUESTION` → ② project `RECODE_MAP_FILE` → ③ persistent institutional `local_overrides/recode_map.xlsx` → ④ project `RECODE` + shared `FIS_RULES` + `local_overrides/recode_rules.py` + `RECODE_PROFILE`).
2. **Generate a drop-in `recode_patch.xlsx` with AI:**
   - Upload (or copy-paste) **`data/1.3_0ai_recode_prompt.txt`** to an AI assistant;
   - Download the generated **`recode_patch.xlsx`** (`question`, `raw_value`, `new_value`, `notes`; blank `question` = global rule, blank `new_value` = drop/exclude option).
3. **Choose project-only vs. permanent cross-project pickup:**
   - **Current project only:** Drop `recode_patch.xlsx` into **`data/`**, set `RECODE_MAP_FILE = "recode_patch.xlsx"` in `src/0.setup/0_1.3recode_options.py`, and re-run `survey run --through 1`.
   - **Auto-picked up by ALL future projects on your machine (recommended):** Place universal rows into **`local_overrides/recode_map.xlsx`** (gitignored, zero Python editing, auto-loaded by every project)—or paste the AI's 2-line `LOCAL_RULES` snippet into `local_overrides/recode_rules.py`.

</details>

---

### Step 5 (Optional): Add Historical Data & Match Wording Changes (Stage 4)

> **Why is Stage 4 (right after Stages 1–3) the best time to connect historical data?**
> - **No historical data?** Skip this step entirely (`HISTORY_FILE = None` by default).
> - **Have prior-year data?** Stage 4 is the first stage that reads `HISTORY_FILE`, and item matching depends on the finalized current-year `current_qa` catalog produced right after Stage 3 (`data/4.0current.xlsx`). Waiting until Stages 1–3 stabilize avoids rework—and Stage 4 automatically resolves exact + case/punctuation-normalized matches first, leaving only truly reworded or retired items for you to confirm.

Follow these **4 straightforward steps**:

1. **Place your prior-year table inside `data/`** (`.csv` or `.xlsx`):
   - **Fastest carry-forward (prior year also used `survey-assess`):** Copy last year's **`data/4.3merged.csv`** directly into this year's `data/` folder (e.g., rename to `history_2025.csv`)—it works out of the box.
   - **External / legacy tables:** Must be an **overall-by-year summary table** (do NOT pass demographic-expanded files like `4.4full_pct.xlsx` or `7.1tableau.xlsx`). Any of three layouts works (percentages may be `0.56` or `"56%"`):
     - `long`: `question, answer, group, percent` (optional `total_n, count`)
     - `item`: `item, year, prt`
     - `wide`: `item` + 4-digit year columns (e.g., `2024, 2025`)
2. **Edit 3 lines in `src/0.setup/0_4history.py`:**
   ```python
   HISTORY_FILE = "history_2025.csv"   # Filename placed inside data/
   HISTORY_LAYOUT = "auto"             # Auto-detects long / item / wide
   QA_MAP_FILE = None                  # Leave None on Round 1 to run auto-matching first
   HISTORY_RECENT_YEARS = None         # Default None = show ALL historical years; e.g. 3 = recent 3 years incl. current
   HISTORY_EXCLUDE_YEARS = []          # Optional: exclude specific years, e.g. [2022]
   ```
3. **Run Round 1 auto-matching & resolve any unmatched items:**
   ```bash
   survey run --through 4
   ```
   - **If it finishes cleanly:** 100% of historical items matched automatically—jump straight to **Step 6**.
   - **If unmatched items remain:** The pipeline halts safely at Stage `4.2` and writes helper files in `data/` (choose one):
     - **A few unmatched items (quick manual edit):** Open **`data/4.1_2qa_map_template.xlsx`**, review `suggested_current_qa`, fill in the exact `current_qa` for reworded items (leave retired items **blank** to exclude them), and save as `data/qa_map.xlsx`.
     - **Many unmatched items (AI generates downloadable Excel directly):** Upload (or copy-paste) **`data/4.1_2ai_match_prompt.txt`** to an AI assistant—the prompt includes **strict 1-to-1 per-year collision-prevention rules** and the list of already-claimed targets, instructing the AI to **generate a ready-to-download `qa_map.xlsx`** (with an optional `notes` column for quick review and blank cells for retired items). **Download `qa_map.xlsx` and drop it straight into `data/`.**
4. **Update `0_4history.py` & verify:**
   - Open **`src/0.setup/0_4history.py`**, set `QA_MAP_FILE = "qa_map.xlsx"` (or `"qa_map.csv"` if exported as CSV).
   - Re-run `survey run --through 4` to confirm clean alignment, then continue to **Step 6** for multi-year tables and trend charts.

<details>
<summary><strong>Stage 4 Troubleshooting (Same-Year Duplicate Target Collisions, Overlapping Years, Percentage Scale)</strong></summary>

| Error / Diagnostic Flag | Root Cause | Exact Fix |
|---|---|---|
| **Stage `4.1_2` flag: `ERROR: RECODE_MISMATCH_WITH_HISTORY`**<br/>(auto-exports `data/4.1_2ai_recode_prompt.txt`) | **Prior year collapsed this item to a binary label** (e.g., `... would you enroll here Yes`), while **this year still has uncollapsed options** (e.g., `Definitely` + `Probably`). | **Do NOT force-map multiple rows in `qa_map.xlsx`!** Upload **`data/4.1_2ai_recode_prompt.txt`** to an AI assistant to download **`recode_patch.xlsx`**, drop it into `data/` (or `local_overrides/recode_map.xlsx` for permanent cross-project pickup), set `RECODE_MAP_FILE = "recode_patch.xlsx"` in `src/0.setup/0_1.3recode_options.py`, and re-run `survey run --through 4`. |
| **Stage `4.2` error: `同年多个历史行映射到相同题答` (Same-year many-to-one collision)**<br/>(`ERROR: DUPLICATE_TARGET_SAME_YEAR` at the top of `data/4.1_2map_fullqa.xlsx`) | Two or more `history_qa` rows **from the same historical year** mapped to the same `current_qa` (most commonly: ① an unmatched item was mapped to a `current_qa` **already claimed** by an auto-matched item in that year, or ② the prior year had separate Likert levels like `Strongly Agree` + `Agree` while this year has one collapsed item).<br/>*Note: Mapping different years (e.g., 2024 old wording and 2025 new wording) to the same `current_qa` is completely valid and will NOT collide.* | Open **`data/4.1_2map_fullqa.xlsx`** (the error message also prints the exact colliding year and items):<br/>1. **Extra / retired / split item:** Keep only the single true 1-to-1 match in `data/qa_map.xlsx`, and leave the extra colliding row's `current_qa` **blank** (excluded), then re-run.<br/>2. **Uncollapsed prior-year Likert levels you want to combine:** Never map two rows to one target directly. If both options come from the **same mutually exclusive single-select question with identical `total_n`**, combine them into one row inside your history file first (sum `count`, keep `total_n`, recompute `percent`). Otherwise, leave them blank so incomparable denominators are not mixed. |
| **Stage `4.1_1` error: duplicate `(year, history_qa)` in source history file** | The source `HISTORY_FILE` itself contains duplicate rows for the same year (commonly caused by accidentally using demographic-expanded `4.4full_pct.xlsx` or `7.1tableau.xlsx`). | Use an overall-by-year summary file (such as last year's `data/4.3merged.csv`), or deduplicate / filter out demographic rows first. |
| **`ERROR: INVALID_MAPPED_CURRENT_QA`** or **duplicate `history_qa` in `QA_MAP_FILE`** | A mapped `current_qa` does not exist in this year's `data/4.0current.xlsx`, or the same `history_qa` appears twice in `qa_map.xlsx`. | Check the `suggestion` column in `data/4.1_2map_fullqa.xlsx`, fix the exact verbatim string (or leave blank to exclude), and remove duplicate rows from `qa_map.xlsx`. |
| **Stage `4.2` error: historical percentage outside `[0, 1]`** | Percentages are stored as bare numbers like `56` instead of `0.56` or `"56%"`. | Divide percentages by 100 (`0.56`) or format with `%` (`"56%"`) and re-run. |
| **Stage `4.3` error: duplicate `(question, answer, year)`** | `HISTORY_FILE` already contains the current year, or `YEAR` in `src/0.setup/0_0filepath.py` was not updated to this year. | Confirm `YEAR` in `0_0filepath.py` matches this year's integer, or remove current-year rows from `HISTORY_FILE`. |

</details>
---

### Step 6: Export Tableau Tables & Grouped PNG Charts / Word Chart Books (Stages 5–8)

```bash
survey run --through 7    # Export output/7.1tableau.xlsx (privacy-masked + Wilson 95% CI + Fisher fallback)
survey run --through 8    # Export grouped Altair PNGs + Word chart books (report_for_<group>.docx)
survey status             # Check generated deliverables & next recommended step
```

- **Stage 8 grouped chart book outputs** (`CHARTS = True`, `AUTO_CHART_DEMO_GROUPS = True`, and `CHART_DOC = True` are enabled by default in new projects):
  - `output/overall/`: overall PNG charts + `report_for_overall.docx`
  - `output/year/`: multi-year trend PNG charts + `report_for_year.docx` (shows all available years by default; filter via `HISTORY_RECENT_YEARS` / `HISTORY_EXCLUDE_YEARS` in `0_4history.py`)
  - `output/<group>/`: separate comparison charts + `report_for_<group>.docx` automatically generated for every demographic/crosstab `group_sec` (customize in `src/0.setup/0_8viz.py`)
- **What to do next:** Spot-check key counts, denominators, masked subgroups, and multi-year trends in `output/7.1tableau.xlsx` and the Word chart books before writing narrative reports. If Tableau + chart books are your final deliverables, you are done; to build formatted reports, slides, or qualitative synthesis, continue to **Step 7**.

---

### Step 7 (Optional): Formatted Reports, Executive Slides & Qualitative Synthesis (Stages 9–11)

This step uses the **`src/9pdf/`, `src/10ppt/`, and `src/11qual/`** workspaces inside your project. **Recommended order: draft the quantitative report (Stage 9) → distill executive slides (Stage 10) → integrate anonymized open-ended student quotes and re-render final deliverables (Stage 11).**

> **System tool prerequisite:** Rendering PDF/DOCX in Stage 9 and PPTX in Stage 10 requires **Quarto** (plus LaTeX / TinyTeX for PDF). Without Quarto, you can still deliver Stage 8's pure-Python Word chart books (`report_for_<group>.docx`).

#### 7A. Stage 9: Author & Render Formal PDF / DOCX Reports (`src/9pdf/`)

1. **Draft findings (`src/9pdf/9.1_1rawtxt.txt`):** Outline survey metadata, verified numbers from `output/7.1tableau.xlsx`, and chart interpretations (see `helperfunction/9pdf/9.0note_report.txt` and `9.0_0prompt_report.txt` for ready-to-use AI chart-narrative prompts).
2. **Edit report source (`src/9pdf/9.1_2dynamic.ipynb`):** Place your verified Executive Summary, Findings, and Recommendations in the Markdown cells. Embed Stage 8 figures using relative paths `![](../../output/<group>/<filename>.png)`, citing numerators, denominators, and small-cell masking rules.
3. **Enable & render:**
   - In `src/0.setup/0_0filepath.py`, set `REPORT_FORMATS = ("docx", "pdf")` (or just `("pdf",)` / `("docx",)`).
   - Run:
     ```bash
     survey run --through 9
     ```
   - **Outputs:** `output/<SURVEY_NAME>.pdf` and/or `.docx` (automatically prefers `local_overrides/assets/IR.png` and `report.tex`; per-project override via `PDF_TEMPLATE` in `step_options.py`).

#### 7B. Stage 10: Build Editable Executive PowerPoint Decks (`src/10ppt/`)

1. **Draft slide outlines (`src/10ppt/10.1_1rawtxt.txt`):** Condense Stage 9 findings into concise Growth / Opportunity / Action bullets (see `helperfunction/10ppt/10.0note.txt` for an AI prompt that outputs structured slide dictionaries).
2. **Populate slide definitions (`src/10ppt/10.1dynamic.ipynb`):** Edit `survey_title`, `author`, `author_email`, and `slides` in the code cell:
   ```python
   survey_title = "2026 Student Experience Survey"
   author = "Office of Institutional Research"
   author_email = "ir@university.edu"
   slides = [
       {
           "title": "Advising satisfaction rose 6pp",
           "points": [
               "62% satisfied overall (n = 310), up from 56% in 2025.",
               "Opportunity: Sophomore satisfaction trails at 50%.",
               "Action: Expand peer advising outreach before spring registration.",
           ],
           "image": "year/regular_1_Advising_satisfaction.png",  # Path relative to project output/; "" for text-only
       },
   ]
   ```
3. **Enable & render:**
   - In `src/0.setup/0_0filepath.py`, set `SLIDES = True`.
   - Run:
     ```bash
     survey run --through 10
     ```
   - **Output:** `output/<survey_title>.pptx` (automatically prefers `local_overrides/assets/reference.pptx`; per-project override via `REFERENCE_PPTX` in `step_options.py`).

#### 7C. Stage 11: Qualitative Comment Integration (`src/11qual/`, Human + AI-Assisted)

Stage 11 is an analyst-driven workflow that adds "why" context from open-ended responses directly into your Stage 9 report and Stage 10 slides:

1. **List quantitative findings needing explanation:** Record key findings from Stages 9–10 in **`src/11qual/11.1_1rawtx.txt`**.
2. **Extract & de-identify comments:** Search the corresponding open-ended columns in **`data/1.2qual.csv`** (note: each column is compacted independently—**row numbers do not represent respondent IDs**). Use the prompt in `helperfunction/11qual/11.0note.txt` one finding at a time to summarize themes and illustrative quotes into `11.1_1rawtx.txt`, strictly stripping names, emails, or identifying subgroup combinations.
3. **Fold into report/slides & re-render finals:** Insert the verified qualitative paragraphs into the matching sections of `src/9pdf/9.1_2dynamic.ipynb` and `src/10ppt/10.1dynamic.ipynb` (removing redundant "gather future student feedback" action items), then re-run `survey run --through 10` to generate final deliverables.

---

### Step 8 (Optional): Student-Level Regression Prep & Retention Modeling (Stage 12)

Run this stage when merging survey attitudes with official **Enrollment / GPA / Retention** panels (see `REG_PREP_GUIDE.md` inside your project for full methodology):

1. **Round 1 — Explore dimensions:** After running at least Stage 3, execute:
   ```bash
   survey reg-prep
   ```
   Open `output/12_student_regression_ready.xlsx` to inspect `Encoding_Audit` (verify Likert direction and `REG_REVERSE_ITEMS`), `PCA_Loadings`, and `High_Corr_Pairs`, alongside the copy-paste draft in `output/12_reg_prep_guide.txt`.
2. **Round 2 — Finalize composites:** Confirm cleanly named `REG_COMPOSITES` and `REG_KEEP_STANDALONE` in root `step_options.py`, re-run `survey reg-prep` (~1 second), and verify `Dimension_Reliability` (Cronbach's α) and `Variable_Dictionary` (VIF < 5).
3. **Connect to downstream retention modeling (`examples/retention_modeling/`):**
   - Place your official enrollment/retention table in `examples/retention_modeling/data/`.
   - Point `SURVEY_SOURCES` in `examples/retention_modeling/config.py` to `../2026_student_survey/output/12_student_regression_ready.xlsx` (use the **same `prefix`** to stack longitudinal waves of one survey vertically; use **different `prefix`** values to merge distinct surveys horizontally).
   - Run `python examples/retention_modeling/run_retention.py --check`, then `python examples/retention_modeling/run_retention.py`.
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

## Repository & File Guide + Customization

```text
survey-assess/
├── survey_assess/                  # Installable CLI (`survey`) & high-level Python API
│   ├── cli.py                      # Entrypoint: new, inspect, check, run, reg-prep, status, demo, list
│   ├── project_ops.py              # Scaffolding, raw profiling, preflight checks & synthetic demo generator
│   └── templates/
│       └── survey_analysis_template/  # Thin-shell project skeleton copied by `survey new`
├── helperfunction/                 # Shared 12-stage analytics engine & institutional defaults
│   ├── pipeline.py                 # Unified stage orchestrator (supports [local] single-step overrides)
│   ├── 0.setup/                    # Shared defaults (ANSWER_ORDER, MASK_N, recode rules, pop defaults)
│   ├── 1.contact_Collect/ ... 7.tableau/  # Cleaning, roster merge, pct engine, masking, Wilson & Fisher
│   ├── 8.pdf_viz/ 9pdf/ 10ppt/ 11qual/    # Altair charts, Quarto PDF/PPTX templates & IR notes/prompts
│   ├── 12.reg_prep/                # Student-level Likert encoding, Varimax PCA, Cronbach's α & VIF export
│   └── add/                        # Standalone Bayesian & covariate-adjusted survey methodology templates
├── local_overrides/                # Gitignored private institutional branding, recode profiles & internal notes
├── examples/
│   └── retention_modeling/         # Downstream 6-step retention modeling template (excluded from pip wheel)
├── tests/                          # Pytest smoke suite covering CLI subcommands & Python API
├── docs/assets/                    # Banner & real synthetic demo charts for documentation
├── pyproject.toml                  # PEP 621 package metadata & extras ([viz], [modeling], [all], [dev])
└── CONTRIBUTING.md                 # Development workflow, testing & release checklist
```

### Institutional Customization (Single-Repo & Gitignored `local_overrides/`)

Maintain **one** local repository for both open-source updates and your institution's private branding/rules with zero risk of pushing internal files to GitHub—simply drop private assets into **`local_overrides/`** (auto-loaded at runtime and strictly ignored by `.gitignore` and `pip wheel`; see [`local_overrides/README.md`](local_overrides/README.md)):

| Customization Goal | Recommended Gitignored Local Override (`local_overrides/`) | Per-Project / Shared Alternative |
|---|---|---|
| **PDF Report Logo & LaTeX Template** | `local_overrides/assets/IR.png` (and optional `report.tex`); auto-loaded in Stage 9 | Set `PDF_TEMPLATE` in `step_options.py` |
| **PowerPoint Slide Master** | `local_overrides/assets/reference.pptx`; auto-loaded in Stage 10 | Set `REFERENCE_PPTX` in `step_options.py` |
| **Institutional Recode Rules & Persistent Map** | Drop **`local_overrides/recode_map.xlsx`** (no-code Excel, auto-loaded everywhere) or edit `local_overrides/recode_rules.py` | Set `RECODE_MAP_FILE` / `RECODE` in `0_1.3recode_options.py` |
| **Private Internal Notes & Prompts** | Store inside `local_overrides/notes/` (never tracked by Git) | Public neutral notes live in `helperfunction/` |
| **Extend Answer & Group Display Orders** | `ANSWER_ORDER` / `GROUP_ORDER` in `helperfunction/0.setup/0_5.1nameOrder_sec.py` | Override in project `0_5.1nameOrder_sec.py` |
| **Adjust Privacy & Statistical Thresholds** | `MASK_N`, `WILSON_UNSTABLE_PP`, `USE_FISHER_FALLBACK` in `helperfunction/0.setup/0_7tableau.py` | Override in project `0_7tableau.py` |
| **Override Any Single Pipeline Step** | Create `src/<step_path>.py` in a project defining `def run(p): ...` | Runs automatically with a `[local]` tag |

> **Daily Private Workflow & `.gitignore` Tips:**
> - `local_overrides/*` (except `README.md` and `recode_rules.example.py`) and `examples/**/data|output/*` are already ignored—no `.gitignore` edits are needed for everyday private files.
> - Only edit the root `.gitignore` if you add a private folder *outside* `local_overrides/` (if a file was already tracked before being ignored, untrack it safely with `git rm --cached <path>`).
> - Run `survey check` to inspect active `local_overrides/` files, check `git status -uall` before pushing, and never use `git add -f` on private directories.

<details>
<summary><strong>Per-Project Standalone Settings Cheat Sheet (Customize ONE survey without affecting other projects or shared defaults)</strong></summary>

Precedence is strictly **Project `src/0.setup/` & `step_options.py` > `local_overrides/` > shared `helperfunction/` defaults**. Edit only the project file below to override independently:

| Standalone Customization Need | Project File to Edit | Example Setting |
|---|---|---|
| **Override any shared imported constant** (mask threshold, answer order, label shortening, default recode, dedup keep) | Matching `src/0.setup/0_*.py` | Comment out `from helperfunction import ...` and assign a literal: `MASK_N = 10`, `SHORTEN_ANSWERS = False`, `DEDUP_KEEP = "first"`. |
| **Keep raw uncollapsed Likert scale on 1–2 items only** (collapse everything else normally) | `src/0.setup/0_1.3recode_options.py` | Keep `USE_DEFAULT_RECODE = True` and add column names to `RECODE_EXCLUDE = ["Overall satisfaction"]`. |
| **Override recode for ONE specific question only** (e.g., treat `Acceptable` as `Yes` on one item) | `src/0.setup/0_1.3recode_options.py` | Set `RECODE_BY_QUESTION = {"Question": {"Acceptable": "Yes"}}` or use a project-local `RECODE_MAP_FILE = "recode_patch.xlsx"` (cell-locked at high priority). |
| **Filter historical years for this project only** | `src/0.setup/0_4history.py` | `HISTORY_RECENT_YEARS = 3` (keep recent 3 years incl. current) or `HISTORY_EXCLUDE_YEARS = [2022]`. |
| **Control chart groups / significant-only charts / Word page breaks** | `src/0.setup/0_8viz.py` | `AUTO_CHART_DEMO_GROUPS = False`, custom `CHART_GROUPS`, `SIG_CHARTS_ONLY = ["class_level"]`, `CHART_DOC_PAGE_BREAK = True`. |
| **Multi-sheet Excel, custom ID pattern, or sparse-row threshold** | `0_0filepath.py`, `0_1.1kept_col.py` | `SHEET = "Sheet2"`, `PPID_VALUE_PATTERN = r"^U\d{7}$"`, `MIN_ROW_VALUES = 2`. |
| **Per-project PDF template, logo, or PowerPoint master** | Root `step_options.py` | Set `PDF_TEMPLATE`, `PDF_LOGO`, or `REFERENCE_PPTX`. |
| **Override an entire pipeline step algorithm** | Create `src/<step_path>.py` | Define `def run(p): ...`; the pipeline auto-runs it first with a `[local]` tag. |

</details>

---

## FAQ & Troubleshooting

1. **After a major upgrade to `survey-assess`, do I need to delete and recreate existing survey projects with `survey new`?**
   **Usually no.** Because projects are thin configuration shells backed by the shared `helperfunction` engine, existing projects automatically pick up all upgraded algorithms, new diagnostic workbooks (such as `1.3_0recode_prep.xlsx`, Stage 4 collision guards, and unified Stage 8 charts), and new shared defaults immediately after `git pull` (editable `-e` install) or `pip install --upgrade ...`. You only need to touch an old project in two cases:
   - **You want to explicitly customize a newly added option** (e.g., `HISTORY_RECENT_YEARS = 3` in `0_4history.py` or `RECODE_MAP_FILE = "recode_patch.xlsx"` in `0_1.3recode_options.py`): simply append that 1 line to the file—no need to recreate the project.
   - **You want the refreshed template comments and checklist skeleton for a legacy project:** migrate cleanly in one command via `survey new 2026_survey_v2 --template ./2026_survey --raw ./2026_survey/data/raw.xlsx --year 2026`, then copy your roster/history/map files from the old `data/` folder.
2. **We extended survey fielding and got updated raw data, or our Excel file has multiple sheets—what should I do?**
   - **Multi-sheet Excel:** Set `SHEET = "Sheet2"` (or a 0-based sheet index) in `src/0.setup/0_0filepath.py`.
   - **Updated raw export:** Replace the file in `data/` (or update `RAW_FILE`) and re-run `survey run --through 8`. Every checkpoint, Tableau table, and PNG chart refreshes cleanly (stale PNGs are auto-cleared) while preserving all rules and history mappings.
3. **How do I skip slow chart rendering while iterating on cleaning, roster, or history rules?**
   Use `survey run --through 1`, `--through 4`, or `--through 7` (table-only runs finish in seconds), run `survey reg-prep` directly when tuning Stage 12 composites (~1 second), or temporarily set `CHARTS = False` in `0_0filepath.py`.
4. **If I customize a setting for one survey (e.g., `MASK_N`, `RECODE_EXCLUDE`, `HISTORY_RECENT_YEARS`), will it affect other projects?**
   No. Scopes are strictly layered: **project `src/0.setup/` & `step_options.py`** affect only that project; **`local_overrides/`** applies across all projects on your machine (gitignored); **`helperfunction/`** holds shared defaults. See the [Per-Project Standalone Settings Cheat Sheet](#institutional-customization-single-repo--gitignored-local_overrides) above.
5. **Why is there no `.docx` chart book after running `--through 7`? Or why did Stage 8 report missing `vl-convert-python` / `python-docx`?**
   PNG charts and Word chart books (`output/<group>/report_for_<group>.docx`) are generated in **Stage 8**—run `survey run --through 8` (`CHARTS = True` is already enabled by default in new projects). If you used the recommended full `[all]` install, Stage 8 works out of the box; only if you installed the minimal core package do you need `pip install "survey-assess[viz]"` (and check that `CHARTS = True` in `src/0.setup/0_0filepath.py` if an older project disabled it).
6. **Will re-running Stage 8 leave stale charts or delete my existing `.docx` / `.xlsx` files?**
   No. With `CLEAR_OLD_CHART_IMAGES = True` (default in `src/0.setup/0_8viz.py`), every Stage 8 run removes **only** previous `.png`, `.jpg`, and `.jpeg` files in the target chart subfolders while strictly preserving all `.docx`, `.xlsx`, and `.pdf` deliverables.
7. **How do I verify which version/path of `survey-assess` is active, or perform a clean upgrade?**
   If you switch across virtual/Conda environments, run:
   ```bash
   pip show survey-assess
   which survey
   python -c "import survey_assess as sa, helperfunction as hf; print('version:', sa.__version__); print('pkg:', sa.__file__); print('helper:', hf.__file__); print('overrides:', hf.describe_active_local_overrides())"
   ```
   To cleanly replace an older installation, run `pip uninstall -y survey-assess` and then re-run your preferred install command.
8. **Will running `survey` or `run_retention.py --demo` accidentally commit real student data to GitHub?**
   No—both the repository root `.gitignore` and every scaffolded project's `.gitignore` exclude `data/*`, `output/*`, `examples/**/data/*`, `examples/**/output/*`, and `local_overrides/*`. **Never force-add (`git add -f`) real student files or PII**, and always review open-ended comments (`1.2qual.csv`) for indirect identifiers before sharing externally.
9. **My student IDs (`ppid`) have leading zeros (e.g., `001042`)—will Excel strip them?**
   `survey-assess` reads raw files with `dtype=object` / `dtype=str`, forces Excel text formatting (`@`) on `ppid` in `12_student_regression_ready.xlsx`, and `examples/retention_modeling/` explicitly reads IDs as strings. When opening CSVs manually in Excel, import IDs as Text rather than double-clicking.
10. **Why does Stage 1 turn my 1–6 numeric Likert items into `Yes`/`No`? Does that affect Stage 12?**
   By default, `USE_DEFAULT_RECODE = True` collapses common Likert scales for executive percentage reporting. Add any column whose raw scale or numeric sum you want to preserve into `RECODE_EXCLUDE` (`0_1.3recode_options.py`) or `NUMERIC` (`0_3.0setup_questions.py`). **Stage 12 automatically reads pre-recode `1.2quan.csv`** (`REG_USE_RAW_LIKERT = True`), preserving full Likert variance for PCA and regression.
11. **Why do some rows show `percent_txt = "masked"` and `test_method = "fisher_mc"` in `7.1tableau.xlsx`?**
   Any subgroup with `total_n < MASK_N` (default `5`) is masked for privacy and excluded from significance tests so one tiny cell does not block testing across larger subgroups. Among unmasked subgroups, whenever any observed or expected cell count is `< 5`, Stage 7 automatically falls back from Pearson chi-square to Fisher's exact test (`fisher_exact` for 2×2, `fisher_mc` for R×2).
12. **Why did Stage 12 (`survey reg-prep`) flag `High (VIF ≥ 5)` on `survey_completion_rate` or `multi_cnt_*`?**
   In synthetic or small surveys where every student answered all single-select items and missingness only varies across multi-select options, `survey_completion_rate` can be linearly collinear with `multi_cnt_*`. Check `Variable_Dictionary` before modeling and drop redundant predictors or adjust `REG_EXCLUDE_COLS` / `REG_COMPOSITES`.
13. **Do I need Quarto or LaTeX installed to use `survey-assess`?**
   No. Stages 1–8 (including PNG charts and Word `.docx` chart books), Stage 12 (`survey reg-prep`), and `examples/retention_modeling/` run 100% in Python. Only Stage 9 (PDF/DOCX rendering) and Stage 10 (PPTX rendering) invoke Quarto/LaTeX.
14. **Does `survey-assess` work with Qualtrics as well as Alchemer?**
    Yes. `survey inspect` recognizes both Alchemer (`Option:Question`) and Qualtrics (`Question - Option` / `Question:Option`) multi-select headers. For Qualtrics exports that include a second metadata row (ImportId/Question text), remove the extra header row before placing the file in `data/`.
15. **Can I merge multiple academic years AND multiple distinct surveys into `examples/retention_modeling/`?**
    Yes. In `examples/retention_modeling/config.py`, give longitudinal waves of the same instrument the **same `prefix`** (stacked vertically on `(ppid, cohort_year)`) and give distinct surveys in the same year **different `prefix`** values (merged horizontally with automatic prefixes). Always keep the official Enrollment/Retention table as the left table (`how="left"`) so non-respondents are preserved and non-response bias is explicitly modeled.
16. **How do I update shared rules once and have all my projects inherit the change?**
    Install in editable mode (`pip install -e ".[all,dev]"`). Any edits to `helperfunction/0.setup/` or step modules immediately apply to every survey project on your machine without reinstalling.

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
  version      = {1.4.0},
  url          = {https://github.com/ZhouLinli/survey-assess},
  license      = {MIT}
}
```

## License

Copyright © 2026 Linli Zhou. Released under the [MIT License](LICENSE).
