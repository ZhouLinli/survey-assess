from helperfunction import order_ans



def rank_answers(table, project_order=()):
    """
    分题应用项目及共享答案顺序，其余按总体比例降序；并列按输入顺序。返回 ans_num 从 1 开始的明细。历史独有值排在最后。

    调用位置：template_alchemer/src/5.order/5.3ans_num.py。
    """
    out = table.copy()
    out["ans_num"] = 0
    priority = order_ans(project_order)
    for _, rows in out.groupby(["section", "question"], sort=False):
        present = rows.answer.unique()
        overall = rows.loc[rows.group.eq("overall")].sort_values("percent", ascending=False, kind="stable")
        ranked = dict.fromkeys([*(v for v in priority if v in present), *overall.answer, *present])
        out.loc[rows.index, "ans_num"] = rows.answer.map({v: i for i, v in enumerate(ranked, 1)})
    return out


def run_rank_answers(p):
    """由项目 src/5.order/5.3ans_num.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 rank_answers 说明。
    """
    p.table = p.record("5.3ans_num.xlsx", rank_answers(p.table, p.ANSWER_ORDER))
