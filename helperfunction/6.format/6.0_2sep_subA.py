def separate_subanswers(table, priorities):
    """
    输入已拆题干表及子答案顺序。保存 original_answer，把冒号后文字作为 subanswer；未知顺序接在已知值之后。保留仅有一个条目的标签，避免不同题项在图表中合并。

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
    has_item = suffix.ne("") & parts[1].ne("")
    out["answer"] = out.answer.where(~has_item, parts[0].str.strip())
    out["subanswer"] = suffix.where(has_item)
    values = out.subanswer.dropna().unique()
    rank = dict.fromkeys([*(v for v in priorities if v in values), *values])
    out["subanswer_num"] = out.subanswer.map({v: i for i, v in enumerate(rank, 1)})
    return out


def run_separate_subanswers(p):
    """由项目 src/6.format/6.0_2sep_subA.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 separate_subanswers 说明。
    """
    from helperfunction import order_subanswers
    p.short_order = order_subanswers(p.YEAR, p.SUBANSWER_ORDER)
    p.table = p.record("6.0_2sep_subA.xlsx", separate_subanswers(p.table, p.short_order))
