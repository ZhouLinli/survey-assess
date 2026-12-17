import pandas as pd



def combine_columns(df, exclusive=None, sums=None):
    """
    exclusive 为 {新题: 原选项列列表}；每人至多填一个时，合并为单列。若一人填了两个即报错，避免漏算多选。sums 为同格式的数值合计，所有来源均缺失时保留缺失。返回含新列的表，互斥来源列移除，数值来源保留。

    调用位置：template_alchemer/src/2.add_var/2.2_1cols_multi2one.py。
    """
    out = df.copy()
    for target, cols in (exclusive or {}).items():
        if target in out or not cols:
            raise ValueError(f"Empty source list or target column already exists: {target}")
        if out[cols].notna().sum(axis=1).gt(1).any():
            raise ValueError(f"{target} has rows with multiple selections; configure it under MULTI instead.")
        out[target] = out[cols].bfill(axis=1).iloc[:, 0]
        out = out.drop(columns=cols)
    for target, cols in (sums or {}).items():
        if target in out or not cols:
            raise ValueError(f"Empty source list or target column already exists: {target}")
        out[target] = out[cols].apply(pd.to_numeric, errors="raise").sum(axis=1, min_count=1)
    return out


def run_combine_columns(p, exclusive, sums):
    """由项目 src/2.add_var/2.2_1cols_multi2one.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 combine_columns 说明。
    """
    if exclusive or sums:
        p.df = p.record("2.2_1cols_multi2one.csv", combine_columns(p.df, exclusive, sums))
