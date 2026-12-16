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

**`survey-assess`** is an open-source, end-to-end Python toolkit for higher-education Institutional Research (IR)—transforming raw exports from Alchemer or Qualtrics into privacy-masked Tableau tables (with 95% Wilson confidence intervals and automatic Fisher exact test fallback), publication-ready charts and reports, and student-level regression-ready feature tables that plug directly into longitudinal retention models.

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

### Required
- **Python 3.10+**
- **Git** (for installing directly from GitHub)
- Core Python dependencies installed automatically: `pandas>=2.0`, `numpy>=1.24`, `openpyxl>=3.1`, `scipy>=1.11` (covers Stages 1–7, Wilson/Fisher testing, and Stage 12 PCA/VIF regression prep).

### Optional Extras
| Extra / System Tool | What It Enables |
|---|---|
| `survey-assess[viz]` | Stage 8–10 Altair PNG charts (`altair`, `vl-convert-python`), Word chart books (`python-docx`), YAML/Jupyter helpers (`PyYAML`, `jupyter`). |
| `survey-assess[modeling]` | Downstream retention modeling (`statsmodels`, `scikit-learn`, `matplotlib`). |
| `survey-assess[all]` | Installs both `[viz]` and `[modeling]` in one command. |
| **Quarto** (+ **LaTeX / TinyTeX**) | Optional system binaries required only for Stage 9 PDF/DOCX report rendering and Stage 10 PPTX slide rendering. Stages 1–8, Stage 12, and retention modeling run 100% in Python. |

### Install from GitHub

```bash
# Core installation (Stages 1–7 + Stage 12 regression prep)
pip install "git+https://github.com/ZhouLinli/survey-assess.git"

# Full installation (adds Stage 8–10 charts/reports + retention modeling dependencies)
pip install "survey-assess[all] @ git+https://github.com/ZhouLinli/survey-assess.git"
```

### Local Developer Installation (Editable Mode)

```bash
git clone https://github.com/ZhouLinli/survey-assess.git
cd survey-assess
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[all,dev]"
survey list
```

> **Which installation method should I choose?**
> - **Standard GitHub install (`pip install "git+..."`)**: Best if you only want to run the default pipeline without editing shared rules (if you also use `local_overrides/`, set `export SURVEY_ASSESS_LOCAL_DIR=/path/to/local_overrides`).
> - **Editable install (`pip install -e ".[all,dev]"`)**: **Recommended** if you store institutional logos/masters/rules in `local_overrides/` inside this cloned repo, or want edits to `helperfunction/` to take effect immediately across all projects.

### Verify Your Installed Version & Active Path

If you previously installed an older version or use multiple virtual/Conda environments, confirm which copy of `survey-assess` is active:

```bash
pip show survey-assess
which survey
python -c "import survey_assess as sa, helperfunction as hf; print('version:', sa.__version__); print('pkg:', sa.__file__); print('helper:', hf.__file__); print('overrides:', hf.describe_active_local_overrides())"
```

To cleanly switch from an older installation or upgrade to the latest version:

```bash
pip uninstall -y survey-assess
# Then re-run either the GitHub install or `pip install -e ".[all,dev]"` inside your cloned repo
```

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

## Step-by-Step Guide (Running Your Own Survey)

### Step 1: Create a Clean New Project

Run the command from **any directory** where you want to store your survey project:

```bash
# Option A: Start from the built-in minimal template
survey new 2026_student_survey --raw path/to/raw_export.xlsx
cd 2026_student_survey

# Option B: Reuse a prior year's survey rules + import this year's raw data + lock the year
survey new 2027_student_survey \
  --template path/to/2026_student_survey \
  --raw path/to/2027_raw.csv \
  --year 2027
cd 2027_student_survey
```

