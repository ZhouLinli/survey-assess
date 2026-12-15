# Contributing & Release Guide

Thank you for your interest in improving **`survey-assess`** for the Institutional Research (IR) and higher-education assessment community!

All bug reports, methodological suggestions, feature requests, and questions are tracked through [GitHub Issues](https://github.com/ZhouLinli/survey-assess/issues).

---

## 1. Local Development Setup

```bash
git clone https://github.com/ZhouLinli/survey-assess.git
cd survey-assess
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[all,dev]"
pytest -v
```

Verify the CLI and both built-in synthetic demos:

```bash
survey list
survey demo --dest /tmp/demo_survey_check
python examples/retention_modeling/run_retention.py --demo
```

> **Note:** Running `run_retention.py --demo` writes synthetic files under `examples/retention_modeling/data/` and `output/`, which are excluded by `.gitignore`. Clean them or verify `git status` is spotless before opening a pull request.

---

## 2. Contribution Standards

- **Zero PII / Zero Institutional Branding:** Never commit real student records, institutional logos, internal URLs, access credentials, or local machine absolute paths (`<HOME_DIR>/...`). All tests and examples must use 100% synthetic data.
- **Backward Compatibility:** Keep existing `helperfunction` exports, `STEPS` order, and `survey` CLI flags backward compatible for downstream survey projects.
- **Statistical Transparency:** Any changes to privacy masking (`MASK_N`), Wilson confidence intervals, Fisher fallback, PCA/Cronbach's α, or retention modeling must be documented clearly and accompanied by unit/smoke tests in `tests/`.
- **Clean Pull Requests:** Keep PRs focused on a single bug fix or enhancement, run `pytest -v`, and describe the institutional research motivation and verification steps in the PR template.

---

## 3. Publishing a GitHub Release (Maintainer Reference)

1. Run full verification:
   - `pytest -v`
   - `survey demo --dest /tmp/release_demo`
   - `python examples/retention_modeling/run_retention.py --demo`
   - Confirm no sensitive strings, cached build artifacts, or student data exist in the working tree.
2. Update version in `pyproject.toml` and `survey_assess/__init__.py`.
3. Tag and push:
   ```bash
   git add -A
   git commit -m "Release v1.0.0"
   git tag -a v1.0.0 -m "v1.0.0"
   git push origin main --tags
   ```
4. Create a release from the tag on [GitHub Releases](https://github.com/ZhouLinli/survey-assess/releases).

### Optional: Publishing to PyPI

```bash
python -m pip install --upgrade build twine
rm -rf dist/ build/ *.egg-info
python -m build

# Verify wheel contents (templates & neutral assets included; examples/tests/docs excluded)
python -m zipfile -l dist/*.whl

# TestPyPI dry run (recommended), then production PyPI
twine upload --repository testpypi dist/*
twine upload dist/*
```
