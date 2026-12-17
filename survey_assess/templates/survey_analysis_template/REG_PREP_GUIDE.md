# Stage 12 Guide: Student-Level Regression Feature Prep

Stage 12 distills raw survey items into interpretable, low-multicollinearity student-level predictors (`output/12_student_regression_ready.xlsx`, 1 row per unique student).

## Two-Round Workflow

1. **Round 1 (Exploration):** Run `survey reg-prep` (after at least `survey run --through 3`). Inspect `Encoding_Audit`, `PCA_Variance` (KMO >= 0.60, Bartlett p < 0.05), `PCA_Loadings`, `High_Corr_Pairs`, `Dimension_Reliability` (Cronbach's alpha), and `output/12_reg_prep_guide.txt`.
2. **Round 2 (Confirm Composites):** Define named `REG_COMPOSITES`, `REG_REVERSE_ITEMS`, and `REG_KEEP_STANDALONE` in `step_options.py`, then re-run `survey reg-prep` (~1 second). Verify **VIF < 5** in `Variable_Dictionary`.

## Minimal Python Left-Join & Logit Template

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

For full multi-cohort retention modeling (non-response bias, 5-fold stratified LASSO CV, OR/AME, school comparisons), see `examples/retention_modeling/`.
