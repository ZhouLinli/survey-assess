"""导出带数字步骤文件中的函数。各项目始终从这一个目录读取实现。"""
from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_MODULES = {'select_cohort': '1.contact_Collect/1.1cleanUG.py',
 'email_keys': '1.contact_Collect/1.2responses.py',
 'nonrespondents': '1.contact_Collect/1.3contactlist.py',
 'attach_contact_fields': '1.contact_Collect/1.4responses_roster.py',
 'remove_nacol': '1.split_raw/1.1remove_nacol.py',
 'select_col': '1.split_raw/1.1select_col.py',
 'split_qualquan': '1.split_raw/1.2qualquan.py',
 'rename_values': '1.split_raw/1.3rename_values.py',
 'recode_value': '1.split_raw/1.3recode_value.py',
 'clean_colname_pattern': '1.split_raw/1.4rename_col.py',
 'clarify_q': '1.split_raw/1.5clarify_q.py',
 'mutate_groups': '2.add_var/2.0_1mutateVar_gp.py',
 'split_usage': '2.add_var/2.0_2mutateVar_splitinfo.py',
 'prepare_population': '2.add_var/2.1_1pop_gp.py',
 'merge_gp': '2.add_var/2.1_2merge_gp.py',
 'score_items': '2.add_var/2.2calc.py',
 'crosstab_gp': '2.add_var/2.3crosstab_gp.py',
 'classify_questions': '3.calc_pct/3.0_1SETUP_Q.py',
 'label_options': '3.calc_pct/3.0_2SETUP_Ans.py',
 'dedup_respondents': '3.calc_pct/3.0_3dedupppid.py',
 'fill_unchecked': '3.calc_pct/3.1Multi_na2no.py',
 'summarize_answers': '3.calc_pct/3.2count_respondents.py',
 'multi_pct': '3.calc_pct/3.2_1Multi_pct.py',
 'multi_by_group': '3.calc_pct/3.2_2MultiXdemo.py',
 'single_pct': '3.calc_pct/3.2_3Single_pct.py',
 'single_by_group': '3.calc_pct/3.2_4SingleXdemo.py',
 'numeric_summary': '3.calc_pct/3.2_5num_sum.py',
 'numeric_by_group': '3.calc_pct/3.2_5numsumXdemo.py',
 'combine_pct': '3.calc_pct/3.3save_pct.py',
 'clean_qa': '3.clean_pct/3.4_0clean_QA.py',
 'dedup_answer': '3.clean_pct/3.4dedup_ans.py',
 'filter_pct': '3.clean_pct/3.5filter_pct.py',
 'positive_pct': '3.clean_pct/3.6sum_pospct.py',
 'prep_current': '4.add_pct/4.0prep_current.py',
 'prep_history': '4.add_pct/4.1_1prep_history.py',
 'prep_fullmap': '4.add_pct/4.1_2prep_fullmap.py',
 'update_history': '4.add_pct/4.2update_history.py',
 'merge_history_current': '4.add_pct/4.3merge_historycurrent.py',
 'concat_grouppct': '4.add_pct/4.4concat_grouppct.py',
 'assign_sections': '5.order/5.1sec.py',
 'assign_subsections': '5.order/5.2subsec.py',
 'order_ans': '5.order/5.3order_ans.py',
 'rank_answers': '5.order/5.3ans_num.py',
 'split_group': '5.order/5.4gp_sec.py',
 'rank_groups': '5.order/5.5gp_num.py',
 'separate_qa': '6.format/6.0_1sep_QA.py',
 'order_subanswers': '6.format/6.0order_subans.py',
 'separate_subanswers': '6.format/6.0_2sep_subA.py',
 'short_answers': '6.format/6.1_1short_ans.py',
 'clear_answers': '6.format/6.1_2clear_ans.py',
 'shorten_labels': '6.format/6.2_1manual_longQ.py',
 'shorten_groups': '6.format/6.2_2manual_long_gpsec.py',
 'display_text': '6.format/6.4add_txt.py',
 'format_labels': '6.format/6.5camel.py',
 'select_output': '6.format/6.6select.py',
 'mask_small_groups': '7.tableau/7.0maskn.py',
 'test_groups': '7.tableau/7.1_1sigtest.py',
 'practical_difference': '7.tableau/7.1_2practicalSig.py',
 'tableau_output': '7.tableau/7.final.tableau.py',
 'select_chart_data': '8.pdf_viz/8.0pct_group.py',
 'chart_kind': '8.pdf_viz/8.1define_viz.py',
 'regular_chart': '8.pdf_viz/8.2unstakc_group.py',
 'stacked_chart': '8.pdf_viz/8.3unstack_singleAns.py',
 'subanswer_chart': '8.pdf_viz/8.4stack_subAns.py',
 'numeric_chart': '8.pdf_viz/8.5viz_numsum.py',
 'chart_book': '8.pdf_viz/8.6doc_viz.py',
 'render_report': '9pdf/9.2_3render_yamltemplate.py',
 'render_slides': '10ppt/10.2render_ppttemplate.py',
 'combine_columns': '2.add_var/2.2_1cols_multi2one.py',
 'run_select_cohort': '1.contact_Collect/1.1cleanUG.py',
 'run_email_keys': '1.contact_Collect/1.2responses.py',
 'run_nonrespondents': '1.contact_Collect/1.3contactlist.py',
 'run_attach_contact_fields': '1.contact_Collect/1.4responses_roster.py',
 'run_remove_nacol': '1.split_raw/1.1remove_nacol.py',
 'run_select_col': '1.split_raw/1.1select_col.py',
 'run_split_qualquan': '1.split_raw/1.2qualquan.py',
 'run_recode_value': '1.split_raw/1.3recode_value.py',
 'run_clean_colname_pattern': '1.split_raw/1.4rename_col.py',
 'run_clarify_q': '1.split_raw/1.5clarify_q.py',
 'run_render_slides': '10ppt/10.2render_ppttemplate.py',
 'run_mutate_groups': '2.add_var/2.0_1mutateVar_gp.py',
 'run_split_usage': '2.add_var/2.0_2mutateVar_splitinfo.py',
 'run_prepare_population': '2.add_var/2.1_1pop_gp.py',
 'run_merge_gp': '2.add_var/2.1_2merge_gp.py',
 'run_combine_columns': '2.add_var/2.2_1cols_multi2one.py',
 'run_score_items': '2.add_var/2.2calc.py',
 'run_crosstab_gp': '2.add_var/2.3crosstab_gp.py',
 'run_classify_questions': '3.calc_pct/3.0_1SETUP_Q.py',
 'run_label_options': '3.calc_pct/3.0_2SETUP_Ans.py',
 'run_dedup_respondents': '3.calc_pct/3.0_3dedupppid.py',
 'run_fill_unchecked': '3.calc_pct/3.1Multi_na2no.py',
 'run_multi_pct': '3.calc_pct/3.2_1Multi_pct.py',
 'run_multi_by_group': '3.calc_pct/3.2_2MultiXdemo.py',
 'run_single_pct': '3.calc_pct/3.2_3Single_pct.py',
 'run_single_by_group': '3.calc_pct/3.2_4SingleXdemo.py',
 'run_numeric_summary': '3.calc_pct/3.2_5num_sum.py',
 'run_numeric_by_group': '3.calc_pct/3.2_5numsumXdemo.py',
 'run_combine_pct': '3.calc_pct/3.3save_pct.py',
 'run_clean_qa': '3.clean_pct/3.4_0clean_QA.py',
 'run_dedup_answer': '3.clean_pct/3.4dedup_ans.py',
 'run_filter_pct': '3.clean_pct/3.5filter_pct.py',
 'run_positive_pct': '3.clean_pct/3.6sum_pospct.py',
 'run_prep_current': '4.add_pct/4.0prep_current.py',
 'run_prep_history': '4.add_pct/4.1_1prep_history.py',
 'run_prep_fullmap': '4.add_pct/4.1_2prep_fullmap.py',
 'run_update_history': '4.add_pct/4.2update_history.py',
 'run_merge_history_current': '4.add_pct/4.3merge_historycurrent.py',
 'run_concat_grouppct': '4.add_pct/4.4concat_grouppct.py',
 'run_assign_sections': '5.order/5.1sec.py',
 'run_assign_subsections': '5.order/5.2subsec.py',
 'run_rank_answers': '5.order/5.3ans_num.py',
 'run_split_group': '5.order/5.4gp_sec.py',
 'run_rank_groups': '5.order/5.5gp_num.py',
 'run_separate_qa': '6.format/6.0_1sep_QA.py',
 'run_separate_subanswers': '6.format/6.0_2sep_subA.py',
 'run_short_answers': '6.format/6.1_1short_ans.py',
 'run_clear_answers': '6.format/6.1_2clear_ans.py',
 'run_shorten_labels': '6.format/6.2_1manual_longQ.py',
 'run_shorten_groups': '6.format/6.2_2manual_long_gpsec.py',
 'run_display_text': '6.format/6.4add_txt.py',
 'run_format_labels': '6.format/6.5camel.py',
 'run_select_output': '6.format/6.6select.py',
 'run_mask_small_groups': '7.tableau/7.0maskn.py',
 'run_test_groups': '7.tableau/7.1_1sigtest.py',
 'run_practical_difference': '7.tableau/7.1_2practicalSig.py',
 'run_tableau_output': '7.tableau/7.final.tableau.py',
 'run_select_chart_data': '8.pdf_viz/8.0pct_group.py',
 'run_chart_kind': '8.pdf_viz/8.1define_viz.py',
 'run_regular_chart': '8.pdf_viz/8.2unstakc_group.py',
 'run_stacked_chart': '8.pdf_viz/8.3unstack_singleAns.py',
 'run_subanswer_chart': '8.pdf_viz/8.4stack_subAns.py',
 'run_numeric_chart': '8.pdf_viz/8.5viz_numsum.py',
 'run_chart_book': '8.pdf_viz/8.6doc_viz.py',
 'run_render_report': '9pdf/9.2_3render_yamltemplate.py',
 'raw_protected_columns': '1.split_raw/1.4rename_col.py'}

