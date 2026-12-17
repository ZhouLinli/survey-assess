"""Project entry point (works from any directory once `survey-assess` is installed).

You can also invoke global CLI commands directly:
  survey inspect | survey check | survey run --through 7 | survey reg-prep | survey status
"""
import os
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parent


def _ensure_installed_or_sibling():
    try:
        import survey_assess  # noqa: F401
        return
    except ImportError:
        shared = Path(os.environ.get("SURVEY_HELPER_ROOT", PROJECT.parent)).expanduser()
        if (shared / "survey_assess" / "__init__.py").is_file() or (shared / "helperfunction" / "__init__.py").is_file():
            sys.path.insert(0, str(shared))
            return
        raise SystemExit(
            "survey-assess package not found. Install it once in editable mode:\n"
            "  python -m pip install -e /path/to/survey-assess"
        )


if __name__ == "__main__":
    _ensure_installed_or_sibling()
    from survey_assess.cli import run_project_entry
    raise SystemExit(run_project_entry(PROJECT))
