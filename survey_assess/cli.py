"""全局命令行工具 `survey` 与项目内 `run.py` 统一入口。

全局命令示例（任意目录可用）：
  survey new 2026_student_survey [--raw path/to/raw.xlsx] [--population path/to/pop.xlsx] [--history path/to/history.csv] [--year 2026] [--dest .] [--template path/to/prev_project]
  survey inspect [project_dir]
  survey check [project_dir]
  survey run [project_dir] [--through 7] [--dry-run] [--only-reg-prep]
  survey reg-prep [project_dir] [--dry-run]
  survey status [project_dir]
  survey demo [--dest ./demo_survey_run] [--n 60]
  survey list
"""
import argparse
from pathlib import Path
import sys

from .project_ops import (
    check_project,
    inspect_raw,
    list_steps,
    new_project,
    project_status,
    run_demo,
    run_pipeline,
    run_reg_prep,
)


def _build_global_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="survey",
        description="问卷分析与回归特征准备全局命令行工具（survey-assess）。",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # survey new
    p_new = sub.add_parser("new", help="基于内置最新模板创建新问卷项目（可选从往年项目安全继承规则字典）")
    p_new.add_argument("name", help="新项目文件夹名（如 2026_student_survey）")
    p_new.add_argument("--raw", default=None, help="可选：原始数据文件路径（xlsx/csv），自动拷入 data/ 并更新 RAW_FILE")
    p_new.add_argument(
        "--population",
        "--pop",
        dest="population",
        default=None,
        help="可选：校内人口名册路径（xlsx/csv），自动拷入 data/ 并更新 0_2population.py 的 POP_FILE",
    )
    p_new.add_argument(
        "--history",
        default=None,
        help="可选：往年历史汇总表路径（xlsx/csv，如去年 data/4.3merged.csv），自动拷入 data/ 并更新 0_4history.py 的 HISTORY_FILE",
    )
    p_new.add_argument("--year", type=int, default=None, help="可选：调查年份整数（默认从项目名推断或取当年）")
    p_new.add_argument("--dest", default=".", help="可选：目标父目录（默认当前目录）")
    p_new.add_argument(
        "--template",
        default=None,
        help="可选：往年同类项目根目录（始终使用最新包骨架，仅按白名单继承规则字典与 step_options 参数，不覆盖 0_0filepath.py）",
    )

    # survey inspect
    p_ins = sub.add_parser("inspect", help="只读扫描原始问卷，导出列画像与配置草稿")
    p_ins.add_argument("project", nargs="?", default=".", help="项目目录（默认当前目录）")

    # survey check
    p_chk = sub.add_parser("check", help="开跑前体检：检查配置语法、类型、文件与占位符")
    p_chk.add_argument("project", nargs="?", default=".", help="项目目录（默认当前目录）")

    # survey run
    p_run = sub.add_parser("run", help="运行问卷分析流水线")
    p_run.add_argument("project", nargs="?", default=".", help="项目目录（默认当前目录）")
    p_run.add_argument("--through", type=int, choices=range(1, 13), default=11, help="运行到指定阶段（1–12，默认 11）")
    p_run.add_argument("--dry-run", action="store_true", help="仅预览本次将执行的步骤及来源，不执行")
    p_run.add_argument("--only-reg-prep", action="store_true", help="跳过前 11 步，仅运行第 12 步回归特征准备")
    p_run.add_argument("--list", action="store_true", help="列出全部编号步骤")

    # survey reg-prep
    p_reg = sub.add_parser("reg-prep", help="快捷运行第 12 步：相关性/PCA 探索 + 学生级回归宽表导出")
    p_reg.add_argument("project", nargs="?", default=".", help="项目目录（默认当前目录）")
    p_reg.add_argument("--dry-run", action="store_true", help="仅预览第 12 步计划")

    # survey status
    p_st = sub.add_parser("status", help="查看当前项目 data/ 与 output/ 产出进度")
    p_st.add_argument("project", nargs="?", default=".", help="项目目录（默认当前目录）")

    # survey demo
    p_demo = sub.add_parser("demo", help="10 秒一键体验：生成纯合成 60 人模拟问卷并跑通第 1–7 步 + 第 12 步")
    p_demo.add_argument("--dest", default="./demo_survey_run", help="演示项目输出目录（默认 ./demo_survey_run）")
    p_demo.add_argument("--n", type=int, default=60, help="合成学生人数（默认 60）")
    p_demo.add_argument("--seed", type=int, default=2026, help="随机种子（默认 2026）")
    p_demo.add_argument("--setup-only", action="store_true", help="仅生成合成数据与配置，不自动执行流水线")

    # survey list
    sub.add_parser("list", help="列出全部流水线步骤编号")

    return parser


