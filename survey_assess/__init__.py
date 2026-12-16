"""survey_assess —— 问卷分析、统计检验与学生级回归准备 Python 软件包。

快速用法：
1) 在任意终端使用全局命令：
     survey new 2026_student_survey --raw raw.xlsx
     cd 2026_student_survey
     survey inspect && survey check && survey run --through 7
     survey reg-prep

2) 在任意 Jupyter Notebook / Python 脚本中直接调用函数：
     import survey_assess as sa
     sa.run_pipeline("./2026_student_survey", through=7)
     encoded, audit, meta = sa.encode_student_responses(df, id_col="ppid", year=2026)
     res = sa.explore_dimension_reduction(encoded, meta["encoded_item_cols"])
"""
__version__ = "1.3.0"

from .project_ops import (
    check_project,
    get_template_dir,
    inspect_raw,
    list_steps,
    new_project,
    project_status,
    run_demo,
    run_pipeline,
    run_reg_prep,
)

__all__ = [
    "__version__",
    "new_project",
    "inspect_raw",
    "check_project",
    "project_status",
    "list_steps",
    "run_demo",
    "run_pipeline",
    "run_reg_prep",
    "get_template_dir",
]


def __getattr__(name: str):
    """透传 helperfunction 中的全部核心分析函数与共享常量（如 single_pct、mask_small_groups、ANSWER_ORDER 等）。"""
    import helperfunction
    return getattr(helperfunction, name)
