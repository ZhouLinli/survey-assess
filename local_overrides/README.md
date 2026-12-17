# Local Institutional Overrides (`local_overrides/`)

Keep **all** institution-specific branding, private recode rules, and internal operational notes right here—so you can maintain a **single repository** (`pip install -e ".[all,dev]"`) without ever risking accidental commits to GitHub!

> **Git Privacy Guarantee:** `.gitignore` ignores **everything** inside `local_overrides/` except this `README.md` and `recode_rules.example.py`. `MANIFEST.in` and `pyproject.toml` also exclude `local_overrides/` from `pip wheel` / PyPI builds.

---

## Automatic Override Slots

Place any of the following files into `local_overrides/` (no code edits required—`survey-assess` detects and loads them automatically, falling back to neutral defaults whenever absent):

| Local File Path (Gitignored) | Automatically Overrides |
|---|---|
| `local_overrides/assets/IR.png` | Stage 9 PDF report logo (replaces neutral `helperfunction/9pdf/assets/IR.png`) |
| `local_overrides/assets/report.tex` | Stage 9 PDF LaTeX template (replaces `helperfunction/9pdf/assets/report.tex`) |
| `local_overrides/assets/reference.pptx` | Stage 10 PowerPoint slide master (replaces neutral `helperfunction/10ppt/assets/reference.pptx`) |
| `local_overrides/recode_rules.py` | Extends/overrides shared recode rules (`LOCAL_RULES` / `FIS_RULES`) and custom `RECODE_PROFILE` dictionaries (`LOCAL_PROFILES` / `EARLIER_ADDITIONS`) |
| `local_overrides/recode_map.xlsx` (or `.csv`) | Persistent no-code institutional recode table (`question`, `raw_value`, `new_value`) automatically picked up by **all** survey projects on this machine |
| `local_overrides/major_to_school.xlsx` (or `.csv`) | Persistent, append-only institutional major-to-school & `program_group` master (`curriculum`, `school`, `program_group`, `school_num`, `review_status`, `added_date`, `added_by_project`, `notes`); constrains guessing to your institution's exact schools and auto-appends new curricula as `Needs Review` without ever overwriting existing rows |
| `local_overrides/notes/*.txt` | Private institutional notes, internal runbooks, or institution-specific AI prompts |

### Optional Environment Variable (Non-Editable Installs)
If you installed `survey-assess` without `-e` (editable mode), set an environment variable pointing to your local folder:

```bash
export SURVEY_ASSESS_LOCAL_DIR="/path/to/your/private_local_overrides"
```

### Quick Start for Your Institution
1. Copy `recode_rules.example.py` → `recode_rules.py` and add your institution's custom recode rules or legacy survey profiles.
2. Drop your official `IR.png` and widescreen `reference.pptx` into `local_overrides/assets/`.
3. Drop any internal-only notes into `local_overrides/notes/`.
4. Run `survey check` inside any survey project—active local overrides will appear in the `[OK]` diagnostic summary, while `git status` stays completely clean!

> **Security Tip:** Even though `local_overrides/` is gitignored, prefer a credential manager over plaintext credentials in `.txt` notes, and never run `git add -f local_overrides/`.
