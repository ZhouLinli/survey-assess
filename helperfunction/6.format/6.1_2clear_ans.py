def clear_answers(table, question_patterns):
    """
    输入 {精确题干: [(正则, 新答案)]}。由长到短应用模式，原答案保存在 ans_clear_original；返回调整后的表。

    调用位置：template_alchemer/src/6.format/6.1_2clear_ans.py。
    """
    out = table.copy()
    out["ans_clear_original"] = out.answer
    for q, rules in question_patterns.items():
        mask = out.question.eq(q)
        for pattern, replacement in sorted(rules, key=lambda rule: -len(rule[0])):
            out.loc[mask, "answer"] = out.loc[mask, "answer"].str.replace(pattern, replacement, regex=True)
    return out


def run_clear_answers(p):
    """由项目 src/6.format/6.1_2clear_ans.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 clear_answers 说明。
    """
    p.table = p.record("6.1_2clear_ans.xlsx", clear_answers(p.table, p.ANSWER_PATTERNS))