_MODULES['numeric_candidates'] = '3.calc_pct/3.0numeric_candidates.py'

_MODULES['chart_pages'] = '8.pdf_viz/8.1define_viz.py'

# 共享设置值：与模板 src/0.setup 同名文件一一对应（helperfunction/0.setup 镜像）。
_MODULES['MIN_ROW_VALUES'] = '0.setup/0_1.1kept_col.py'

_MODULES['MIN_COL_VALUES'] = '0.setup/0_1.1kept_col.py'

_MODULES['MAX_ANSWER_LENGTH'] = '0.setup/0_1.2name_qual.py'

_MODULES['USE_DEFAULT_RECODE'] = '0.setup/0_1.3recode_options.py'

_MODULES['USE_POP_DEFAULTS'] = '0.setup/0_2population.py'

_MODULES['AUTO_OPTIONS'] = '0.setup/0_3.0setup_questions.py'

_MODULES['DEDUP_KEEP'] = '0.setup/0_3.0setup_questions.py'

_MODULES['FILL_UNCHECKED'] = '0.setup/0_3.0setup_questions.py'

_MODULES['SHORTEN_ANSWERS'] = '0.setup/0_6.2renameRegp_Q.py'

_MODULES['MASK_N'] = '0.setup/0_7tableau.py'

