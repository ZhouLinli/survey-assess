from math import ceil
import pandas as pd

COLUMNS = ["question", "answer", "group", "count", "total_n", "percent", "question_type"]

def numeric_summary(df, questions, id_col, groups=None):
    """
    输入去重答卷、数值题列表及分组列。每题仅用有效数值，非法文字报错；返回 average 和 median 两行。沿用 UG 的 num_sum 类型；percent 字段此时存数值而非比例，count 与 percent 同存统计值。沿用 UG：总体均值和中位数向上取整，分组保留原值；total_n 才是有效人数。

    调用位置：template_alchemer/src/3.calc_pct/3.2_5num_sum.py。
    """
    rows = []
    for q in questions:
        values = pd.to_numeric(df[q], errors="raise")
        valid = df.loc[values.notna()].assign(_number=values.dropna())
        for g in ([None] if groups is None else groups):
            if g and g.removeprefix("demo_").casefold() == q.casefold():
                continue
            parts = valid.groupby(g, sort=False) if g else [("overall", valid)]
            for key, part in parts:
                if part.empty:
                    continue
                label = f"{g.removeprefix('demo_')}: {key}" if g else "overall"
                for statistic, value in [("average", part._number.mean()), ("median", part._number.median())]:
                    value = ceil(value) if groups is None else value
                    rows.append((q, f"{statistic} {q}", label, value, part[id_col].nunique(), value, "num_sum"))
    return pd.DataFrame(rows, columns=COLUMNS)


def run_numeric_summary(p):
    """由项目 src/3.calc_pct/3.2_5num_sum.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 numeric_summary 说明。
    """
    p.tables.append(p.record("3.2_5num_sum.csv", numeric_summary(p.df, p.NUMERIC, p.ID)))
