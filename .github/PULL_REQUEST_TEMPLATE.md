## Summary
Briefly describe the bug fix, feature, or documentation improvement in this pull request.

Related issue: Closes #(issue number)

## Type of Change
- [ ] Bug fix (non-breaking change that fixes an issue)
- [ ] New feature (non-breaking change that adds functionality)
- [ ] Documentation / example update
- [ ] Refactoring or test coverage improvement

## Verification Checklist
- [ ] `pytest -v` passes locally
- [ ] `survey demo --dest /tmp/pr_demo` runs cleanly (if pipeline/CLI touched)
- [ ] `python examples/retention_modeling/run_retention.py --demo` runs cleanly (if retention example touched)
- [ ] Confirmed **zero student PII, real credentials, local machine absolute paths, or institutional logos** were added
- [ ] Updated `README.md` / `README_zh.md` if user-facing behavior changed
