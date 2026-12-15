"""项目快捷入口（已安装 survey-assess 软件包时，在电脑任意目录均直接可用）。

你也可以直接在终端使用全局命令：`survey inspect` / `survey check` / `survey run --through 7` / `survey reg-prep`。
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
            "未检测到 survey-assess 软件包。请先在软件包目录执行一次可编辑安装：\n"
            "  python -m pip install -e /path/to/survey_assess_pkg"
        )


if __name__ == "__main__":
    _ensure_installed_or_sibling()
    from survey_assess.cli import run_project_entry
    raise SystemExit(run_project_entry(PROJECT))
