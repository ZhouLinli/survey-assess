def mutate_groups(df, rules):
    """
    每个规则为 (来源列, 新列, 精确值映射, 未匹配标签)。缺失保留为空。返回含派生分组的新表。可在入口设置 RULES。

    调用位置：template_alchemer/src/2.add_var/2.0_1mutateVar_gp.py。
    """
    out = df.copy()
    for source, target, mapping, fallback in rules:
        values = out[source]
        out[target] = values.map(mapping).where(values.isin(mapping), fallback).where(values.notna())
    return out


def run_mutate_groups(p, rules):
    """由项目 src/2.add_var/2.0_1mutateVar_gp.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 mutate_groups 说明。
    """
    p.df = p.record("2.0_1mutateVar_gp.csv", mutate_groups(p.df, rules))