# 共享答案/分组/子答案顺序（跨调查并集）：存于 0.setup，模板通过 from helperfunction import … 复用
_MODULES['ANSWER_ORDER'] = '0.setup/0_5.1nameOrder_sec.py'

_MODULES['GROUP_ORDER'] = '0.setup/0_5.1nameOrder_sec.py'

_MODULES['SUBANSWER_ORDER'] = '0.setup/0_5.1nameOrder_sec.py'

# 共享规则/数据（0.setup 镜像，X = … 形式）
_MODULES['FIS_RULES'] = '0.setup/0_1.3recode_options.py'

_MODULES['EARLIER_ADDITIONS'] = '0.setup/0_1.3recode_options.py'

_MODULES['EXACT_NAMES'] = '0.setup/0_1.4rename_col.py'

_MODULES['DEFAULT_POP_VALUES'] = '0.setup/0_2population.py'

_MODULES['NEGATIVE_ANSWERS'] = '0.setup/0_3.1clean_pct.py'

_MODULES['KEEP_ANSWERS'] = '0.setup/0_3.1clean_pct.py'


# 第 7 步新增共享默认与工具（Wilson 95% 置信区间 + Fisher 精确检验回退）
_MODULES['WILSON_UNSTABLE_PP'] = '0.setup/0_7tableau.py'
_MODULES['USE_FISHER_FALLBACK'] = '0.setup/0_7tableau.py'
_MODULES['wilson_ci_bounds'] = '7.tableau/7.0maskn.py'

