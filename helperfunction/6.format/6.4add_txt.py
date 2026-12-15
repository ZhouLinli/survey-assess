def display_text(table):
    """
    percent 存比例，例如 0.375 显示为 38%；num_sum 是原单位的均值或中位数，显示为数值。返回 percent_txt 和包含章节顺序的 subsec_txt。

    调用位置：template_alchemer/src/6.format/6.4add_txt.py。
    """
    out = table.copy()
    out["percent_txt"] = out.percent.map(lambda v: f"{v:.0%}")
    numeric = out.question_type.eq("num_sum")
    out.loc[numeric, "percent_txt"] = out.loc[numeric, "percent"].map(lambda v: f"{v:g}")
    out["subsec_txt"] = out.section + "." + out.subsec_num.astype(str) + "." + out.subsection
    return out


def run_display_text(p):
    """由项目 src/6.format/6.4add_txt.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 display_text 说明。
    """
    p.table = p.record("6.4add_txt.xlsx", display_text(p.table))