- **Minimal skeleton (~25 files, zero boilerplate step scripts):** Automatically scaffolds a clean project backed by the shared `helperfunction` engine.
- **Annual survey reuse (`--template`):** For recurring annual instruments (e.g., Student Satisfaction, Campus Climate, First-Year Experience), you do not need to re-enter `RECODE`, `COLUMN_RENAME`, `SECTIONS`, or `step_options.py` from scratch—pass last year's project directory via `--template`.
- **Automatic raw data import (`--raw`):** Copies your raw `.xlsx` / `.csv` export into `data/` and writes `RAW_FILE` automatically (or you can place it in `data/` manually later).
- **Year locking (`--year`):** Automatically infers and locks the integer `YEAR` from the folder name (preventing cross-year drift on reruns). Pass `--year` explicitly whenever the folder name differs from the analysis year (e.g., folder named `2027_...` analyzing a `2026` survey).
- **Important:** Always `cd` into the newly created project folder before running the commands below.

#### How `--template` Works & Where to Make Incremental Edits

`survey new <new_project> --template <prior_project>` uses a two-step **"Fresh Package Skeleton + Whitelisted Rule Inheritance"** mechanism instead of blindly copying an old directory:

1. **Always builds the skeleton from the latest built-in template** so `0_0filepath.py`, `run.py`, `step_options.py`, and documentation stay 100% aligned with your installed `survey-assess` version (never carrying over outdated scripts or missing parameters).
2. **Statically parses 9 whitelisted rule files via Python AST** (`0_1.1`, `0_1.2`, `0_1.3`, `0_3.0`, `0_5.1`, `0_6.2`, `0_7`, `0_8`, and `step_options.py`) without executing old code—inheriting only uppercase configuration variables that exist in the new template and are non-empty, while preserving all new defaults and comments and never copying old `data/` or `output/`.

**What to review/edit incrementally after using `--template`:**
Unchanged rules from last year are already inherited; you only need to adjust **this year's changes**:

- **Raw file & respondent ID (`src/0.setup/0_0filepath.py`):** If you omitted `--raw`, set `RAW_FILE` to your file in `data/`; if your respondent key is not `'ppid'`, update `ID`.
- **Annual roster & historical files (`src/0.setup/0_2population.py` & `0_4history.py`):** Point `POP_FILE` / `HISTORY_FILE` / `QA_MAP_FILE` to this year's roster and historical trend files (never copied automatically from last year).
- **Column selection & ID renaming (`src/0.setup/0_1.1kept_col.py`):** Append new column mappings to `RENAME`, `KEEP`, or `EXCLUDE`:
  ```python
  RENAME = {
      "Response ID": "ppid",
      # Inherited rules remain above; append any newly added columns for this year below
  }
  ```
- **Value recoding & duplicate question stems (`src/0.setup/0_1.3recode_options.py`):** If Stage 1.4 flags duplicate cleaned stems (e.g., two `"Other"` columns), update `COLUMN_RENAME`, `RECODE`, or `RECODE_BY_QUESTION`:
  ```python
  COLUMN_RENAME = {
      # Inherited mappings from last year are preserved here; add/edit as needed
      "Original Duplicate Col 1": "Other_Academic",
      "Original Duplicate Col 2": "Other_Support",
  }
  ```
- **Multi-select groups, numeric items, sections & group labels:** Update `MULTI` / `NUMERIC` in `0_3.0setup_questions.py`, `SECTIONS` in `0_5.1nameOrder_sec.py`, and `TEST_GROUPS` / `GROUP_LABELS` in `0_7tableau.py`.
- **Derived variables, positive rollups & Stage 12 regression dimensions:** Edit the corresponding dicts/lists directly in root `step_options.py`.

---

### Step 2: Profile Your Raw Export (Read-Only)

```bash
survey inspect
```

Inspect `output/0_raw_profile.csv` and `output/0_setup_draft.txt` to verify candidate ID columns, metadata columns, open-ended text items, numeric items, and multi-select column groups before editing your config files.

---

### Step 3: Run Pre-Flight Checks & Preview Execution Plan

Always validate syntax, types, and file paths after editing any configuration file:

```bash
survey check
survey run --dry-run --through 7
```

---

### Step 4: Run in Stages & Verify Checkpoints

```bash
survey run --through 1    # Clean & split quant/qual; inspect data/1.2qual.csv, 1.2quan.csv & 3.0numeric_candidates.csv
survey run --through 7    # Export output/7.1tableau.xlsx (privacy-masked + Wilson 95% CI + Fisher fallback)
survey run --through 8    # Export Altair PNGs + Word chart book (requires CHARTS = True in 0_0filepath.py)
survey reg-prep           # Run Stage 12 (Round 1: inspect PCA/α; Round 2: confirm REG_COMPOSITES in step_options.py)
survey status             # Inspect generated artifacts & next recommended step
```

