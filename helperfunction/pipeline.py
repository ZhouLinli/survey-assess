"""Unified survey pipeline orchestrator (invoked by project `run.py` or `survey run`).

Key features:
1. Backward compatible: if a project defines `src/<step>.py`, it runs locally as a `[local]` override.
2. Thin-shell projects: steps without local wrappers run directly from built-in `helperfunction` modules
   using settings from `src/0.setup/` and `step_options.py`.
3. Preserves leading zeros and literal "None" answers; supports `--dry-run`, step timings, and error pointers.
"""
import argparse
import os
from pathlib import Path
import re
import runpy
from tempfile import NamedTemporaryFile
import time
from types import SimpleNamespace
import pandas as pd

STEPS = [
    '1.contact_Collect/1.1cleanUG.py',
    '1.contact_Collect/1.2responses.py',
    '1.contact_Collect/1.3contactlist.py',
    '1.contact_Collect/1.4responses_roster.py',
    '1.split_raw/1.1remove_nacol.py',
    '1.split_raw/1.1_0select_col_prep.py',
    '1.split_raw/1.1select_col.py',
    '1.split_raw/1.2qualquan.py',
    '1.split_raw/1.3recode_value.py',
    '1.split_raw/1.4_0rename_col_prep.py',
    '1.split_raw/1.4rename_col.py',
    '1.split_raw/1.5clarify_q.py',
    '2.add_var/2.0_1mutateVar_gp.py',
    '2.add_var/2.0_2mutateVar_splitinfo.py',
    '2.add_var/2.1_1pop_gp.py',
    '2.add_var/2.1_2_0merge_gp_prep.py',
    '2.add_var/2.1_2merge_gp.py',
    '2.add_var/2.2_1cols_multi2one.py',
    '2.add_var/2.2calc.py',
    '2.add_var/2.3crosstab_gp.py',
    '3.calc_pct/3.0_0setup_prep.py',
    '3.calc_pct/3.0_1SETUP_Q.py',
    '3.calc_pct/3.0_2SETUP_Ans.py',
    '3.calc_pct/3.0_3dedupppid.py',
    '3.calc_pct/3.1Multi_na2no.py',
    '3.calc_pct/3.2_1Multi_pct.py',
    '3.calc_pct/3.2_2MultiXdemo.py',
    '3.calc_pct/3.2_3Single_pct.py',
    '3.calc_pct/3.2_4SingleXdemo.py',
    '3.calc_pct/3.2_5num_sum.py',
    '3.calc_pct/3.2_5numsumXdemo.py',
    '3.calc_pct/3.3save_pct.py',
    '3.clean_pct/3.4_0clean_QA.py',
    '3.clean_pct/3.4dedup_ans.py',
    '3.clean_pct/3.5filter_pct.py',
    '3.clean_pct/3.6sum_pospct.py',
    '4.add_pct/4.0prep_current.py',
    '4.add_pct/4.1_1prep_history.py',
    '4.add_pct/4.1_2prep_fullmap.py',
    '4.add_pct/4.2update_history.py',
    '4.add_pct/4.3merge_historycurrent.py',
    '4.add_pct/4.4concat_grouppct.py',
    '5.order/5.1sec.py',
    '5.order/5.2subsec.py',
    '5.order/5.3ans_num.py',
    '5.order/5.4gp_sec.py',
    '5.order/5.5gp_num.py',
    '6.format/6.0_1sep_QA.py',
    '6.format/6.0_2sep_subA.py',
    '6.format/6.1_1short_ans.py',
    '6.format/6.1_2clear_ans.py',
    '6.format/6.2_1manual_longQ.py',
    '6.format/6.2_2manual_long_gpsec.py',
    '6.format/6.4add_txt.py',
    '6.format/6.5camel.py',
    '6.format/6.6select.py',
    '7.tableau/7.0maskn.py',
    '7.tableau/7.1_1sigtest.py',
    '7.tableau/7.1_2practicalSig.py',
    '7.tableau/7.final.tableau.py',
    '7.tableau/7.2group_effects.py',
    '8.pdf_viz/8.0pct_group.py',
    '8.pdf_viz/8.1define_viz.py',
    '8.pdf_viz/8.2unstakc_group.py',
    '8.pdf_viz/8.3unstack_singleAns.py',
    '8.pdf_viz/8.4stack_subAns.py',
    '8.pdf_viz/8.5viz_numsum.py',
    '8.pdf_viz/8.5_1forest_plot.py',
    '8.pdf_viz/8.6doc_viz.py',
    '8.pdf_viz/8.7prep_report.py',
    '9pdf/9.2_3render_yamltemplate.py',
    '10ppt/10.2render_ppttemplate.py',
    '12.reg_prep/12.1encode_student.py',
    '12.reg_prep/12.2reduce_explore.py',
    '12.reg_prep/12.3build_student_features.py',
]

