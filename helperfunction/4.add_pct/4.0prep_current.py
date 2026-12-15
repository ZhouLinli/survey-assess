def prep_current(table, year):
    """
    输入本年长表和调查年。从总体提取当前题答及分母，生成 current_qa 供历史映射。返回带 year: 年份分组的表。

    调用位置：template_alchemer/src/4.add_pct/4.0prep_current.py。
    """
    out = table.loc[table.group.eq("overall")].copy()
    out["current_qa"] = out.question.astype("string") + " " + out.answer.astype("string")
    out["group"] = "year:" + str(year)
    return out


def run_prep_current(p):
    """由项目 src/4.add_pct/4.0prep_current.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 prep_current 说明。
    """
    p.current = p.record("4.0current.xlsx", prep_current(p.table, p.YEAR))