def main(argv: list[str] | None = None) -> int:
    """全局 `survey` 命令主入口（由 pyproject.toml [project.scripts] 注册）。"""
    parser = _build_global_parser()
    ns = parser.parse_args(argv)

    try:
        if ns.command == "new":
            new_project(
                name=ns.name,
                raw=ns.raw,
                year=ns.year,
                dest=ns.dest,
                template_dir=ns.template,
                population=ns.population,
                history=ns.history,
            )
            return 0
        if ns.command == "inspect":
            inspect_raw(ns.project)
            return 0
        if ns.command == "check":
            return check_project(ns.project)
        if ns.command == "run":
            if ns.list:
                print("\n".join(list_steps()))
                return 0
            run_pipeline(
                project=ns.project,
                through=ns.through,
                dry_run=ns.dry_run,
                only_reg_prep=ns.only_reg_prep,
            )
            return 0
        if ns.command == "reg-prep":
            run_reg_prep(project=ns.project, dry_run=ns.dry_run)
            return 0
        if ns.command == "status":
            return project_status(ns.project)
        if ns.command == "demo":
            run_demo(dest=ns.dest, n_students=ns.n, seed=ns.seed, run_stages=not ns.setup_only)
            return 0
        if ns.command == "list":
            print("\n".join(list_steps()))
            return 0
    except (FileNotFoundError, FileExistsError, ValueError) as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1
    return 0


def run_project_entry(project_dir: str | Path, argv: list[str] | None = None) -> int:
    """兼容项目根目录 `python run.py --check / --inspect / --new / --through 7 / --only-reg-prep` 的统一调度函数。"""
    proj = Path(project_dir).expanduser().resolve()
    args = list(sys.argv[1:] if argv is None else argv)

    if args and args[0] == "--new":
        p = argparse.ArgumentParser(prog="python run.py --new")
        p.add_argument("name")
        p.add_argument("--raw", default=None)
        p.add_argument("--population", "--pop", dest="population", default=None)
        p.add_argument("--history", default=None)
        p.add_argument("--year", type=int, default=None)
        p.add_argument("--dest", default=None)
        p.add_argument("--template", default=None)
        ns = p.parse_args(args[1:])
        dest = ns.dest if ns.dest else str(proj.parent)
        try:
            new_project(
                name=ns.name,
                raw=ns.raw,
                year=ns.year,
                dest=dest,
                template_dir=ns.template,
                population=ns.population,
                history=ns.history,
            )
            return 0
        except (FileNotFoundError, FileExistsError, ValueError) as exc:
            print(f"[FAIL] {exc}", file=sys.stderr)
            return 1

    if "--inspect" in args:
        try:
            inspect_raw(proj)
            return 0
        except (FileNotFoundError, ValueError) as exc:
            print(f"[FAIL] {exc}", file=sys.stderr)
            return 1

    if "--check" in args:
        return check_project(proj)

    if "--status" in args:
        return project_status(proj)

    from helperfunction.pipeline import main as pipeline_main

    old_argv = sys.argv[:]
    try:
        sys.argv = ["run.py", *args]
        pipeline_main(proj)
    finally:
        sys.argv = old_argv
    return 0