#### Built-In Diagnostic Prep Checkpoints (`data/*_prep.xlsx`)

Before any high-risk cleaning, merging, or matching step executes, `survey-assess` automatically writes a **diagnostic checkpoint Excel table** containing **`flag`** (`ERROR` rows sorted to the top) and copy-pasteable **`suggestion`** columns. Even when the next step halts on a configuration conflict, the prep table is already saved in `data/` so you can open it and fix the issue in seconds:

| Diagnostic Table (in `data/`) | Runs Before | What It Flags & Suggests (`flag` + `suggestion`) |
|---|---|---|
> **Privacy & Column-Drop Best Practice:** Redundant IDs (`Response ID`), direct PII/identifiers (`First Name`, `Last Name`, `Email` when `POP_FILE` is not used), and platform metadata (`Time Started`, `IP Address`, `Country`, `Is Manager`, `Job Title`, `Source`) are dropped directly rather than copied into `1.2qual.csv` (which is for open-ended comments) or a separate PII workbook—minimizing sensitive data sprawl while `0_raw_profile.csv` and `1.1_0select_col_prep.xlsx` record column-level audit logs.

| **`1.1_0select_col_prep.xlsx`** | `1.1select_col.py` | Auto-detected `ppid` (`PPID_VALUE_PATTERN`, default `^P0000`), auto-dropped platform metadata (`Time Started`, `IP Address`, `Country`, `Is Manager`, `Job Title`, `Source`, etc.) & redundant IDs, `FIRST_QUESTION`/`KEEP`/`EXCLUDE` errors, plus `CANDIDATE_DROP_META` hints. |
| **`1.2_0qualquan_prep.xlsx`** | `1.2qualquan.py` | Full quant/qual routing audit (`decision`, `reason`, `unique_n`, `unique_ratio`); auto-routes write-in cues (`Please specify`, `self-describe`, `Write In`, `::`), long text, and arbitrary free-text (`>10` unique non-numeric values) to `1.2qual.csv`, while keeping pure checkboxes & numeric items in `1.2quan.csv`. |
| **`1.4_0rename_col_prep.xlsx`** | `1.4rename_col.py` | Full `old_name` → `after_exact_rename` → `new_name` table with `sample_values`; flags duplicate cleaned stems (e.g., two `"Other"` columns) or empty stems with ready-to-paste `QUAL_COLUMNS` / `COLUMN_RENAME` fixes. |
| **`2.1_2_0merge_gp_prep.xlsx`** | `2.1_2merge_gp.py` | Roster-survey column overlaps, duplicate roster keys, missing merge keys, and low match rates (runs when `POP_FILE` is set). |
| **`3.0_0setup_prep.xlsx`** | `3.0_1SETUP_Q.py` & `3.0_3dedupppid.py` | Missing `MULTI`/`NUMERIC` column names (with fuzzy-matched suggestions from `1.5clear_q.csv`), non-numeric strings in `NUMERIC`, missing/null `ID` rows, and duplicate ID counts. |
| **`4.1_2map_fullqa.xlsx`** | `4.2update_history.py` | Unmatched historical question-answer keys with fuzzy-matched `current_qa` suggestions for `QA_MAP_FILE` (runs when `HISTORY_FILE` is set). |

<details>
<summary><strong>Quick-Fix Example: Handling <code>1.4 重名题干：['Other', 'Other']</code></strong></summary>

1. Open **`data/1.4_0rename_col_prep.xlsx`** — the colliding rows are automatically sorted to the top with `flag = ERROR: DUPLICATE_NEW_NAME`, showing each column's exact `old_name`, `new_name`, and `sample_values`.
2. Follow the **`suggestion`** column:
   - If the colliding columns are open-ended write-ins (e.g., `Other (please specify)`), copy their `old_name` into `QUAL_COLUMNS` inside `src/0.setup/0_1.2name_qual.py`.
   - If you want to keep them as quantitative columns, paste the suggested mapping into `COLUMN_RENAME` inside `src/0.setup/0_1.3recode_options.py`.