# Built-in runner mapping and optional step_options.py parameters.
# Used automatically whenever a project does not provide a local src/<relative> override.
BUILTIN_RUNNERS = {
    '1.contact_Collect/1.1cleanUG.py': ('run_select_cohort', ()),
    '1.contact_Collect/1.2responses.py': ('run_email_keys', ()),
    '1.contact_Collect/1.3contactlist.py': ('run_nonrespondents', ()),
    '1.contact_Collect/1.4responses_roster.py': ('run_attach_contact_fields', ()),
    '1.split_raw/1.1remove_nacol.py': ('run_remove_nacol', ()),
    '1.split_raw/1.1_0select_col_prep.py': ('run_select_col_prep', ()),
    '1.split_raw/1.1select_col.py': ('run_select_col', ()),
    '1.split_raw/1.2qualquan.py': ('run_split_qualquan', ()),
    '1.split_raw/1.3recode_value.py': ('run_recode_value', ()),
    '1.split_raw/1.4_0rename_col_prep.py': ('run_rename_col_prep', ()),
    '1.split_raw/1.4rename_col.py': ('run_clean_colname_pattern', ()),
    '1.split_raw/1.5clarify_q.py': ('run_clarify_q', ()),
    '2.add_var/2.0_1mutateVar_gp.py': ('run_mutate_groups', (('MUTATE_GROUP_RULES', []),)),
    '2.add_var/2.0_2mutateVar_splitinfo.py': ('run_split_usage', (('SPLIT_USAGE_RULES', []),)),
    '2.add_var/2.1_1pop_gp.py': ('run_prepare_population', ()),
    '2.add_var/2.1_2_0merge_gp_prep.py': ('run_merge_gp_prep', ()),
    '2.add_var/2.1_2merge_gp.py': ('run_merge_gp', ()),
    '2.add_var/2.2_1cols_multi2one.py': ('run_combine_columns', (('COMBINE_EXCLUSIVE', {}), ('COMBINE_SUMS', {}))),
    '2.add_var/2.2calc.py': ('run_score_items', (('DERIVED_ITEMS', {}),)),
    '2.add_var/2.3crosstab_gp.py': ('run_crosstab_gp', ()),
    '3.calc_pct/3.0_0setup_prep.py': ('run_step3_setup_prep', ()),
    '3.calc_pct/3.0_1SETUP_Q.py': ('run_classify_questions', ()),
    '3.calc_pct/3.0_2SETUP_Ans.py': ('run_label_options', ()),
    '3.calc_pct/3.0_3dedupppid.py': ('run_dedup_respondents', ()),
    '3.calc_pct/3.1Multi_na2no.py': ('run_fill_unchecked', ()),
    '3.calc_pct/3.2_1Multi_pct.py': ('run_multi_pct', ()),
    '3.calc_pct/3.2_2MultiXdemo.py': ('run_multi_by_group', ()),
    '3.calc_pct/3.2_3Single_pct.py': ('run_single_pct', ()),
    '3.calc_pct/3.2_4SingleXdemo.py': ('run_single_by_group', ()),
    '3.calc_pct/3.2_5num_sum.py': ('run_numeric_summary', ()),
    '3.calc_pct/3.2_5numsumXdemo.py': ('run_numeric_by_group', ()),
    '3.calc_pct/3.3save_pct.py': ('run_combine_pct', ()),
    '3.clean_pct/3.4_0clean_QA.py': ('run_clean_qa', ()),
    '3.clean_pct/3.4dedup_ans.py': ('run_dedup_answer', ()),
    '3.clean_pct/3.5filter_pct.py': ('run_filter_pct', ()),
    '3.clean_pct/3.6sum_pospct.py': ('run_positive_pct', (('POSITIVE_ANSWERS', {}),)),
    '4.add_pct/4.0prep_current.py': ('run_prep_current', ()),
    '4.add_pct/4.1_1prep_history.py': ('run_prep_history', ()),
    '4.add_pct/4.1_2prep_fullmap.py': ('run_prep_fullmap', ()),
    '4.add_pct/4.2update_history.py': ('run_update_history', ()),
    '4.add_pct/4.3merge_historycurrent.py': ('run_merge_history_current', ()),
    '4.add_pct/4.4concat_grouppct.py': ('run_concat_grouppct', ()),
    '5.order/5.1sec.py': ('run_assign_sections', ()),
    '5.order/5.2subsec.py': ('run_assign_subsections', ()),
    '5.order/5.3ans_num.py': ('run_rank_answers', ()),
    '5.order/5.4gp_sec.py': ('run_split_group', ()),
    '5.order/5.5gp_num.py': ('run_rank_groups', ()),
    '6.format/6.0_1sep_QA.py': ('run_separate_qa', (('YES_AS_QUESTION', True),)),
    '6.format/6.0_2sep_subA.py': ('run_separate_subanswers', ()),
    '6.format/6.1_1short_ans.py': ('run_short_answers', ()),
    '6.format/6.1_2clear_ans.py': ('run_clear_answers', ()),
    '6.format/6.2_1manual_longQ.py': ('run_shorten_labels', ()),
    '6.format/6.2_2manual_long_gpsec.py': ('run_shorten_groups', ()),
    '6.format/6.4add_txt.py': ('run_display_text', ()),
    '6.format/6.5camel.py': ('run_format_labels', ()),
    '6.format/6.6select.py': ('run_select_output', ()),
    '7.tableau/7.0maskn.py': ('run_mask_small_groups', ()),
    '7.tableau/7.1_1sigtest.py': ('run_test_groups', ()),
    '7.tableau/7.1_2practicalSig.py': ('run_practical_difference', ()),
    '7.tableau/7.final.tableau.py': ('run_tableau_output', (('REMOVE_SINGLE_DETAIL', False),)),
    '7.tableau/7.2group_effects.py': ('run_group_effects', ()),
    '8.pdf_viz/8.0pct_group.py': (
        'run_select_chart_data',
        (('CHART_MIN_COUNT', None), ('CHART_MIN_POINTS', None), ('CHART_EXCLUDE_QUESTION', None)),
    ),
    '8.pdf_viz/8.1define_viz.py': ('run_chart_kind', ()),
    '8.pdf_viz/8.2unstakc_group.py': ('run_regular_chart', ()),
    '8.pdf_viz/8.3unstack_singleAns.py': ('run_stacked_chart', ()),
    '8.pdf_viz/8.4stack_subAns.py': ('run_subanswer_chart', ()),
    '8.pdf_viz/8.5viz_numsum.py': ('run_numeric_chart', ()),
    '8.pdf_viz/8.5_1forest_plot.py': ('run_forest_plots', ()),
    '8.pdf_viz/8.6doc_viz.py': ('run_chart_book', ()),
    '8.pdf_viz/8.7prep_report.py': ('run_prep_report_draft', ()),
    '9pdf/9.2_3render_yamltemplate.py': ('run_render_report', (('PDF_TEMPLATE', None),)),
    '10ppt/10.2render_ppttemplate.py': ('run_render_slides', (('REFERENCE_PPTX', None),)),
    '12.reg_prep/12.1encode_student.py': ('run_encode_student', ()),
    '12.reg_prep/12.2reduce_explore.py': ('run_reduce_explore', ()),
    '12.reg_prep/12.3build_student_features.py': ('run_build_student_features', ()),
}


