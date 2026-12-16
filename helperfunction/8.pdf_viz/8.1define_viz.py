def chart_kind(rows, short_scale):
    """
    根据单题数据及已知短量表选择图形。返回 numeric、subanswer、stacked 或 regular；多选不得堆叠为 100%。不同分组分别保留自己的条形。

    调用位置：template_alchemer/src/8.pdf_viz/8.1define_viz.py。
    """
    if rows.question_type.eq("Num sum").all():
        return "numeric"
    if rows.subanswer.notna().any():
        return "subanswer"
    if not rows.question_type.eq("Multiselect question").any() and rows.answer.isin(short_scale).all():
        return "stacked"
    return "regular"


def run_chart_kind(p):
    """由项目 src/8.pdf_viz/8.1define_viz.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 chart_kind 说明。
    """
    p.chart_jobs = {}
    for folder, data in p.chart_sets.items():
        jobs = []
        section, years = getattr(p, 'active_chart_groups', p.CHART_GROUPS)[folder]
        year_colors = {}
        if section == "Year":
            # Use the same year color on every figure even when a question has no prior observation.
            years = range(int(p.YEAR) - 2, int(p.YEAR) + 1) if years is None else (years or data.group_detail.unique())
            palette = ["#B2BEB5", "#69b3e7", "#13294b", "#fcb53b", "#da291c", "#bcbd22", "#5c88da", "#641F45"]
            year_colors = {year: palette[i % len(palette)] for i, year in enumerate(sorted(map(str, years)))}
        for question, rows in data.groupby("question", sort=False):
            from helperfunction import order_ans
            rows.attrs["year_colors"] = year_colors
            present = rows.answer.dropna().unique().tolist()
            rows.attrs["answer_order"] = list(dict.fromkeys(
                [a for a in order_ans(p.ANSWER_ORDER) if a in present] + sorted(present)))
            jobs.append((question, chart_kind(rows, p.short_order), rows))
        p.chart_jobs[folder] = jobs

def chart_pages(rows, kind, max_answers=12):
    """由 8.2–8.5 的图片导出调用。输入一道题的行及图形类别；返回各页数据列表。
    来源 DEI employee 8.1define_viz.py：普通条形图每页最多 12 个答案，长列表自动分页。
    保留同一答案的全部亚组。堆叠图保持完整以便读者比较各部分。
    """
    if kind == "subanswer":
        items = rows.subanswer.fillna(rows.answer)
        max_answers = max(1, max_answers // max(1, rows.group_detail.nunique()))
    elif kind == "regular":
        items = rows.answer
    else:
        return [rows]
    if kind == "regular" and rows.group_sec.eq("Year").all():
        return [rows]  # FIS annual charts use two columns for long lists on a single page.
    labels = items.unique()
    return [rows.loc[items.isin(labels[i:i+max_answers])] for i in range(0, len(labels), max_answers)]