# 第 12 步：学生级回归准备（相关性矩阵 + Varimax PCA + 可解释维度合成 + VIF 诊断）
_MODULES['load_student_base'] = '12.reg_prep/12.1encode_student.py'
_MODULES['encode_student_responses'] = '12.reg_prep/12.1encode_student.py'
_MODULES['run_encode_student'] = '12.reg_prep/12.1encode_student.py'
_MODULES['cronbach_alpha'] = '12.reg_prep/12.2reduce_explore.py'
_MODULES['compute_kmo_bartlett'] = '12.reg_prep/12.2reduce_explore.py'
_MODULES['varimax_rotation'] = '12.reg_prep/12.2reduce_explore.py'
_MODULES['explore_dimension_reduction'] = '12.reg_prep/12.2reduce_explore.py'
_MODULES['run_reduce_explore'] = '12.reg_prep/12.2reduce_explore.py'
_MODULES['build_student_feature_table'] = '12.reg_prep/12.3build_student_features.py'
_MODULES['run_build_student_features'] = '12.reg_prep/12.3build_student_features.py'

# 本地私有覆写自动解析器（local_overrides/，默认已被 .gitignore 忽略）
_MODULES['get_local_overrides_dir'] = 'local_overrides.py'
_MODULES['resolve_local_asset'] = 'local_overrides.py'
_MODULES['load_local_recode_overrides'] = 'local_overrides.py'
_MODULES['describe_active_local_overrides'] = 'local_overrides.py'

# 诊断核查前置步骤（自动生成含 flag 与 suggestion 的核查表，定位冲突与配置错误）
_MODULES['clean_single_colname'] = '1.split_raw/1.4rename_col.py'
_MODULES['diagnose_select_columns'] = '1.split_raw/1.1_0select_col_prep.py'
_MODULES['run_select_col_prep'] = '1.split_raw/1.1_0select_col_prep.py'
_MODULES['diagnose_rename_columns'] = '1.split_raw/1.4_0rename_col_prep.py'
_MODULES['run_rename_col_prep'] = '1.split_raw/1.4_0rename_col_prep.py'
_MODULES['diagnose_merge_gp'] = '2.add_var/2.1_2_0merge_gp_prep.py'
_MODULES['run_merge_gp_prep'] = '2.add_var/2.1_2_0merge_gp_prep.py'
_MODULES['diagnose_step3_setup'] = '3.calc_pct/3.0_0setup_prep.py'
_MODULES['run_step3_setup_prep'] = '3.calc_pct/3.0_0setup_prep.py'

# 1.1 智能裁列、ppid 值正则识别与平台元数据自动剔除默认值
_MODULES['PPID_VALUE_PATTERN'] = '0.setup/0_1.1kept_col.py'
_MODULES['AUTO_DROP_METADATA'] = '0.setup/0_1.1kept_col.py'
_MODULES['DEFAULT_DROP_COLS'] = '0.setup/0_1.1kept_col.py'
_MODULES['AUTO_DROP_REDUNDANT_IDS'] = '0.setup/0_1.1kept_col.py'
_MODULES['detect_ppid_column'] = '1.split_raw/1.1select_col.py'
_MODULES['find_auto_drop_columns'] = '1.split_raw/1.1select_col.py'

