"""Unified entry point for the global `survey` CLI and project-level `run.py`.

Global CLI examples (runnable from any directory):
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
        description="Global CLI for IR survey analysis, statistical testing, and student-level regression prep (survey-assess).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # survey new
    p_new = sub.add_parser("new", help="Create a new survey project from the built-in template (optionally inherit rules from a prior project)")
    p_new.add_argument("name", help="New project folder name (e.g., 2026_student_survey)")
    p_new.add_argument("--raw", default=None, help="Optional path to raw survey export (.xlsx/.csv); copied into data/ and linked in RAW_FILE")
    p_new.add_argument(
        "--population",
        "--pop",
        dest="population",
        default=None,
        help="Optional path to institutional roster (.xlsx/.csv); copied into data/ and linked in 0_2population.py (POP_FILE)",
    )
    p_new.add_argument(
        "--history",
        default=None,
        help="Optional path to prior-year summary table (.xlsx/.csv, e.g., prior data/4.3merged.csv); copied into data/ and linked in 0_4history.py (HISTORY_FILE)",
    )
    p_new.add_argument("--year", type=int, default=None, help="Optional integer survey year (inferred from project name or current year by default)")
    p_new.add_argument("--dest", default=".", help="Optional parent directory for the new project (default: current directory)")
    p_new.add_argument(
        "--template",
        default=None,
        help="Optional prior-year project directory (uses the latest built-in skeleton and safely inherits allowlisted rule dicts without overwriting 0_0filepath.py)",
    )

    # survey inspect
    p_ins = sub.add_parser("inspect", help="Read-only scan of raw survey export; writes column profile and setup draft")
    p_ins.add_argument("project", nargs="?", default=".", help="Project directory (default: current directory)")

    # survey check
    p_chk = sub.add_parser("check", help="Preflight check for config syntax, types, input files, and template placeholders")
    p_chk.add_argument("project", nargs="?", default=".", help="Project directory (default: current directory)")

    # survey run
    p_run = sub.add_parser("run", help="Run the survey analysis pipeline")
    p_run.add_argument("project", nargs="?", default=".", help="Project directory (default: current directory)")
    p_run.add_argument("--through", type=int, choices=range(1, 13), default=11, help="Run through the specified stage (1-12, default: 11)")
    p_run.add_argument("--dry-run", action="store_true", help="Preview planned steps and script sources without executing")
    p_run.add_argument("--only-reg-prep", action="store_true", help="Skip Stages 1-11 and run only Stage 12 regression feature prep")
    p_run.add_argument("--list", action="store_true", help="List all numbered pipeline steps")

    # survey reg-prep
    p_reg = sub.add_parser("reg-prep", help="Shortcut to run Stage 12: correlation/PCA diagnostics + student-level regression dataset")
    p_reg.add_argument("project", nargs="?", default=".", help="Project directory (default: current directory)")
    p_reg.add_argument("--dry-run", action="store_true", help="Preview Stage 12 execution plan without executing")

    # survey status
    p_st = sub.add_parser("status", help="Show data/ and output/ progress, last run audit, and *_prep.xlsx review checklist")
    p_st.add_argument("project", nargs="?", default=".", help="Project directory (default: current directory)")

    # survey demo
    p_demo = sub.add_parser("demo", help="10-second demo: generate a 60-student synthetic survey and run Stages 1-7 + Stage 12")
    p_demo.add_argument("--dest", default="./demo_survey_run", help="Output directory for the demo project (default: ./demo_survey_run)")
    p_demo.add_argument("--n", type=int, default=60, help="Number of synthetic students (default: 60)")
    p_demo.add_argument("--seed", type=int, default=2026, help="Random seed (default: 2026)")
    p_demo.add_argument("--setup-only", action="store_true", help="Generate synthetic data and configs only; skip running the pipeline")

    # survey list
    sub.add_parser("list", help="List all numbered pipeline steps")

    return parser


def main(argv: list[str] | None = None) -> int:
    """Main entry point for the global `survey` CLI (registered in pyproject.toml [project.scripts])."""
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
    """Unified dispatcher for project-level `python run.py --check / --inspect / --new / --through 7 / --only-reg-prep`."""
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
