# Survey Analysis Project Guide (`survey-assess`)

This project is a **thin-shell configuration workspace** runnable from any directory once **`survey-assess`** is installed.
All core analytics, diagnostic workbooks, and shared institutional defaults are provided by the installed `survey-assess` package.

---

## Standard Workflow (Aligned 1-to-1 with `src/`, `data/`, and `--through N`)

```bash
# Step 0: Profile raw headers, adjust src/0.setup/, and run preflight checks
survey inspect                # Writes output/0_raw_profile.csv & output/0_setup_draft.txt
survey check                  # Confirm zero [FAIL] errors
survey run --dry-run --through 8

# Steps 1-3: Clean, Auto-NA, roster merge & current-year statistics
survey run --through 1        # Step 1: clean, quant/qual split & 1.3_0recode_prep.xlsx audit
survey run --through 3        # Steps 2-3: roster merge, derived vars & current-year percentages
                              # Preview output/execution_log.md (VS Code: Cmd+Shift+V)

# Step 4 (Optional): Align prior-year historical data
survey run --through 4        # Missed recodes -> 4.1_2ai_recode_prompt.txt; wording -> 4.1_2ai_match_prompt.txt

# Steps 5-8: Export Tableau workbook, grouped chartbooks & starter report drafts
survey run --through 7        # Writes output/7.1tableau.xlsx & output/7.2group_effects.xlsx (Δpp + 95% CI + OR)
survey run --through 8        # Exports APA N=/n= PNGs, _forest/ plots, two-part report_for_siggroup.docx & prompts
survey status                 # Check milestones, last execution log & priority *_prep.xlsx items

# Steps 9-11 (Optional): Formal reports / slides / qualitative synthesis (Quarto required for 9-10)
survey run --through 9
survey run --through 10

# Step 12 (Optional): Student-level regression prep (see REG_PREP_GUIDE.md)
survey reg-prep
```

> Backward-compatible wrapper: `python run.py --inspect / --check / --through 8 / --only-reg-prep` remains supported.

## Overriding a Single Pipeline Step Locally
Create a script at the matching step path (e.g., `src/3.clean_pct/3.5filter_pct.py`) defining `def run(p): ...`. The pipeline automatically runs your local file and marks it `[local]`.
