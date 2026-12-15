def practical_difference(table, group_sections):
    """
    在指定分组内计算最高与最低比例的百分点差，例如 (0.60−0.50)×100=10 个百分点。3/5/10 分别标一、二、三个撇号；阈值来自 DEI 的展示约定。数值题、被屏蔽行及单一组不参与。

    调用位置：template_alchemer/src/7.tableau/7.1_2practicalSig.py。
    """
    out = table.copy()
    out["range_pp"] = float("nan")
    out["practicalSig"] = ""
    eligible = out.loc[out.group_sec.isin(group_sections) & out.question_type.ne("Num sum")]
    for _, rows in eligible.groupby(["ORIGIONAL_question", "original_answer", "group_sec"], sort=False):
        if len(rows) < 2 or rows.percent.isna().any() or rows.group_detail.duplicated().any():
            continue
        difference = round((rows.percent.max() - rows.percent.min()) * 100, 10)
        out.loc[rows.index, "range_pp"] = difference
        out.loc[rows.index, "practicalSig"] = "'" * sum(difference >= t for t in (3, 5, 10))
    return out


def run_practical_difference(p):
    """由项目 src/7.tableau/7.1_2practicalSig.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 practical_difference 说明。
    """
    p.table = p.record("7.1_2practicalSig.xlsx", practical_difference(p.table, p.PRACTICAL_GROUPS))