class Project(SimpleNamespace):
    """Runtime container holding project configs and intermediate tables passed across steps."""

    def add_note(self, stage, title, detail, review_file=None, edit_where=None, severity="info"):
        """Record an auto-detection or review note for output/execution_log.md and `survey status`."""
        from .run_summary import add_run_note
        add_run_note(self, stage, title, detail, review_file=review_file, edit_where=edit_where, severity=severity)

    def read(self, filename, sheet=0, preserve_answers=False):
        """Read an input CSV/Excel file from project data/ (or absolute / ~ path), preserving leading zeros and literal 'None'."""
        if not filename:
            raise ValueError("Required input filename is not configured in src/0.setup/.")
        raw_p = Path(filename).expanduser()
        path = raw_p if raw_p.is_absolute() else (self.PROJECT / "data" / raw_p)
        if not path.is_file():
            raise FileNotFoundError(f"Input file not found: {path}. Check filenames in src/0.setup/.")
        suffix = path.suffix.lower()
        if suffix == ".csv":
            # Alchemer can use "None" as a valid answer (e.g. no faculty contacts).
            # Explicit nonresponse codes belong to project-level recoding rules.
            return pd.read_csv(path, dtype=str, keep_default_na=not preserve_answers, na_values=[""])
        if suffix in {".xlsx", ".xls", ".xlsm"}:
            return pd.read_excel(
                path,
                sheet_name=sheet,
                dtype=object,
                keep_default_na=not preserve_answers,
                na_values=[""],
            )
        raise ValueError(f"Input file must be CSV or Excel (.xlsx/.xls/.xlsm): {path}")

    def record(self, filename, frame):
        """Save a checkpoint table under project data/ and return it for the next step."""
        self._save(self.PROJECT / "data" / filename, frame)
        return frame

    def export(self, filename, frame):
        """Write a final deliverable table atomically under project output/."""
        self._save(self.output / filename, frame)

    def _save(self, path, frame):
        """Atomic file writer shared by record() and export()."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, suffix=path.suffix, delete=False) as f:
            temp = Path(f.name)
        try:
            if path.suffix == ".csv":
                frame.to_csv(temp, index=False)
            else:
                frame.to_excel(temp, index=False)
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)

    def draw(self, kind, build_chart):
        """Render Altair PNG charts for Steps 8.2-8.5 and register paths for Step 8.6 Word chartbooks."""
        for folder, jobs in self.chart_jobs.items():
            dest = self.output / folder
            dest.mkdir(parents=True, exist_ok=True)
            for index, (question, chart_type, rows) in enumerate(jobs, 1):
                if chart_type != kind:
                    continue
                safe = re.sub(r'[^\w .-]+', "_", question)[:75].strip()
                path = dest / f"{kind}_{index}_{safe}.png"
                from . import DEFAULT_PALETTE, chart_pages
                pages = chart_pages(rows, kind)
                for page, frame in enumerate(pages, 1):
                    target = path if len(pages) == 1 else path.with_stem(f"{path.stem}_part{page}")
                    title = question if page == 1 else f"(Continued) {question}"
                    chart = (build_chart(frame).properties(title={"text": title, "anchor": "start"})
                             .configure_view(strokeWidth=0)
                             .configure_axis(grid=False, domain=False)
                             .configure_title(font="Times New Roman", fontSize=12, fontWeight="bold")
                             .configure_legend(labelFont="Times New Roman", symbolType="square", orient="bottom")
                             .configure_range(category=list(DEFAULT_PALETTE)))
                    try:
                        chart.save(str(target), scale_factor=2)
                    except Exception as exc:
                        if "vl_convert" in str(exc).lower() or "vl-convert" in str(exc).lower():
                            raise ImportError(
                                'Exporting PNG charts requires vl-convert-python. Install via: pip install "survey-assess[viz]"'
                            ) from exc
                        raise
                    self.images[folder].append(target)


def _execute_step(project, relative, p):
    """Run local src/<relative> if present ([local] override); otherwise invoke the built-in helperfunction runner."""
    local_script = project / "src" / relative
    if local_script.is_file():
        runpy.run_path(str(local_script))["run"](p)
        return "local"
    if relative not in BUILTIN_RUNNERS:
        raise FileNotFoundError(f"Step script not found and no built-in runner mapped: {local_script}")
    import helperfunction
    runner_name, option_specs = BUILTIN_RUNNERS[relative]
    runner = getattr(helperfunction, runner_name)
    extra_args = [getattr(p, key, default) for key, default in option_specs]
    runner(p, *extra_args)
    return "builtin"


def main(project):
    """CLI entrypoint for pipeline execution (--list, --dry-run, --through N, --only-reg-prep; Stage 11 is manual)."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="List all numbered pipeline steps")
    parser.add_argument("--dry-run", action="store_true", help="Preview planned steps and script sources (builtin vs. local) without executing")
    parser.add_argument("--only-reg-prep", action="store_true", help="Skip Stages 1-11 and run only Stage 12 regression feature prep from existing checkpoints")
    parser.add_argument("--through", type=int, choices=range(1, 13), default=11, help="Run through the specified stage inclusive (1-12; 12 includes regression prep)")
    args = parser.parse_args()
    if args.list:
        ordered = [s for s in STEPS if not s.startswith("12.")] + ["11qual/11.0note.txt (manual step)"] + [s for s in STEPS if s.startswith("12.")]
        print("\n".join(ordered))
        return

    p = Project(tables=[], output=project / "output", run_notes=[])
    for relative in [
        '0.setup/0_1.1kept_col.py',
        '0.setup/0_1.2name_qual.py',
        '0.setup/0_1.3recode_options.py',
        '0.setup/0_2population.py',
        '0.setup/0_3.0setup_questions.py',
        '0.setup/0_4history.py',
        '0.setup/0_5.1nameOrder_sec.py',
        '0.setup/0_6.2renameRegp_Q.py',
        '0.setup/0_7tableau.py',
        '0.setup/0_8viz.py',
    ]:
        vars(p).update({k: v for k, v in runpy.run_path(str(Path(__file__).parent / relative)).items() if k.isupper()})

    for file in sorted((project / "src" / "0.setup").glob("0_*.py")):
        vars(p).update({k: v for k, v in runpy.run_path(str(file)).items() if k.isupper()})

    step_opts = project / "step_options.py"
    if step_opts.is_file():
        vars(p).update({k: v for k, v in runpy.run_path(str(step_opts)).items() if k.isupper()})

    # Filter steps scheduled for this run
    planned = []
    for relative in STEPS:
        stage = int(re.match(r"\d+", relative).group())
        if args.only_reg_prep:
            if stage == 12:
                planned.append(relative)
            continue
        if stage > args.through:
            continue
        if (stage == 8 and not p.CHARTS) or (stage == 9 and not p.REPORT_FORMATS) or (stage == 10 and not p.SLIDES):
            continue
        if stage == 12 and args.through < 12 and not getattr(p, "REG_PREP", False):
            continue
        planned.append(relative)

    if args.dry_run:
        print(f"=== Execution Plan Preview: {project.name} (--through {args.through}, {len(planned)} steps) ===")
        for idx, relative in enumerate(planned, 1):
            source = "local" if (project / "src" / relative).is_file() else "builtin"
            print(f"  [{idx:02d}/{len(planned):02d}] {relative:<44} [{source}]")
        return

    t_all = time.perf_counter()
    total = len(planned)
    from .run_summary import print_failure_guidance, print_post_run_summary

    for idx, relative in enumerate(planned, 1):
        t0 = time.perf_counter()
        print(f"[{idx:02d}/{total:02d}] {relative}", end="", flush=True)
        try:
            mode = _execute_step(project, relative, p)
        except Exception as exc:
            print(f"  ✗ Failed ({time.perf_counter() - t0:.2f}s)", flush=True)
            print_failure_guidance(
                project, p, relative, exc, args.through, args.only_reg_prep, idx - 1, time.perf_counter() - t_all
            )
            raise
        tag = " [local]" if mode == "local" else ""
        print(f"  ✓ ({time.perf_counter() - t0:.2f}s){tag}", flush=True)

    elapsed_all = time.perf_counter() - t_all
    print(f"\n=== Pipeline Complete: {total} steps in {elapsed_all:.2f}s ===", flush=True)
    print_post_run_summary(project, p, args.through, args.only_reg_prep, total, elapsed_all)
