import re

# 统一调色板：
# - 年份 / 分组比较图（8.2 / 8.5）从前往后取色；
# - 答案等级堆叠图（8.3 / 8.4）从后往前反取，避免与年份图例颜色混淆，并让最强正面项使用高饱和深紫红 #641F45。
DEFAULT_PALETTE = ["#cfe6eb","#85c5d6", "#4192a3","#69b3e7", "#13294b","#13502e","#5b8844","#128a54", "#e68d15","#dfc17a","#c4931a", "#aa8981","#daa57c", "#a24a22",]#"#bd7152", 
ANSWER_PALETTE = list(reversed(DEFAULT_PALETTE))


def contrast_text_color(hex_color: str) -> str:
    """根据条形填充色亮度自动返回高对比文字色（白色或深灰 #151515）。"""
    h = str(hex_color).lstrip("#")
    if len(h) != 6:
        return "#151515"
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return "white" if lum < 0.55 else "#151515"


def chart_kind(rows, short_scale):
    """
    根据单题数据及已知量表选择图形：
    - numeric：数值题（Num sum）
    - subanswer：含子项的矩阵题
    - stacked：单选且同时展示 >=2 个已知有序量表等级（大小写不敏感匹配）
    - regular：单答案汇总、多选题或普通分类题（不同分组/年份并列条形）

    调用位置：template_alchemer/src/8.pdf_viz/8.1define_viz.py。
    """
    if rows.question_type.astype("string").str.strip().str.casefold().isin({"num sum", "num_sum"}).all():
        return "numeric"
    if rows.subanswer.notna().any():
        return "subanswer"
    short_norm = {str(v).strip().casefold() for v in short_scale}
    ans_vals = [str(v).strip() for v in rows.answer.dropna().unique() if str(v).strip()]
    is_multi = rows.question_type.astype("string").str.strip().str.casefold().eq("multiselect question").any()
    if (not is_multi) and len(ans_vals) >= 2 and all(v.casefold() in short_norm for v in ans_vals):
        return "stacked"
    return "regular"


def _year_sort_key(val: str):
    s = str(val).strip()
    if re.fullmatch(r"\d+(\.0+)?", s):
        return (0, int(float(s)), s)
    return (1, 0, s)


def run_chart_kind(p):
    """由项目 src/8.pdf_viz/8.1define_viz.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 chart_kind 说明。
    """
    p.chart_jobs = {}
    for folder, data in p.chart_sets.items():
        jobs = []
        section, years = getattr(p, "active_chart_groups", p.CHART_GROUPS)[folder]
        year_colors = {}
        if str(section).casefold() == "year":
            # 动态覆盖历史表 + 本年实际出现的全部年份（按年份升序一致配色，不再截断为 3 年）
            raw_years = (
                [str(y) for y in years]
                if years
                else data.group_detail.dropna().astype(str).unique().tolist()
            )
            sorted_years = sorted(dict.fromkeys(raw_years), key=_year_sort_key)
            year_colors = {year: DEFAULT_PALETTE[i % len(DEFAULT_PALETTE)] for i, year in enumerate(sorted_years)}

        from helperfunction import order_ans
        priority = order_ans(p.ANSWER_ORDER)
        prio_rank = {}
        for idx, val in enumerate(priority):
            k = str(val).strip().casefold()
            if k not in prio_rank:
                prio_rank[k] = idx

        for question, rows in data.groupby("question", sort=False):
            rows.attrs["year_colors"] = year_colors
            rows.attrs["answer_palette"] = ANSWER_PALETTE
            present = rows.answer.dropna().unique().tolist()
            matched = sorted(
                [a for a in present if str(a).strip().casefold() in prio_rank],
                key=lambda a: prio_rank[str(a).strip().casefold()],
            )
            unmatched = [a for a in present if str(a).strip().casefold() not in prio_rank]
            rows.attrs["answer_order"] = list(dict.fromkeys([*matched, *unmatched]))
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
    return [rows.loc[items.isin(labels[i:i + max_answers])] for i in range(0, len(labels), max_answers)]
