def shorten_labels(table, column, rules):
    """
    用于 6.2 的 question 与 group_sec。输入 (正则, 新显示名) 列表，长模式优先。只修改指定列，返回新表。

    调用位置：template_alchemer/src/6.format/6.2_1manual_longQ.py。
    """
    out = table.copy()
    for pattern, replacement in sorted(rules, key=lambda rule: -len(rule[0])):
        out[column] = out[column].str.replace(pattern, replacement, regex=True)
    return out


def run_shorten_labels(p):
    """由项目 src/6.format/6.2_1manual_longQ.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 shorten_labels 说明。
    """
    p.table = p.record("6.2_1short_q.xlsx", shorten_labels(p.table, "question", p.QUESTION_PATTERNS))