_MODULES['QUAL_MAX_FIXED_OPTIONS'] = '0.setup/0_1.2name_qual.py'
_MODULES['classify_qual_column'] = '1.split_raw/1.2qualquan.py'
_MODULES['diagnose_qualquan'] = '1.split_raw/1.2qualquan.py'

# 通用 answer:question 共同后缀智能拆分工具
_MODULES['strip_qa_symbols'] = 'qa_split.py'
_MODULES['split_option_question_map'] = 'qa_split.py'
_MODULES['split_option_question'] = 'qa_split.py'

# 4.1 历史匹配与 8.x 出图/清旧图/分组图册默认项与工具
_MODULES['CHART_GROUPS'] = '0.setup/0_8viz.py'
_MODULES['AUTO_CHART_DEMO_GROUPS'] = '0.setup/0_8viz.py'
_MODULES['CLEAR_OLD_CHART_IMAGES'] = '0.setup/0_8viz.py'
_MODULES['SIG_CHARTS_ONLY'] = '0.setup/0_8viz.py'
_MODULES['CHART_DOC'] = '0.setup/0_8viz.py'
_MODULES['CHART_DOC_PAGE_BREAK'] = '0.setup/0_8viz.py'
_MODULES['clear_output_images'] = '8.pdf_viz/8.0pct_group.py'
_MODULES['resolve_chart_groups'] = '8.pdf_viz/8.0pct_group.py'
_MODULES['build_ai_match_prompt'] = '4.add_pct/4.1_2prep_fullmap.py'

