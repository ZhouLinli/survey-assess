from helperfunction import summarize_answers



def single_by_group(df, questions, id_col, groups):
    """
    输入去重后的答卷、单选题列名列表、编号列及分组列。返回每个答案的 count（人数）、total_n（本题有效人数）、percent（0 到 1 的比例）等列。

    调用位置：template_alchemer/src/3.calc_pct/3.2_4SingleXdemo.py。
    """
    return summarize_answers(df, {q: [q] for q in questions}, id_col, groups, multi=False)


def run_single_by_group(p):
    """由项目 src/3.calc_pct/3.2_4SingleXdemo.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 single_by_group 说明。
    """
    p.tables.append(p.record("3.2_4SingleXdemo.csv", single_by_group(p.df, p.single, p.ID, p.groups)))
