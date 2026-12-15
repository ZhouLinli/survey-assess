def select_cohort(roster, cohort_column, year):
    """
    输入名册表、可选入学年份列和本项目年份。返回本期名册；未指定筛选列时复制全部行。

    调用位置：template_alchemer/src/1.contact_Collect/1.1cleanUG.py。
    """
    return roster.loc[roster[cohort_column].astype("string").str.replace(r"\.0$", "", regex=True).eq(str(year))].copy() if cohort_column else roster.copy()


def run_select_cohort(p):
    """由项目 src/1.contact_Collect/1.1cleanUG.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 select_cohort 说明。
    """
    if p.CONTACT_ROSTER:
        p.cohort = select_cohort(p.read(p.CONTACT_ROSTER), p.COHORT_COLUMN, p.YEAR)
