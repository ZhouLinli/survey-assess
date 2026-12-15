"""数值题候选列自动检测工具。"""
import pandas as pd

def numeric_candidates(df, exclude=(), min_distinct=8):
    """供 1.2qualquan 调用，并在第 3 步配置 NUMERIC 时使用。输入尚未重编码的问卷表与排除列。
    返回由 column、distinct_values 两列组成的核查表。DEI 默认筛出全为整数文本、至少 8 个不同值的列。
    编号、分类代码也可能满足条件，所以先核对含义，手动把连续数值题列名加入 NUMERIC，再重新执行。
    """
    found = []
    for col in df.columns.difference(exclude, sort=False):
        values = df[col].dropna().astype("string").str.strip()
        if values.nunique() >= min_distinct and values.str.fullmatch(r"[0-9]+(?:\.0+)?").all():
            found.append((col, values.nunique()))
    return pd.DataFrame(found, columns=["column", "distinct_values"])
