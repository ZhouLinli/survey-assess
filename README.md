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

## Step-by-Step Operational Manual (Numbered 1-to-1 with `src/` & `data/`)

Every step number below matches the file prefixes in **`src/0.setup/0_*`, `data/1.*–8.*`, `src/9pdf–11qual`, `output/12_*`, and `survey run --through N`**—follow the top-level commands straight through and expand detailed references only when needed:

```text
Step 0     Initialize, Inspect & Check      → src/0.setup/ & output/0_*
Step 1–3   Clean, Roster Merge & Stats      → data/1.*–3.*          (survey run --through 1 / --through 3)
Step 4     [Optional] Historical Alignment  → 0_4history.py & data/4.* (survey run --through 4)
Step 5–8   Tableau & Grouped Chart Books    → output/7.1* & output/<group>/ (survey run --through 7 / --through 8)
Step 9–11  [Optional] Reports / PPT / Qual  → src/9pdf–11qual       (survey run --through 9 / --through 10)
Step 12    [Optional] Regression & Retention → output/12_*          (survey reg-prep)
```

---

### Step 0: Project Setup, Inspection & Pre-Flight Check (`src/0.setup/`, `output/0_*`)

#### 0.1 Create a Project
Run from **any directory** where you want to store your survey project, then `cd` into it:

```bash
# Option A: Brand-new survey (from built-in minimal template)
survey new 2026_student_survey --raw path/to/raw_export.xlsx
cd 2026_student_survey

# Option B: Recurring annual survey (inherit prior-year rules + import raw data + lock year)
survey new 2027_student_survey \
  --template path/to/2026_student_survey \
  --raw path/to/2027_raw.csv \
  --year 2027
cd 2027_student_survey
```

> Scaffolds ~25 files with zero boilerplate step scripts (aborts safely without overwriting if the target folder already exists). Forgot `--raw`, `--year`, or `--template`? Expand below to add them anytime.

<details>
<summary><strong>Click to expand: Forgot <code>--raw</code> / <code>--year</code> / <code>--template</code>? Plus how <code>--template</code> inheritance works</strong></summary>

**How to add omitted flags later:**
- **Forgot `--raw` (or swapping in an updated raw export):** Drop your `.xlsx` / `.csv` into **`data/`**, set `RAW_FILE = "your_export.xlsx"` in **`src/0.setup/0_0filepath.py`** (and `SHEET = "Sheet2"` for multi-sheet Excel files), then run `survey inspect && survey check`.
- **Forgot `--year` (or folder name uses a different year):** Set `YEAR` to a fixed integer in **`src/0.setup/0_0filepath.py`** (e.g., `YEAR = 2026`).
- **Forgot `--template`:**
  - *No edits made yet:* Delete the empty folder and re-run `survey new` with `--template`.
  - *Already added data or edits:* Scaffold a sibling folder with `--template` (e.g., `2027_student_survey_v2`) and move `data/` over—or copy only the needed rule dicts (`RECODE`, `MULTI`, `SECTIONS`, `TEST_GROUPS`, and `step_options.py`) from last year's `src/0.setup/` (**never overwrite this year's `0_0filepath.py`**).

