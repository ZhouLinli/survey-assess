# `helperfunction/` — Shared Analytics Engine & Institutional Defaults

This package contains the core 12-stage analytics engine for **`survey-assess`** (step modules, `*_prep.xlsx` diagnostic generators, shared defaults under `0.setup/`, and methodology reference notes).

> **Single-Hub Operational Manual:** Installation, Steps 0-12 walkthroughs, `helperfunction/0.setup/` defaults, `local_overrides/` customization, and FAQs are maintained in the repository root:
> - **[English Operational Manual (`README.md`)](../README.md)**
> - **[中文完整操作手册 (`README_zh.md`)](../README_zh.md)**

## 3-Layer Configuration Precedence

1. **Project-level (highest):** `src/0.setup/`, `step_options.py`, and per-step `[local]` overrides.
2. **Machine-wide private overrides (gitignored):** `local_overrides/assets/`, `local_overrides/recode_map.xlsx`, `local_overrides/recode_rules.py`, and `local_overrides/major_to_school.xlsx`.
3. **Shared defaults (`helperfunction/0.setup/`):** Edits take effect immediately across all projects under an editable install (`pip install -e ".[all,dev]"`). Lazy module exports live in `helperfunction/__init__.py` and stage orchestration in `helperfunction/pipeline.py`.