3. Re-run `survey check && survey run --through 1`.

</details>


#### Adding Historical Survey Data & Matching Wording Changes (Stage 4)

1. **Where to upload history data:** Place your prior-year table inside **`data/`** (`.csv` or `.xlsx`).
   - **Zero-effort annual carry-forward:** Last year's **`data/4.3merged.csv`** generated by `survey-assess` works out of the box as this year's `HISTORY_FILE` (`HISTORY_LAYOUT = "long"`, columns `question, answer, group, percent, total_n, count`).
   - Also supports `"item"` (`item, year, prt`), `"wide"` (`item` + 4-digit year columns), or `"auto"` detection, and accepts both `0–1` decimals and `"56%"` strings.
2. **Configure `src/0.setup/0_4history.py`:**
   ```python
   HISTORY_FILE = "lastyear_4.3merged.csv"
   HISTORY_LAYOUT = "long"     # or "auto" / "item" / "wide"
   QA_MAP_FILE = None          # Leave None on Round 1 to run auto-matching first
   ```
3. **Run & resolve wording changes:** Run `survey run --through 4`.
   - Stage `4.1_2` automatically applies **exact matching + case/whitespace/punctuation-normalized unique matching**.
   - If any reworded or retired items remain unmatched, the pipeline halts safely and writes three helper files in `data/`:
     - **`data/4.1_2map_fullqa.xlsx`**: diagnostic table with `flag`, fuzzy-matched `suggested_current_qa`, and `similarity`.
     - **`data/4.1_2qa_map_template.xlsx`**: ready-to-edit mapping workbook (fill in `current_qa` for reworded items, or leave blank to explicitly exclude retired items).
     - **`data/4.1_2ai_match_prompt.txt`**: ready-to-paste prompt containing only unmatched `history_qa` items and the `current_qa` catalog for fast AI-assisted matching with strict verbatim casing.
4. **Apply mapping & rerun:** Save your completed mapping file (e.g., `data/map_history_qa_current_qa.xlsx`), set `QA_MAP_FILE = "map_history_qa_current_qa.xlsx"` in `src/0.setup/0_4history.py`, and rerun `survey run --through 8`.

#### Grouped Charts & Word `.docx` Chart Books (Stage 8)

- **Why no `.docx` appeared after `--through 7`:** Charts and Word `.docx` chart books are generated in **Stage 8**. Ensure visualization extras are installed (`pip install "survey-assess[viz]"`), `CHARTS = True` in `src/0.setup/0_0filepath.py`, and run:
  ```bash
  survey run --through 8
  ```
- **Grouped output folders:** By default, Stage 8 writes separate chart folders and Word chart books (`report_for_<folder>.docx`) for `output/overall/`, `output/year/` (multi-year trend), and every demographic/crosstab `group_sec` detected in `7.1tableau.xlsx` (`AUTO_CHART_DEMO_GROUPS = True`; customize in `src/0.setup/0_8viz.py`).
- **Stale image cleanup (preserves `.docx`):** With `CLEAR_OLD_CHART_IMAGES = True` (default), every Stage 8 run removes **only** previous `.png`, `.jpg`, and `.jpeg` files in the target output folders while preserving all `.docx`, `.xlsx`, and `.pdf` deliverables.
---

### Step 5: Connect to Downstream Retention Modeling (`examples/retention_modeling/`)

- Place your official enrollment/retention table in `examples/retention_modeling/data/`.
- Point `SURVEY_SOURCES` in `examples/retention_modeling/config.py` to `../2026_student_survey/output/12_student_regression_ready.xlsx`:
  - **Multi-year longitudinal stacking:** use the **same `prefix`** (e.g., `"entry_survey"`) for 2025 + 2026 files to stack vertically before left-joining on `(ppid, cohort_year)`.
  - **Multiple surveys in the same year:** use **different `prefix`** values (e.g., `"entry_survey"` + `"end_of_year"`) to merge horizontally without column collisions.
- Run `python examples/retention_modeling/run_retention.py --check`, then `python examples/retention_modeling/run_retention.py`.

---

