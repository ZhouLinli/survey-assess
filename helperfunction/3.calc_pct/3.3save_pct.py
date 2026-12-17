import pandas as pd



def combine_pct(tables):
    """
    仅合并本次执行产生的单选、多选和数值摘要；避免读取以前遗留的同名前缀文件。返回长表，每行为一个题目、答案与组别。

    调用位置：template_alchemer/src/3.calc_pct/3.3save_pct.py。
    """
    parts = [x for x in tables if not x.empty]
    if not parts:
        raise ValueError("No analyzable questions or valid responses found. Check data/1.2quan.csv and Stage 3 setup.")
    return pd.concat(parts, ignore_index=True)


def run_combine_pct(p):
    """由项目 src/3.calc_pct/3.3save_pct.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 combine_pct 说明。
    """
    p.table = p.record("3.3full_pct.xlsx", combine_pct(p.tables))
