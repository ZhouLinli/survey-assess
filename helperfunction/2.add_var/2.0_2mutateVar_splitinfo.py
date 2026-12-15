def split_usage(df, rules):
    """
    输入 (原题, 使用情况新列, 评价新列, 未使用的答案列表)。返回分开的使用情况和评价，未使用者没有评价，未回答者没有使用标签。

    调用位置：template_alchemer/src/2.add_var/2.0_2mutateVar_splitinfo.py。
    """
    out = df.copy()
    for source, usage, rating, unused in rules:
        values = out.pop(source)
        out[usage] = values.notna().map({True: "Yes", False: None}).mask(values.isin(unused), "No")
        out[rating] = values.mask(values.isin(unused))
    return out


def run_split_usage(p, rules):
    """由项目 src/2.add_var/2.0_2mutateVar_splitinfo.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 split_usage 说明。
    """
    p.df = p.record("2.0_2mutateVar_splitinfo.csv", split_usage(p.df, rules))