**How `--template` works (Fresh Skeleton + Whitelisted AST Inheritance):**
1. Always builds the project from the latest built-in template (never copies old scripts, `data/`, or `output/`).
2. Statically parses 9 whitelisted rule files (`0_1.1`, `0_1.2`, `0_1.3`, `0_3.0`, `0_5.1`, `0_6.2`, `0_7`, `0_8`, `step_options.py`) and inherits only non-empty matching uppercase settings; annual files (`0_0filepath.py`, `0_2population.py`, `0_4history.py`) are updated for the new year.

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
| `src/0.setup/0_1contact.py` | Step 1 (Fielding) | *Optional:* generate non-respondent reminder lists | Fill `CONTACT_ROSTER` / `CONTACT_RESPONSES` during active fielding only; leave `None` to skip. |
| `src/0.setup/0_1.1kept_col.py` | Step 1.1 | Column selection, exclusions, and ID renaming | Use `0_setup_draft.txt` to set `RENAME` (e.g., map ID to `ppid`), `EXCLUDE`, or `FIRST_QUESTION`; override `PPID_VALUE_PATTERN` if needed. |
| `src/0.setup/0_1.2name_qual.py` | Step 1.2 | Manual overrides for open-ended vs. quant routing | Usually leave empty (auto-detected); add columns to `QUAL_COLUMNS` or `QUANT_COLUMNS` only if misrouted. |
| `src/0.setup/0_1.3recode_options.py` | Step 1.3–1.5 | Value recoding, patch maps, stem renames & display logic | Set `RECODE` / `RECODE_BY_QUESTION`, `RECODE_MAP_FILE`, `RECODE_EXCLUDE` (keep raw scales), `COLUMN_RENAME`, `LOGIC_PATTERNS`. |
| `src/0.setup/0_2population.py` | Step 2 | *Optional:* merge institutional demographic roster | Drop roster into `data/` and set `POP_FILE`, `POP_KEY`, `SURVEY_KEY`, `POP_COLUMNS` (plus optional `GROUP_COLUMNS`, `LOOKUP_FILE`). |
| `src/0.setup/0_3.0setup_questions.py` | Step 3 | Multi-select groups & continuous numeric items | Fill `MULTI` and `NUMERIC` using `0_setup_draft.txt` and `data/3.0numeric_candidates.csv` (all others auto-single). |
| `src/0.setup/0_4history.py` | Step 4 | *Optional:* prior-year summary table, year filters & QA map | Configure after Step 1–3 stabilizes: set `HISTORY_FILE`, `HISTORY_LAYOUT = "auto"`, `QA_MAP_FILE`, and optional year filters. |
| `src/0.setup/0_5.1nameOrder_sec.py` | Step 5 | Report `SECTIONS` & custom display sort orders | Add keyword rules to `SECTIONS`; answer/group orders inherit shared defaults unless overridden. |
| `src/0.setup/0_6.2renameRegp_Q.py` | Step 6 | Shorten verbose question/answer labels via regex | Add `QUESTION_PATTERNS` or `ANSWER_PATTERNS` if labels wrap awkwardly in Tableau or charts. |
| `src/0.setup/0_7tableau.py` | Step 7 | Privacy masking, significance tests & group labels | Set `TEST_GROUPS` (mutually exclusive subgroups only), `PRACTICAL_GROUPS`, `GROUP_LABELS`; `MASK_N` defaults to `5`. |
| `src/0.setup/0_8viz.py` | Step 8 | Grouped PNGs, stale-image cleanup & Word chart books | `AUTO_CHART_DEMO_GROUPS = True` and `CHART_DOC = True` by default; customize `CHART_GROUPS` or `SIG_CHARTS_ONLY`. |
| `step_options.py` | 2/3/6–10/12 | Advanced options (derived scores, rollups, templates, PCA) | Leave defaults for standard surveys; edit `DERIVED_ITEMS`, `POSITIVE_ANSWERS`, `REG_COMPOSITES`, etc. when needed. |
| `src/9pdf/9.1_1rawtxt.txt` & `9.1_2dynamic.ipynb` | Step 9 | *Optional:* report draft notes & Quarto source notebook | Edit after verifying Step 8 charts, set `REPORT_FORMATS`, and run `survey run --through 9`. |
| `src/10ppt/10.1_1rawtxt.txt` & `10.1dynamic.ipynb` | Step 10 | *Optional:* slide outline & structured `slides` list | Fill slide titles, bullets, and `output/` image paths, set `SLIDES = True`, and run `survey run --through 10`. |
| `src/11qual/11.1_1rawtx.txt` | Step 11 | *Optional:* open-ended themes & anonymized quotes | Summarize relevant comments from `data/1.2qual.csv`, fold into Step 9 & 10 notebooks, and re-render. |
| `CHECKLIST.md` / `REG_PREP_GUIDE.md` | QA / Step 12 | Project QA checklist / Stage 12 regression prep guide | Check off before delivery; follow `REG_PREP_GUIDE.md` for two-round `survey reg-prep`. |

</details>

#### 0.3 Pre-Flight Check & Dry Run

```bash
survey check
survey run --dry-run --through 8
```

Validate syntax, types, and paths after any config edit; proceed once there are zero `[FAIL]` items.

---