@lru_cache(maxsize=None)
def _module(relative_path):
    """内部加载器。由 __getattr__ 调用；每进程只加载一次编号文件，返回 Python 模块。"""
    path = Path(__file__).parent / relative_path
    spec = spec_from_file_location(__name__ + "." + path.stem.replace(".", "_"), path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

_MODULES['HISTORY_RECENT_YEARS'] = '0.setup/0_4history.py'
_MODULES['HISTORY_EXCLUDE_YEARS'] = '0.setup/0_4history.py'
_MODULES['filter_history_years'] = '4.add_pct/4.1_1prep_history.py'
_MODULES['round_distribution_to_100'] = '6.format/6.4add_txt.py'
_MODULES['DEFAULT_PALETTE'] = '8.pdf_viz/8.1define_viz.py'
_MODULES['ANSWER_PALETTE'] = '8.pdf_viz/8.1define_viz.py'
_MODULES['contrast_text_color'] = '8.pdf_viz/8.1define_viz.py'

_MODULES['RECODE_MAP_FILE'] = '0.setup/0_1.3recode_options.py'
_MODULES['find_local_recode_map_path'] = 'local_overrides.py'
_MODULES['load_local_recode_map'] = 'local_overrides.py'
_MODULES['load_recode_map_table'] = '1.split_raw/1.3recode_value.py'
_MODULES['recode_value_with_audit'] = '1.split_raw/1.3recode_value.py'
_MODULES['build_ai_recode_prompt'] = '1.split_raw/1.3recode_value.py'
_MODULES['build_history_recode_prompt'] = '4.add_pct/4.1_2prep_fullmap.py'

_MODULES['USE_AUTO_NA'] = '0.setup/0_1.3recode_options.py'
_MODULES['NA_KEEP_VALUES'] = '0.setup/0_1.3recode_options.py'
_MODULES['DEFAULT_NA_PATTERNS'] = '0.setup/0_1.3recode_options.py'
_MODULES['clean_cell_html'] = '1.split_raw/1.3recode_value.py'
_MODULES['is_auto_na_value'] = '1.split_raw/1.3recode_value.py'
_MODULES['build_report_draft_notebook'] = '9pdf/9.0prep_report.py'
_MODULES['build_ai_report_prompt'] = '9pdf/9.0prep_report.py'
_MODULES['build_ai_ppt_prompt'] = '9pdf/9.0prep_report.py'
_MODULES['run_prep_report_draft'] = '9pdf/9.0prep_report.py'

# 动态名册自动识别、3 层专业→学院映射与默认分组显示名
_MODULES['AUTO_DETECT_POP'] = '0.setup/0_2population.py'
_MODULES['USE_BUILTIN_MAJOR_MAP'] = '0.setup/0_2population.py'
_MODULES['POP_AUTO_RENAME_PATTERNS'] = '0.setup/0_2population.py'
_MODULES['auto_detect_population_schema'] = '2.add_var/2.1_1pop_gp.py'
_MODULES['guess_school_for_major'] = '2.add_var/2.1_1pop_gp.py'
_MODULES['load_merged_major_lookup'] = '2.add_var/2.1_1pop_gp.py'
_MODULES['prepare_population_with_audit'] = '2.add_var/2.1_1pop_gp.py'
_MODULES['find_local_major_to_school_path'] = 'local_overrides.py'
_MODULES['load_local_major_to_school'] = 'local_overrides.py'
_MODULES['load_builtin_major_to_school'] = 'local_overrides.py'
_MODULES['USE_DEFAULT_GROUP_LABELS'] = '0.setup/0_7tableau.py'
_MODULES['DEFAULT_GROUP_LABELS'] = '0.setup/0_7tableau.py'

# 2.1 / 2.3 / 4.1 动态自动发现与问卷内分组建议
_MODULES['AUTO_SUGGEST_GROUP_COLUMNS'] = '0.setup/0_2population.py'
_MODULES['GROUP_COL_CANDIDATE_PATTERNS'] = '0.setup/0_2population.py'
_MODULES['discover_auto_pop_file'] = '2.add_var/2.1_1pop_gp.py'
_MODULES['suggest_crosstab_groups'] = '2.add_var/2.3crosstab_gp.py'
_MODULES['discover_auto_history_file'] = '4.add_pct/4.1_1prep_history.py'

# 4.1_1 & 7.1 前置诊断函数
_MODULES['diagnose_history_prep'] = '4.add_pct/4.1_1prep_history.py'
_MODULES['diagnose_group_comparison'] = '7.tableau/7.1_1sigtest.py'

# 运行后审阅摘要与前置诊断表扫描
_MODULES['PREP_REGISTRY'] = 'run_summary.py'
_MODULES['scan_prep_diagnostics'] = 'run_summary.py'
_MODULES['load_last_run_audit'] = 'run_summary.py'
_MODULES['print_post_run_summary'] = 'run_summary.py'
_MODULES['write_execution_log'] = 'run_summary.py'
_MODULES['EXECUTION_LOG_REL'] = 'run_summary.py'
_MODULES['annotate_prep_impacts'] = 'run_summary.py'

# Stage 8 siggroup 显著群体汇总图册配置与函数
_MODULES['SIGGROUP_DIR'] = '0.setup/0_8viz.py'
_MODULES['SIGGROUP_RULE'] = '0.setup/0_8viz.py'
_MODULES['SIGGROUP_DOC'] = '0.setup/0_8viz.py'
_MODULES['siggroup_chart_book'] = '8.pdf_viz/8.6doc_viz.py'


# Stage 7.2 & Stage 8 IR upgrades (N=/n=, unified sorting, siggroup rules, Δpp forest plots)
_MODULES['SIGGROUP_SOURCE'] = '0.setup/0_7tableau.py'
_MODULES['ROSTER_OFFICIAL_DEMOS'] = '0.setup/0_7tableau.py'
_MODULES['SIGGROUP_BLOCK_DEMO_CROSS'] = '0.setup/0_7tableau.py'
_MODULES['SIGGROUP_PRACTICAL_PP'] = '0.setup/0_7tableau.py'
_MODULES['SIGGROUP_ALPHA'] = '0.setup/0_7tableau.py'
_MODULES['SIGGROUP_USE_FDR'] = '0.setup/0_7tableau.py'
_MODULES['SIGGROUP_MIN_SUBGROUP_N'] = '0.setup/0_7tableau.py'
_MODULES['FOREST_ADJUST_COVARIATES'] = '0.setup/0_7tableau.py'
_MODULES['FOREST_MULTICLASS_MODE'] = '0.setup/0_7tableau.py'
_MODULES['FOREST_ORDINAL_REF'] = '0.setup/0_7tableau.py'
_MODULES['FOREST_MAX_ABS_BETA'] = '0.setup/0_7tableau.py'
_MODULES['FOREST_MAX_SE'] = '0.setup/0_7tableau.py'

_MODULES['SHOW_COUNT_ON_BAR'] = '0.setup/0_8viz.py'
_MODULES['STACKED_FULL_SUM_THRESHOLD'] = '0.setup/0_8viz.py'
_MODULES['STACKED_FULL_SORT_MODE'] = '0.setup/0_8viz.py'
_MODULES['FOREST_PLOT'] = '0.setup/0_8viz.py'
_MODULES['FOREST_EFFECT_METRIC'] = '0.setup/0_8viz.py'
_MODULES['FOREST_SORT_BY'] = '0.setup/0_8viz.py'
_MODULES['FOREST_SHOW_OR_NOTE'] = '0.setup/0_8viz.py'
_MODULES['FOREST_MAX_ITEMS_PER_PAGE'] = '0.setup/0_8viz.py'

_MODULES['norm_dim_key'] = '7.tableau/7.2group_effects.py'
_MODULES['load_roster_demo_metadata'] = '7.tableau/7.2group_effects.py'
_MODULES['collect_official_roster_keys'] = '7.tableau/7.2group_effects.py'
_MODULES['collect_all_demo_keys'] = '7.tableau/7.2group_effects.py'
_MODULES['is_demo_cross_question'] = '7.tableau/7.2group_effects.py'
_MODULES['newcombe_wilson_diff_ci'] = '7.tableau/7.2group_effects.py'
_MODULES['haldane_odds_ratio_ci'] = '7.tableau/7.2group_effects.py'
_MODULES['bh_fdr_adjust'] = '7.tableau/7.2group_effects.py'
_MODULES['compute_group_effects'] = '7.tableau/7.2group_effects.py'
_MODULES['export_group_effects_workbook'] = '7.tableau/7.2group_effects.py'
_MODULES['run_group_effects'] = '7.tableau/7.2group_effects.py'

_MODULES['is_full_sample_scope'] = '8.pdf_viz/8.1define_viz.py'
_MODULES['sample_n_symbol'] = '8.pdf_viz/8.1define_viz.py'
_MODULES['format_sample_n_label'] = '8.pdf_viz/8.1define_viz.py'
_MODULES['sort_chart_rows'] = '8.pdf_viz/8.1define_viz.py'

_MODULES['plot_group_forest'] = '8.pdf_viz/8.5_1forest_plot.py'
_MODULES['generate_forest_plots'] = '8.pdf_viz/8.5_1forest_plot.py'
_MODULES['run_forest_plots'] = '8.pdf_viz/8.5_1forest_plot.py'


# Stage 2.1 append-only institutional major_to_school & program_group exports
_MODULES['STRICT_INSTITUTIONAL_SCHOOLS'] = '0.setup/0_2population.py'
_MODULES['AUTO_APPEND_MAJOR_MAP'] = '0.setup/0_2population.py'
_MODULES['AUTO_APPEND_USE_GUESSED_IMMEDIATELY'] = '0.setup/0_2population.py'
_MODULES['INCLUDE_PROGRAM_GROUP'] = '0.setup/0_2population.py'
_MODULES['PROGRAM_GROUP_MIN_N'] = '0.setup/0_2population.py'
_MODULES['guess_program_group_for_major'] = '2.add_var/2.1_1pop_gp.py'
_MODULES['append_unmapped_majors_to_map'] = '2.add_var/2.1_1pop_gp.py'


# Zero-edit drop-in auto-discovery helpers for QA_MAP_FILE and RECODE_MAP_FILE
_MODULES['QA_MAP_FILE'] = '0.setup/0_4history.py'
_MODULES['discover_auto_qa_map_file'] = '4.add_pct/4.1_2prep_fullmap.py'
_MODULES['discover_auto_recode_map_file'] = '1.split_raw/1.3recode_value.py'

def __getattr__(name):
    """支持 from helperfunction import single_pct 等普通导入；名称对应 _MODULES 的步骤文件。"""
    if name not in _MODULES:
        raise AttributeError(name)
    return getattr(_module(_MODULES[name]), name)
