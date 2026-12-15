from helperfunction import summarize_answers



def multi_pct(df, questions, id_col):
    """
    输入去重后的答卷、多选题与选项列映射、编号列。返回每个答案的 count（人数）、total_n（本题有效人数）、percent（0 到 1 的比例）等列。

    调用位置：template_alchemer/src/3.calc_pct/3.2_1Multi_pct.py。
    """
    return summarize_answers(df, questions, id_col, None, multi=True)


def run_multi_pct(p):
    """由项目 src/3.calc_pct/3.2_1Multi_pct.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 multi_pct 说明。
    """
    p.tables.append(p.record("3.2_1Multi_pct.csv", multi_pct(p.df, p.multi, p.ID)))
