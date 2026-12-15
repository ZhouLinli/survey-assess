from helperfunction import numeric_summary



def numeric_by_group(df, questions, id_col, groups):
    """
    输入数值题及分组列。返回每组的均值、中位数、有效人数；详见同目录 3.2_5num_sum.py。

    调用位置：template_alchemer/src/3.calc_pct/3.2_5numsumXdemo.py。
    """
    return numeric_summary(df, questions, id_col, groups)


def run_numeric_by_group(p):
    """由项目 src/3.calc_pct/3.2_5numsumXdemo.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 numeric_by_group 说明。
    """
    p.tables.append(p.record("3.2_5numsumXdemo.csv", numeric_by_group(p.df, p.NUMERIC, p.ID, p.groups)))
