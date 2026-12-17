# Student Retention Modeling Template (`examples/retention_modeling`)

Pairs directly with `survey-assess` Stage 12 (`output/12_student_regression_ready.xlsx`) to merge single- or multi-cohort survey features onto official institutional **Enrollment / GPA / Retention** records.

## Quick Start

```bash
cd examples/retention_modeling
python -m pip install -r requirements.txt
python run_retention.py --demo
```

For real data, place your Enrollment/GPA/Retention table in `data/`, configure `SURVEY_SOURCES` in `config.py` (same `prefix` stacks multi-year cohorts vertically; distinct `prefix` values merge distinct surveys horizontally), then run:

```bash
python run_retention.py --check
python run_retention.py
```

Outputs include `output/retention_model_report.xlsx` (10 sheets), `output/charts/*.png` (4 charts), `output/student_risk_scores_INTERNAL.xlsx` (internal advising use only), and `output/merged_student_panel.csv`.
