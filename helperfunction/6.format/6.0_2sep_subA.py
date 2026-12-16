def separate_subanswers(table, priorities):
    """
    输入已拆题干表及子答案顺序。保存 original_answer，把矩阵量表回答中冒号后的条目拆为 subanswer；
    自动保护多选题及含时间段冒号的选项（如 `Friday evenings: 5:00–9:00 p.m.`）不被误拆为 subanswer。

    调用位置：template_alchemer/src/6.format/6.0_2sep_subA.py。
    """
    out = table.copy()
    out["original_answer"] = out.answer
    # UG 6.0_2 removes the remaining positive scale prefix after 3.5.
    # For projects displaying multiple rating levels, keep the rating dimension.
    response = out.answer.astype("string").str.extract(r"^(Agree|Satisfied|Interested): ", expand=False)
    single_level = response.notna().groupby(out.question).transform("all") & response.groupby(out.question).transform("nunique").eq(1)
    out.loc[single_level, "answer"] = out.loc[single_level, "answer"].str.split(": ", n=1).str[1]

    parts = out.answer.astype("string").str.partition(":")
    suffix = parts[2].str.strip()
    is_multi = out.question_type.astype("string").str.casefold().eq("multiselect question")
    # 保护时间段/数字冒号（如 `5:00–9:00 p.m.` 或 `1:00 p.m.`）以及多选题选项文本不被误拆成 subanswer
    is_time_suffix = suffix.str.match(r"^\d{1,2}:\d{2}\b", na=False) | parts[0].str.endswith(tuple("0123456789"), na=False) & suffix.str.match(r"^\d{2}\b", na=False)
    has_item = (~is_multi) & (~is_time_suffix) & suffix.ne("") & parts[1].ne("")
    out["answer"] = out.answer.where(~has_item, parts[0].str.strip())
    out["subanswer"] = suffix.where(has_item)
    values = out.subanswer.dropna().unique()
    rank = dict.fromkeys([*(v for v in priorities if v in values), *values])
    out["subanswer_num"] = out.subanswer.map({v: i for i, v in enumerate(rank, 1)})
    return out


def run_separate_subanswers(p):
    """由项目 src/6.format/6.0_2sep_subA.py 调用。p 为本次项目状态。"""
    from helperfunction import order_subanswers
    p.short_order = order_subanswers(p.YEAR, p.SUBANSWER_ORDER)
    p.table = p.record("6.0_2sep_subA.xlsx", separate_subanswers(p.table, p.short_order))
