from helperfunction import SUBANSWER_ORDER


def order_subanswers(year, project_order=()):
    """
    由 6.0_2sep_subA 和 8.1 图表分类调用。返回项目优先的子答案顺序，再加最近四年及跨调查共享短量表。

    共享子答案顺序（SUBANSWER_ORDER）存于 helperfunction/0.setup/0_5.1nameOrder_sec.py；
    调用位置：template_alchemer/src/6.format/6.0_2sep_subA.py。
    """
    return list(dict.fromkeys([*project_order, *(str(int(year) - i) for i in range(4)), *SUBANSWER_ORDER]))
