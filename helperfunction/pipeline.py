"""问卷分析统一调度引擎（由项目根目录 run.py 或 0.setup/-run_all_src.py 调用）。

核心特性：
1. 100% 兼容旧项目：若项目目录存在 src/<step>.py，优先执行项目本地脚本（支持单步覆盖）。
2. 支持极简新项目：若项目目录不含某步骤的空壳脚本，自动直接调用 helperfunction 内置实现，
   并自动读取项目根目录 step_options.py 中的步骤级参数。
3. 修复 Excel preserve_answers 与 ~ 路径展开；提供 --dry-run 预览、逐步耗时与清晰报错定位。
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
    '8.pdf_viz/8.0pct_group.py',
    '8.pdf_viz/8.1define_viz.py',
    '8.pdf_viz/8.2unstakc_group.py',
    '8.pdf_viz/8.3unstack_singleAns.py',
    '8.pdf_viz/8.4stack_subAns.py',
    '8.pdf_viz/8.5viz_numsum.py',
    '8.pdf_viz/8.6doc_viz.py',
    '8.pdf_viz/8.7prep_report.py',
    '9pdf/9.2_3render_yamltemplate.py',
    '10ppt/10.2render_ppttemplate.py',
    '12.reg_prep/12.1encode_student.py',
    '12.reg_prep/12.2reduce_explore.py',
    '12.reg_prep/12.3build_student_features.py',
]

# 每一步对应的内置共享实现及（可选）从 step_options.py / p 读取的额外参数名与默认值。
# 当项目目录中不存在 src/<relative> 时，pipeline 自动使用本映射执行，省去复制 65 个薄壳脚本。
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
    '8.pdf_viz/8.0pct_group.py': (
        'run_select_chart_data',
        (('CHART_MIN_COUNT', None), ('CHART_MIN_POINTS', None), ('CHART_EXCLUDE_QUESTION', None)),
    ),
    '8.pdf_viz/8.1define_viz.py': ('run_chart_kind', ()),
    '8.pdf_viz/8.2unstakc_group.py': ('run_regular_chart', ()),
    '8.pdf_viz/8.3unstack_singleAns.py': ('run_stacked_chart', ()),
    '8.pdf_viz/8.4stack_subAns.py': ('run_subanswer_chart', ()),
    '8.pdf_viz/8.5viz_numsum.py': ('run_numeric_chart', ()),
    '8.pdf_viz/8.6doc_viz.py': ('run_chart_book', ()),
    '8.pdf_viz/8.7prep_report.py': ('run_prep_report_draft', ()),
    '9pdf/9.2_3render_yamltemplate.py': ('run_render_report', (('PDF_TEMPLATE', None),)),
    '10ppt/10.2render_ppttemplate.py': ('run_render_slides', (('REFERENCE_PPTX', None),)),
    '12.reg_prep/12.1encode_student.py': ('run_encode_student', ()),
    '12.reg_prep/12.2reduce_explore.py': ('run_reduce_explore', ()),
    '12.reg_prep/12.3build_student_features.py': ('run_build_student_features', ()),
}


class Project(SimpleNamespace):
    """单次执行的项目配置与中间表。各步骤均接收同一个 Project 实例。"""

    def add_note(self, stage, title, detail, review_file=None, edit_where=None, severity="info"):
        """记录本步的动态/自动识别决策，供运行后审阅摘要与 survey status 透明展示。"""
        from .run_summary import add_run_note
        add_run_note(self, stage, title, detail, review_file=review_file, edit_where=edit_where, severity=severity)

    def read(self, filename, sheet=0, preserve_answers=False):
        """步骤 1/2/4 的输入。相对文件名从本项目 data 查找，也支持绝对路径或 ~ 路径；保留前导零与有效答案 'None'。"""
        if not filename:
            raise ValueError("请先配置所需输入文件名")
        raw_p = Path(filename).expanduser()
        path = raw_p if raw_p.is_absolute() else (self.PROJECT / "data" / raw_p)
        if not path.is_file():
            raise FileNotFoundError(f"找不到 {path}，请检查 src/0.setup 中的项目文件名")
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
        raise ValueError(f"输入文件需为 CSV 或 Excel（.xlsx/.xls/.xlsm）：{path}")

    def record(self, filename, frame):
        """各步检查点：把表保存到本项目 data，返回同一张表供下一步使用。"""
        self._save(self.PROJECT / "data" / filename, frame)
        return frame

    def export(self, filename, frame):
        """第 7 步正式输出。写入项目 output，成功后才替换同名结果。"""
        self._save(self.output / filename, frame)

    def _save(self, path, frame):
        """record/export 共用。先写同目录临时文件，单个检查点完整写好后替换。"""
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
        """8.2–8.5 共用。按指定图形类别生成本次图片列表，供 8.6 的 Word 图册使用。"""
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
                                '导出 PNG 图表需要 vl-convert-python，请先执行：pip install "survey-assess[viz]"'
                            ) from exc
                        raise
                    self.images[folder].append(target)


def _execute_step(project, relative, p):
    """优先运行项目本地 src/<relative>（兼容旧项目或单步覆写）；否则调用内置共享实现。"""
    local_script = project / "src" / relative
    if local_script.is_file():
        runpy.run_path(str(local_script))["run"](p)
        return "local"
    if relative not in BUILTIN_RUNNERS:
        raise FileNotFoundError(f"找不到步骤脚本且无内置映射：{local_script}")
    import helperfunction
    runner_name, option_specs = BUILTIN_RUNNERS[relative]
    runner = getattr(helperfunction, runner_name)
    extra_args = [getattr(p, key, default) for key, default in option_specs]
    runner(p, *extra_args)
    return "builtin"


def main(project):
    """由 run.py 调用。--list 查看清单，--dry-run 预览计划，--through N 从头跑到指定阶段；第 11 步是人工分析。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="列出全部编号步骤")
    parser.add_argument("--dry-run", action="store_true", help="仅预览本次将执行的步骤及来源（内置/本地覆写），不运行")
    parser.add_argument("--only-reg-prep", action="store_true", help="跳过前 11 步，直接基于已生成的检查表运行第 12 步回归特征准备（便于快速微调维度）")
    parser.add_argument("--through", type=int, choices=range(1, 13), default=11, help="运行到指定阶段（含；12=含学生级回归特征准备）")
    args = parser.parse_args()
    if args.list:
        ordered = [s for s in STEPS if not s.startswith("12.")] + ["11qual/11.0note.txt（人工步骤）"] + [s for s in STEPS if s.startswith("12.")]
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

    # 筛选本次需要执行的步骤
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
        print(f"=== 执行计划预览：{project.name}（--through {args.through}，共 {len(planned)} 步）===")
        for idx, relative in enumerate(planned, 1):
            source = "本地覆写" if (project / "src" / relative).is_file() else "内置共享"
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
            print(f"  ✗ 失败（{time.perf_counter() - t0:.2f}s）", flush=True)
            print_failure_guidance(
                project, p, relative, exc, args.through, args.only_reg_prep, idx - 1, time.perf_counter() - t_all
            )
            raise
        tag = " [local]" if mode == "local" else ""
        print(f"  ✓ ({time.perf_counter() - t0:.2f}s){tag}", flush=True)

    elapsed_all = time.perf_counter() - t_all
    print(f"\n=== 流水线完成：共 {total} 步，总耗时 {elapsed_all:.2f}s ===", flush=True)
    print_post_run_summary(project, p, args.through, args.only_reg_prep, total, elapsed_all)
