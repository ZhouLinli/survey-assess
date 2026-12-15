from helperfunction import ANSWER_ORDER


def order_ans(project_first=()):
    """
    由 5.3ans_num.py 及 5.5gp_num.py 调用。返回去重的有序答案：项目优先，其后接跨调查共享顺序。

    共享答案顺序（跨项目并集）存于 helperfunction/0.setup/0_5.1nameOrder_sec.py 的 ANSWER_ORDER；
    调用位置：template_alchemer/src/5.order/5.3ans_num.py。
    """
    return list(dict.fromkeys([*project_first, *ANSWER_ORDER]))
