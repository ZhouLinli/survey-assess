def select_chart_data(table, section, details=(), significant_only=False, min_count=None, min_points=10, exclude_question=None):
    """
    取一个 group_sec，如 Overall、Year 或 Class。details 是要比较的组别，空列表取全部。显著图只保留通过第 7 步展示阈值的题答。min_points 为实际差异的百分点门槛（DEI 用 10），min_count 可限定答案人数（DEI 用 30），exclude_question 为题干排除正则。忽略 masked 行；图中缺项没有观测值。

    调用位置：template_alchemer/src/8.pdf_viz/8.0pct_group.py。
    """
    out = table.loc[table.group_sec.eq(section) & table.percent.notna()].copy()
    identity = ["question", "answer", "subanswer", "group_detail"]
    duplicate = out.duplicated(identity, keep=False)
    if duplicate.any():
        out.loc[duplicate, "answer"] = out.loc[duplicate, "original_answer"]
        if out.duplicated(identity).any():
            raise ValueError("同一题、答案及分组出现多条记录；请检查 6.format 的题目/答案缩写及 4.add_pct 的映射")
    if details:
        out = out.loc[out.group_detail.astype(str).isin(map(str, details))]
    if significant_only:
        out = out.loc[out.sig.ne("") | out.range_pp.ge(10 if min_points is None else min_points)]
    if min_count is not None:
        out = out.loc[out["count"].isna() | out["count"].ge(min_count)]
    if exclude_question:
        out = out.loc[~out.question.str.contains(exclude_question, case=False, regex=True, na=False)]
    return out.sort_values(["subsec_txt", "question", "ans_num", "group_detail_num"], kind="stable")


def run_select_chart_data(p, min_count, min_points, exclude_question):
    """由项目 src/8.pdf_viz/8.0pct_group.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 select_chart_data 说明。
    """
    p.chart_sets = {}
    p.images = {}
    for folder, (section, details) in p.CHART_GROUPS.items():
        if section == "Year" and details is None:
            details = [str(int(p.YEAR) - offset) for offset in range(3)]
        data = select_chart_data(p.table, section, details, folder in p.SIG_CHARTS_ONLY,
                                 min_count if folder in p.SIG_CHARTS_ONLY else None, min_points, exclude_question)
        filename = {"year": "8.1group_pct.xlsx", "overall": "8.1overall_pct.xlsx"}.get(folder, f"8.0pct_{folder}.xlsx")
        p.chart_sets[folder] = p.record(filename, data)
        p.images[folder] = []
