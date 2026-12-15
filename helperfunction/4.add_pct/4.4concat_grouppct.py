import pandas as pd



def concat_grouppct(table, years):
    """
    将本年总体、人口分组与 4.3 的年份比较行纵向合并。返回用于排序和发布的长表。

    调用位置：template_alchemer/src/4.add_pct/4.4concat_grouppct.py。
    """
    return pd.concat([table, years], ignore_index=True)


def run_concat_grouppct(p):
    """由项目 src/4.add_pct/4.4concat_grouppct.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 concat_grouppct 说明。
    """
    p.table = p.record("4.4full_pct.xlsx", concat_grouppct(p.table, p.years))
