def dedup_answer(table):
    """
    输入带 answer 的表。只将前后完全相同的 “Art: Art” 压为 “Art”，保留 “Yes: Art” 和缺失值。输出列结构相同。

    调用位置：template_alchemer/src/3.clean_pct/3.4dedup_ans.py。
    """
    out = table.copy()
    parts = out.answer.astype("string").str.partition(": ")
    out["answer"] = out.answer.mask(parts[1].ne("") & parts[0].eq(parts[2]), parts[0])
    return out


def run_dedup_answer(p):
    """由项目 src/3.clean_pct/3.4dedup_ans.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 dedup_answer 说明。
    """
    p.table = p.record("3.4dedup_ans.xlsx", dedup_answer(p.table))
