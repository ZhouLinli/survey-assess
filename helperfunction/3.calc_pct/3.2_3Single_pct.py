from helperfunction import summarize_answers



def single_pct(df, questions, id_col):
    """
    输入去重后的答卷、单选题列名列表、编号列。返回每个答案的 count（人数）、total_n（本题有效人数）、percent（0 到 1 的比例）等列。

    调用位置：template_alchemer/src/3.calc_pct/3.2_3Single_pct.py。
    """
    return summarize_answers(df, {q: [q] for q in questions}, id_col, None, multi=False)


def run_single_pct(p):
    """由项目 src/3.calc_pct/3.2_3Single_pct.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 single_pct 说明。
    """
    p.tables.append(p.record("3.2_3Single_pct.csv", single_pct(p.df, p.single, p.ID)))
