from helperfunction import FIS_RULES, EARLIER_ADDITIONS


def rename_values(earlier_profile=None):
    """
    返回新的有序“正则 → 答案”字典；None 表示置空。FIS 优先。earlier_profile 可选旧项目名来补充该问卷的专用量表；不要将所有问卷的量表混用。由 1.3recode_value.py 调用。

    共享规则库（FIS_RULES / EARLIER_ADDITIONS）存于 helperfunction/0.setup/0_1.3recode_options.py。
    调用位置：template_alchemer/src/1.split_raw/1.3recode_value.py。
    """
    rules = FIS_RULES.copy()
    if earlier_profile:
        rules.update(EARLIER_ADDITIONS[earlier_profile])
    return rules