## Python API Usage (Jupyter Notebook / Scripts)

```python
import pandas as pd
import survey_assess as sa

# A. Orchestrate an entire project programmatically
sa.inspect_raw("./2026_student_survey")
sa.check_project("./2026_student_survey")
sa.run_pipeline("./2026_student_survey", through=7)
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

### How to Customize for Your Institution (Single-Repo & Gitignored `local_overrides/`)

Want to maintain **one** local repository for both open-source updates and your own institution's private branding/rules—with zero risk of pushing internal files to GitHub? Drop your private files into **`local_overrides/`** (automatically ignored by `.gitignore` and excluded from `pip wheel`, and auto-loaded at runtime; see [`local_overrides/README.md`](local_overrides/README.md)):

| Customization Goal | Recommended Gitignored Local Override (`local_overrides/`) | Per-Project / Shared Alternative |
|---|---|---|
| **PDF Report Logo & LaTeX Template** | Drop your logo at `local_overrides/assets/IR.png` (and optional `report.tex`). Auto-loaded in Stage 9! | Set `PDF_TEMPLATE` in `step_options.py`. |
| **PowerPoint Slide Master** | Drop your widescreen master at `local_overrides/assets/reference.pptx`. Auto-loaded in Stage 10! | Set `REFERENCE_PPTX` in `step_options.py`. |
| **Institutional Recode Rules & Legacy Profiles** | Copy `local_overrides/recode_rules.example.py` → `local_overrides/recode_rules.py` and define `LOCAL_RULES` / `LOCAL_PROFILES`. Auto-merged in Stage 1.3! | Set `RECODE` / `RECODE_BY_QUESTION` in `src/0.setup/0_1.3recode_options.py`. |
| **Private Internal Notes & Prompts** | Store institutional runbooks/prompts inside `local_overrides/notes/` (never tracked by Git). | Public neutral notes live in `helperfunction/`. |
| **Extend Answer & Group Display Orders** | Edit `ANSWER_ORDER`, `GROUP_ORDER`, or `SUBANSWER_ORDER` in `helperfunction/0.setup/0_5.1nameOrder_sec.py`. | Override per project in `src/0.setup/0_5.1nameOrder_sec.py`. |
| **Adjust Privacy & Statistical Thresholds** | Change `MASK_N`, `WILSON_UNSTABLE_PP`, or `USE_FISHER_FALLBACK` in `helperfunction/0.setup/0_7tableau.py`. | Override per project in `src/0.setup/0_7tableau.py`. |
| **Override Any Single Pipeline Step** | Create `src/<step_path>.py` inside a specific project defining `def run(p): ...`. | Automatically runs with a `[local]` tag. |

> **Tip:** Run `survey check` in any project to confirm which `local_overrides/` files are active on your machine. For non-editable installs, point `export SURVEY_ASSESS_LOCAL_DIR=/path/to/local_overrides` to your private folder.

#### Daily Private Workflow & `.gitignore` Rules

- **No `.gitignore` edits needed for everyday work:** The repository root `.gitignore` already ignores everything under `local_overrides/*` (keeping only `local_overrides/README.md` and `local_overrides/recode_rules.example.py`), as well as `examples/**/data/*` and `examples/**/output/*`.
- **Where to store new private files:** Drop any new internal `.txt`/`.md` notes or prompts into `local_overrides/notes/`, institutional logos/templates into `local_overrides/assets/`, and custom recode rules into `local_overrides/recode_rules.py`. They stay accessible in your single local repo and are never committed or packaged.
- **Verify before pushing:** Run `git status -uall` before `git commit` / `git push` — under `local_overrides/`, only `README.md` and `recode_rules.example.py` should ever be tracked. Never use `git add -f` on private files.
- **When & how to update `.gitignore`:** You only need to edit the root `.gitignore` if you place a new private file or folder *outside* `local_overrides/` (for example, adding `my_internal_docs/` as a new line in `.gitignore`). If a file was already tracked by Git before being added to `.gitignore`, untrack it while keeping your local copy via `git rm --cached <path>`.

---

## FAQ & Troubleshooting

1. **Will running `survey` or `run_retention.py --demo` accidentally commit real student data to GitHub?**
   No—both the repository root `.gitignore` and every scaffolded project's `.gitignore` exclude `data/*`, `output/*`, `examples/**/data/*`, `examples/**/output/*` (keeping only `.gitkeep`), and `local_overrides/*` (keeping only `README.md` and `recode_rules.example.py`). **Never force-add (`git add -f`) real student files or PII**, and always review open-ended comments (`1.2qual.csv`) for indirect identifiers before sharing externally.
2. **My student IDs (`ppid`) have leading zeros (e.g., `001042`)—will Excel strip them?**
   `survey-assess` reads raw files with `dtype=object` / `dtype=str`, forces Excel text formatting (`@`) on `ppid` in `12_student_regression_ready.xlsx`, and `examples/retention_modeling/` explicitly reads IDs as strings. When opening CSVs manually in Excel, import IDs as Text rather than double-clicking.
3. **Why does `survey inspect` or Stage 1 turn my 1–6 numeric Likert items into `Yes`/`No`?**
   By default, `USE_DEFAULT_RECODE = True` collapses common Likert scales for executive percentage reporting. Add any column whose raw scale or numeric sum you want to preserve into `RECODE_EXCLUDE` (in `0_1.3recode_options.py`) or `NUMERIC` (in `0_3.0setup_questions.py`). Note that **Stage 12 automatically reads pre-recode `1.2quan.csv`** (`REG_USE_RAW_LIKERT = True`) so full Likert variance is preserved for PCA and regression.
4. **Why do some rows show `percent_txt = "masked"` and `test_method = "fisher_mc"` in `7.1tableau.xlsx`?**
   Any subgroup with `total_n < MASK_N` (default `5`) is masked for privacy and excluded from significance tests so one tiny cell does not block testing across larger subgroups. Among unmasked subgroups, whenever any observed or expected cell count is `< 5`, Stage 7 automatically falls back from Pearson chi-square to Fisher's exact test (`fisher_exact` for 2×2, `fisher_mc` for R×2).
5. **Why did Stage 12 (`survey reg-prep`) flag `High (VIF ≥ 5)` on `survey_completion_rate` or `multi_cnt_*`?**
   In synthetic or small surveys where every student answered all single-select items and missingness only varies across multi-select options, `survey_completion_rate` can be linearly collinear with `multi_cnt_*`. Check `Variable_Dictionary` before modeling and drop redundant predictors or adjust `REG_EXCLUDE_COLS` / `REG_COMPOSITES`.
6. **Do I need Quarto or LaTeX installed to use `survey-assess`?**
   No. Stages 1–7, Stage 12 (`survey reg-prep`), and `examples/retention_modeling/` require only Python packages. Stage 8 requires `pip install "survey-assess[viz]"`. Only Stage 9 (PDF/DOCX rendering) and Stage 10 (PPTX rendering) invoke Quarto/LaTeX.
7. **Does `survey-assess` work with Qualtrics as well as Alchemer?**
   Yes. `survey inspect` recognizes both Alchemer (`Option:Question`) and Qualtrics (`Question - Option` / `Question:Option`) multi-select headers. For Qualtrics exports that include a second metadata row (ImportId/Question text), remove the extra header row before placing the file in `data/` or set `SHEET` / preprocessing cleanly.
8. **Can I merge multiple academic years AND multiple distinct surveys into `examples/retention_modeling/`?**
   Yes. In `examples/retention_modeling/config.py`, give longitudinal waves of the same instrument the **same `prefix`** (stacked vertically on `(ppid, cohort_year)`) and give distinct surveys in the same year **different `prefix`** values (merged horizontally with automatic prefixes). Always keep the official Enrollment/Retention table as the left table (`how="left"`) so non-respondents are preserved and non-response bias is explicitly modeled.
9. **How do I update shared rules once and have all my projects inherit the change?**
   Install in editable mode (`pip install -e ".[all]"`). Any edits to `helperfunction/0.setup/` or step modules immediately apply to every survey project on your machine without reinstalling.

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
  version      = {1.3.0},
  url          = {https://github.com/ZhouLinli/survey-assess},
  license      = {MIT}
}
```

## License

Copyright © 2026 Linli Zhou. Released under the [MIT License](LICENSE).