### Step 1–3: Clean, Roster Merge & Current-Year Stats (`data/1.*`–`3.*`)

```bash
survey run --through 1    # Step 1: clean, split quant/qual & recode (review data/1.2*, 1.3_0*, 3.0numeric_candidates.csv)
survey run --through 3    # Step 2–3: roster merge, derived vars & all current-year percentages (before history)
```

> **Built-In Safety Net:** Before every high-risk cleaning, merging, or matching step, `survey-assess` writes a **`data/*_prep.xlsx` diagnostic workbook** (`ERROR` rows sorted to the top with copy-pasteable `suggestion` fixes), so even if a step halts on a conflict you can fix it in seconds.

<details>
<summary><strong>Click to expand: Built-In Diagnostic Prep Checkpoints (<code>data/*_prep.xlsx</code>) &amp; Privacy Best Practice</strong></summary>

| Diagnostic Table (in `data/`) | Runs Before | What It Checks & Suggests (`flag` + `suggestion`) |
|---|---|---|
| **`1.1_0select_col_prep.xlsx`** | `1.1select_col` | Auto-detects `ppid` (`PPID_VALUE_PATTERN`, default `^P0000`), drops platform metadata (`Time Started`, `IP Address`, `Country`, `Is Manager`, `Job Title`, `Source`, etc.) & redundant IDs, and flags candidate `EXCLUDE` columns. |
| **`1.2_0qualquan_prep.xlsx`** | `1.2qualquan` | Full quant/qual routing audit (`decision`, `reason`, `unique_n`, `unique_ratio`); routes write-in cues (`Please specify`, `self-describe`, `Write In`, `::`), long text, and free-text to `1.2qual.csv` while protecting pure checkboxes & numeric items. |
| **`1.3_0recode_prep.xlsx`** | `1.3recode_value` | 3-sheet recode audit (`Column_Recode_Audit`, `Active_Rule_Sources`, `Active_Rules_Detail`); flags **incomplete binary recodes** (`ERROR: PARTIAL_BINARY_RECODE`) and **uncollapsed ordinal scales** (`WARN: UNCOLLAPSED_SCALE`), and writes `data/1.3_0ai_recode_prompt.txt`. |
| **`1.4_0rename_col_prep.xlsx`** | `1.4rename_col` | Full `old_name` → `after_exact_rename` → `new_name` table with `sample_values`; flags duplicate cleaned stems (e.g., two `"Other"` columns) or empty stems with `QUAL_COLUMNS` / `COLUMN_RENAME` fixes. |
| **`2.1_2_0merge_gp_prep.xlsx`** | `2.1_2merge_gp` | Flags roster-survey column overlaps, duplicate roster keys, missing merge keys, and low match rates (runs when `POP_FILE` is set). |
| **`3.0_0setup_prep.xlsx`** | `3.0_1SETUP_Q` | Flags missing `MULTI`/`NUMERIC` column names (with fuzzy-matched suggestions from `1.5clear_q.csv`), non-numeric strings in `NUMERIC`, null `ID`s, and duplicate respondent counts. |
| **`4.1_2map_fullqa.xlsx`** | `4.2update_history` | Flags current-year missed recodes (`RECODE_MISMATCH_WITH_HISTORY`), unmatched historical keys (`UNMATCHED_HISTORY_QA`), invalid mapped targets (`INVALID_MAPPED_CURRENT_QA`), and same-year many-to-one collisions (`DUPLICATE_TARGET_SAME_YEAR`). |

> **Privacy & Column-Drop Best Practice:** Redundant IDs (`Response ID`), direct PII (`First Name`, `Last Name`, and `Email` when `POP_FILE` is unset), and platform metadata are dropped in Step 1.1 rather than copied into `1.2qual.csv` (reserved for open-ended comments) or a separate PII workbook—while `0_raw_profile.csv` and `1.1_0select_col_prep.xlsx` preserve column-level audit logs.

</details>

<details>
<summary><strong>Click to expand: Where are recode rules stored? Fixing missed recodes (e.g., <code>Acceptable</code> / <code>Definitely</code>) with AI &amp; permanent pickup</strong></summary>

1. **Inspect every active rule transparently (4-layer precedence with cell locking):** Open **`data/1.3_0recode_prep.xlsx`**:
   - **`Column_Recode_Audit`:** Shows before/after mappings per column, sorting **`ERROR: PARTIAL_BINARY_RECODE`** (binary column with leftover unrecoded values) and **`WARN: UNCOLLAPSED_SCALE`** (uncollapsed ordinal scales, while ignoring standalone count/categorical items & checkboxes) to the top.
   - **`Active_Rule_Sources` & `Active_Rules_Detail`:** Lists every active rule across all 4 layers (① project `RECODE_BY_QUESTION` → ② project `RECODE_MAP_FILE` → ③ persistent institutional `local_overrides/recode_map.xlsx` → ④ project `RECODE` + shared `FIS_RULES` + `local_overrides/recode_rules.py` + `RECODE_PROFILE`).
2. **Generate a drop-in `recode_patch.xlsx` with AI:** Upload (or copy-paste) **`data/1.3_0ai_recode_prompt.txt`** to an AI assistant and download the generated **`recode_patch.xlsx`** (blank `question` = global rule, blank `new_value` = drop/exclude option).
3. **Choose project-only vs. permanent cross-project pickup:**
   - **Current project only:** Drop `recode_patch.xlsx` into **`data/`**, set `RECODE_MAP_FILE = "recode_patch.xlsx"` in `src/0.setup/0_1.3recode_options.py`, and re-run `survey run --through 1`.
   - **Auto-picked up by ALL future projects (recommended):** Put universal rows in **`local_overrides/recode_map.xlsx`** (gitignored, no Python editing, auto-loaded everywhere)—or paste the AI's 2-line `LOCAL_RULES` snippet into `local_overrides/recode_rules.py`.

</details>

---

### Step 4 (Optional): Add Historical Data & Match Wording Changes (`0_4history.py`, `data/4.*`)

> No historical data? Skip directly to **Step 5–8** (`HISTORY_FILE = None` by default). Connecting history right after **Step 1–3** stabilizes avoids rework—Stage 4 automatically resolves exact + case/punctuation-normalized matches first, leaving only reworded, retired, or unrecoded items to confirm.

1. **Drop your prior-year table into `data/`:** Copy last year's **`data/4.3merged.csv`** (e.g., rename to `history_2025.csv`) for zero-effort carry-forward. External files must be **overall-by-year summaries** (do NOT pass demographic-expanded `4.4full_pct.xlsx` or `7.1tableau.xlsx`), supporting `long` / `item` / `wide` layouts and `0.56` or `"56%"` rates.
2. **Edit `src/0.setup/0_4history.py` (including how many recent years to display):**
   ```python
   HISTORY_FILE = "history_2025.csv"   # Filename placed inside data/
   HISTORY_LAYOUT = "auto"             # Auto-detects long / item / wide
   QA_MAP_FILE = None                  # Leave None on Round 1 to run auto-matching first
   HISTORY_RECENT_YEARS = None         # Default None = show ALL historical years; e.g. 3 = recent 3 years incl. current
   HISTORY_EXCLUDE_YEARS = []          # Optional: exclude specific years, e.g. [2022]
   ```
3. **Run Round 1 auto-matching:** Execute `survey run --through 4`:
   - **Finishes cleanly:** 100% matched automatically—proceed to **Step 5–8**.
   - **Halts at `4.2` with unmatched items:** For a few items, edit **`data/4.1_2qa_map_template.xlsx`** (leave retired items blank) and save as `data/qa_map.xlsx`. For many items, upload **`data/4.1_2ai_match_prompt.txt`** to an AI assistant—the prompt enforces strict 1-to-1 per-year collision rules and **generates a downloadable `qa_map.xlsx`** to drop straight into `data/`.
4. **Apply mapping & verify:** Set `QA_MAP_FILE = "qa_map.xlsx"` in `src/0.setup/0_4history.py` and re-run `survey run --through 4`, then continue to **Step 5–8**.

<details>
<summary><strong>Click to expand: Step 4 Troubleshooting (Missed Recodes, Same-Year Collisions, Duplicate Source Rows, Percentage Scale)</strong></summary>

| Error / Diagnostic Flag | Root Cause | Exact Fix |
|---|---|---|
| **Stage `4.1_2` flag: `ERROR: RECODE_MISMATCH_WITH_HISTORY`**<br/>(auto-exports `data/4.1_2ai_recode_prompt.txt`) | **Prior year collapsed this item to a binary label** (e.g., `... would you enroll here Yes`), while **this year still has uncollapsed options** (e.g., `Definitely` + `Probably`). | **Do NOT force-map multiple rows in `qa_map.xlsx`!** Upload **`data/4.1_2ai_recode_prompt.txt`** to an AI assistant to download **`recode_patch.xlsx`**, drop into `data/` (or `local_overrides/recode_map.xlsx` for permanent pickup), set `RECODE_MAP_FILE = "recode_patch.xlsx"` in `0_1.3recode_options.py`, and re-run `survey run --through 4`. |
| **Stage `4.2` error: Same-year many-to-one collision**<br/>(`ERROR: DUPLICATE_TARGET_SAME_YEAR` at top of `4.1_2map_fullqa.xlsx`) | 2+ `history_qa` rows **from the same year** mapped to the same `current_qa` (e.g., colliding with an auto-matched item or uncollapsed prior-year Likert levels). *Note: Different years mapping to the same `current_qa` is valid.* | Open **`data/4.1_2map_fullqa.xlsx`** for exact colliding items:<br/>1. **Extra / retired item:** Keep 1 true 1-to-1 match in `data/qa_map.xlsx` and leave extra colliding rows **blank** (excluded).<br/>2. **Uncollapsed prior-year single-select levels:** Combine inside the source history file first only if identical `total_n` (sum `count`, recompute `percent`); otherwise leave blank. |
| **Stage `4.1_1` error: duplicate `(year, history_qa)` in source file** | Source `HISTORY_FILE` has duplicate rows in the same year (often demographic-expanded `4.4full_pct.xlsx` / `7.1tableau.xlsx`). | Use an overall-by-year summary file (such as last year's `data/4.3merged.csv`), or deduplicate / filter out demographic rows first. |
| **`ERROR: INVALID_MAPPED_CURRENT_QA`** or **duplicate `history_qa` in `QA_MAP_FILE`** | Target string not in `data/4.0current.xlsx`, or duplicate `history_qa` rows in `qa_map.xlsx`. | Follow `suggestion` in `4.1_2map_fullqa.xlsx` to fix exact verbatim string (or leave blank) and remove duplicate rows. |
| **Stage `4.2` error: historical percentage outside `[0, 1]`** | Rates stored as bare numbers like `56` instead of `0.56` or `"56%"`. | Divide by 100 (`0.56`) or format with `%` (`"56%"`) and re-run. |
| **Stage `4.3` error: duplicate `(question, answer, year)`** | `HISTORY_FILE` contains the current year, or `YEAR` in `0_0filepath.py` wasn't updated. | Confirm integer `YEAR` in `0_0filepath.py` or remove current-year rows from `HISTORY_FILE`. |

</details>

---

### Step 5–8: Export Tableau Tables & Grouped PNG / Word Chart Books (`5.*`–`8.*`, `output/7.1*`, `output/<group>/`)

```bash
survey run --through 7    # Step 5–7: order, format & export output/7.1tableau.xlsx (masked + Wilson 95% CI + Fisher fallback)
survey run --through 8    # Step 8: export grouped Altair PNGs + Word chart books (report_for_<group>.docx)
survey status             # Check completed milestones, generated deliverables & next recommended step
```

- **Default grouped chart books** (`CHARTS = True`, `AUTO_CHART_DEMO_GROUPS = True`, and `CHART_DOC = True` by default): automatically writes `output/overall/`, `output/year/` (all available years by default; to show only the most recent N years, set `HISTORY_RECENT_YEARS = 3` or `HISTORY_EXCLUDE_YEARS = [2022]` in `src/0.setup/0_4history.py`), and `output/<group>/` for every demographic/crosstab group (each with PNGs + `report_for_<group>.docx`; customize in `src/0.setup/0_8viz.py`).
- **What to do next:** Spot-check key counts, denominators, masked cells, and multi-year trends in `output/7.1tableau.xlsx` and Word chart books. If Tableau + chart books are your deliverables, you are done; for formatted reports, slides, or qualitative synthesis, continue to **Step 9–11**.

---

### Step 9–11 (Optional): Formatted Reports, Executive Slides & Qualitative Synthesis (`src/9pdf/`, `src/10ppt/`, `src/11qual/`)

Recommended order: **Step 9 (Report) → Step 10 (Executive Slides) → Step 11 (Integrate anonymized quotes & re-render finals)** *(Steps 9–10 require **Quarto**, plus LaTeX/TinyTeX for PDF; without Quarto, deliver Step 8's pure-Python Word chart books)*:

| Step | Workspace Files to Edit | Toggle (`0_0filepath.py`) | Command | Output |
|---|---|---|---|---|
| **Step 9 (Report)** | `src/9pdf/9.1_1rawtxt.txt` → `9.1_2dynamic.ipynb` | `REPORT_FORMATS = ("docx", "pdf")` | `survey run --through 9` | `output/<SURVEY_NAME>.pdf` / `.docx` |
| **Step 10 (Slides)** | `src/10ppt/10.1_1rawtxt.txt` → `10.1dynamic.ipynb` | `SLIDES = True` | `survey run --through 10` | `output/<survey_title>.pptx` |
| **Step 11 (Qual)** | `src/11qual/11.1_1rawtx.txt` (from `data/1.2qual.csv`) | Fold into Step 9/10 notebooks | Re-run `survey run --through 10` | Updated final PDF / DOCX / PPTX |

<details>
<summary><strong>Click to expand: Step 9–11 Detailed Guide (Figure Paths, PPT <code>slides</code> Example &amp; Qualitative Integration)</strong></summary>

#### 9. Formal PDF / DOCX Reports (`src/9pdf/`)
1. Outline survey metadata, verified numbers, and chart interpretations in `src/9pdf/9.1_1rawtxt.txt` (see `helperfunction/9pdf/9.0note_report.txt` and `9.0_0prompt_report.txt` for AI chart-narrative prompts).
2. Populate Executive Summary, Findings, and Recommendations in `src/9pdf/9.1_2dynamic.ipynb` Markdown cells, embedding figures via `![](../../output/<group>/<filename>.png)` with numerators, denominators, and masking notes.
3. Set `REPORT_FORMATS = ("docx", "pdf")` in `0_0filepath.py` and run `survey run --through 9` (auto-prefers `local_overrides/assets/IR.png` and `report.tex`; per-project override via `PDF_TEMPLATE` in `step_options.py`).

#### 10. Editable Executive PowerPoint Decks (`src/10ppt/`)
1. Condense Step 9 findings into concise Growth / Opportunity / Action bullets in `src/10ppt/10.1_1rawtxt.txt` (see `helperfunction/10ppt/10.0note.txt` for an AI slide-dictionary prompt).
2. Edit `survey_title`, `author`, `author_email`, and `slides` in `src/10ppt/10.1dynamic.ipynb`:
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
           "image": "year/regular_1_Advising_satisfaction.png",  # Relative to project output/; "" for text-only
       },
   ]
   ```
3. Set `SLIDES = True` in `0_0filepath.py` and run `survey run --through 10` (auto-prefers `local_overrides/assets/reference.pptx`; per-project override via `REFERENCE_PPTX` in `step_options.py`).

#### 11. Qualitative Comment Integration (`src/11qual/`, Human + AI-Assisted)
1. List quantitative findings needing "why" context in `src/11qual/11.1_1rawtx.txt`.
2. Search matching open-ended columns in **`data/1.2qual.csv`** (each column is compacted independently—**row numbers do not represent respondent IDs**). Use `helperfunction/11qual/11.0note.txt` to summarize themes and quotes into `11.1_1rawtx.txt`, strictly stripping names, emails, or identifying subgroup combinations.
3. Fold verified qualitative paragraphs into `9.1_2dynamic.ipynb` and `10.1dynamic.ipynb` (removing redundant "gather future student feedback" action items), then re-run `survey run --through 10` for final deliverables.

</details>

---

### Step 12 (Optional): Student-Level Regression Prep & Retention Modeling (`12.*`, `output/12_*`)

After running at least **Step 1–3**, use the two-round workflow to export one-row-per-student **`output/12_student_regression_ready.xlsx`** (full methodology in `REG_PREP_GUIDE.md`):

```bash
survey reg-prep   # Round 1: review Encoding_Audit / PCA_Loadings / output/12_reg_prep_guide.txt draft
                  # Round 2: confirm cleanly named REG_COMPOSITES in step_options.py & re-run (~1s; verify α & VIF < 5)
```

<details>
<summary><strong>Click to expand: Connecting to Downstream Retention Modeling (<code>examples/retention_modeling/</code>)</strong></summary>

1. Place your official Enrollment / GPA / Retention table in **`examples/retention_modeling/data/`**.
2. Point `SURVEY_SOURCES` in **`examples/retention_modeling/config.py`** to `../2026_student_survey/output/12_student_regression_ready.xlsx`:
   - **Longitudinal waves of the same survey:** use the **same `prefix`** (stacks vertically before left-joining on `(ppid, cohort_year)`).
   - **Multiple distinct surveys in the same year:** use **different `prefix`** values (merges horizontally without collisions).
3. Run `python examples/retention_modeling/run_retention.py --check`, then `python examples/retention_modeling/run_retention.py`.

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

## Repository & File Guide + Customization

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

</details>

### Institutional Customization (Single-Repo & Gitignored `local_overrides/`)

Maintain **one** local repository for both open-source updates and your institution's private branding/rules with zero risk of pushing internal files to GitHub—simply drop private assets into **`local_overrides/`** (auto-loaded at runtime and strictly ignored by `.gitignore` and `pip wheel`; see [`local_overrides/README.md`](local_overrides/README.md)):

| Customization Goal | Recommended Gitignored Local Override (`local_overrides/`) | Per-Project / Shared Alternative |
|---|---|---|
| **PDF Report Logo & LaTeX Template** | `local_overrides/assets/IR.png` (and optional `report.tex`); auto-loaded in Stage 9 | Set `PDF_TEMPLATE` in `step_options.py` |
| **PowerPoint Slide Master** | `local_overrides/assets/reference.pptx`; auto-loaded in Stage 10 | Set `REFERENCE_PPTX` in `step_options.py` |
| **Institutional Recode Rules & Persistent Map** | Drop **`local_overrides/recode_map.xlsx`** (no-code Excel, auto-loaded everywhere) or edit `local_overrides/recode_rules.py` | Set `RECODE_MAP_FILE` / `RECODE` in `0_1.3recode_options.py` |
| **Private Internal Notes & Prompts** | Store inside `local_overrides/notes/` (never tracked by Git) | Public neutral notes live in `helperfunction/` |
| **Extend Default Answer & Group Display Orders** (applies across all projects) | Insert options in desired order in `helperfunction/0.setup/0_5.1nameOrder_sec.py` (`ANSWER_ORDER` / `GROUP_ORDER` / `SUBANSWER_ORDER`; case-insensitive, instant under `-e` install) | Per-project override: comment out the import in `src/0.setup/0_5.1nameOrder_sec.py` and set `ANSWER_ORDER = [...]` |
| **Adjust Privacy & Statistical Thresholds** | `MASK_N`, `WILSON_UNSTABLE_PP`, `USE_FISHER_FALLBACK` in `helperfunction/0.setup/0_7tableau.py` | Override in project `0_7tableau.py` |
| **Override Any Single Pipeline Step** | Create `src/<step_path>.py` in a project defining `def run(p): ...` | Runs automatically with a `[local]` tag |

> **Daily Private Workflow & `.gitignore` Tips:**
> - `local_overrides/*` (except `README.md` and `recode_rules.example.py`) and `examples/**/data|output/*` are already ignored—no `.gitignore` edits are needed for everyday private files.
> - Only edit the root `.gitignore` if you add a private folder *outside* `local_overrides/` (if a file was already tracked before being ignored, untrack it safely with `git rm --cached <path>`).
> - Run `survey check` to inspect active `local_overrides/` files, check `git status -uall` before pushing, and never use `git add -f` on private directories.

<details>
<summary><strong>Click to expand: Per-Project Standalone Settings Cheat Sheet (Customize ONE survey without affecting other projects or shared defaults)</strong></summary>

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
