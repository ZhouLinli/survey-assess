def score_items(df, rules):
    """
    按项目规则新增指标列。rules 为 {新列名: 接受整张表并返回逐行 Series 的函数}。规则负责缺失处理和分界值。可用于 food security 分级、工作小时合计等。

    调用位置：template_alchemer/src/2.add_var/2.2calc.py。
    """
    out = df.copy()
    for target, calculate in rules.items():
        out[target] = calculate(out)
    return out


def run_score_items(p, derived):
    """由项目 src/2.add_var/2.2calc.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 score_items 说明。
    """
    if derived:
        p.df = p.record("2.2calc.csv", score_items(p.df, derived))
