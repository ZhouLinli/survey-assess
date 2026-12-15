def clarify_q(df, patterns=()):
    """
    输入题干列及追问题关键字（忽略大小写）。为命中的追问题追加原始前一列题干，第一列无前题时保持原名。返回改名表。

    调用位置：template_alchemer/src/1.split_raw/1.5clarify_q.py。
    """
    names = list(df)
    mapping = {q: f"{q} ({names[i-1]})" for i, q in enumerate(names)
               if i and any(term.casefold() in q.casefold() for term in patterns)}
    return df.rename(columns=mapping)


def run_clarify_q(p):
    """由项目 src/1.split_raw/1.5clarify_q.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 clarify_q 说明。
    """
    p.df = p.record("1.5clear_q.csv", clarify_q(p.df, p.LOGIC_PATTERNS))
