from helperfunction import shorten_labels



def shorten_groups(table, rules):
    """
    输入分组表及显示规则，保留 origional_group_sec。返回与题干缩写规则一致的分组表。

    调用位置：template_alchemer/src/6.format/6.2_2manual_long_gpsec.py。
    """
    return shorten_labels(table.assign(origional_group_sec=table.group_sec), "group_sec", rules)


def run_shorten_groups(p):
    """由项目 src/6.format/6.2_2manual_long_gpsec.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 shorten_groups 说明。
    """
    p.table = p.record("6.2_2short_gp.xlsx", shorten_groups(p.table, p.QUESTION_PATTERNS))
