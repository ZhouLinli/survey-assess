from helperfunction import order_ans, GROUP_ORDER


def rank_groups(table, year, priorities=()):
    """
    每个 group_sec 内独立排序：项目指定顺序、共享答案、近九年、常用类别、最后按字母。输出从 1 开始的 group_detail_num，应用到所有答案。

    常用分组类别（GROUP_ORDER）与共享答案顺序存于 helperfunction/0.setup/0_5.1nameOrder_sec.py。
    调用位置：template_alchemer/src/5.order/5.5gp_num.py。
    """
    out = table.copy()
    priority = order_ans(priorities) + [str(year - i) for i in range(9)] + GROUP_ORDER
    out["group_detail_num"] = 0
    for _, rows in out.groupby("group_sec", sort=False):
        details = rows.group_detail.unique()
        ranked = dict.fromkeys([*(x for x in priority if x in details), *sorted(details, key=str.casefold)])
        out.loc[rows.index, "group_detail_num"] = rows.group_detail.map({v: i for i, v in enumerate(ranked, 1)})
    return out


def run_rank_groups(p):
    """由项目 src/5.order/5.5gp_num.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 rank_groups 说明。
    """
    p.table = p.record("5.5gp_num.xlsx", rank_groups(p.table, int(p.YEAR), p.GROUP_ORDER))
