import pandas as pd



def positive_pct(table, positive):
    """
    针对指定单选题的互斥答案合并正向比例：positive 为 {题目: 正向答案列表}。按题及组分别求和，例如 0.40 + 0.20 = 0.60。返回补充汇总表；多选、矩阵子项及不同分母不能相加。

    调用位置：template_alchemer/src/3.clean_pct/3.6sum_pospct.py。
    """
    pieces = []
    for q, answers in positive.items():
        part = table.loc[table.question.eq(q) & table.answer.isin(answers)]
        if part.empty:
            continue
        if not part.question_type.eq("regular question").all() or part.duplicated(["group", "answer"]).any():
            raise ValueError(f"{q!r} requires mutually exclusive single-select answers for POSITIVE_ANSWERS.")
        if part.groupby("group").total_n.nunique().gt(1).any():
            raise ValueError(f"Inconsistent respondent denominators (total_n) across answers for {q!r}.")
        pieces.append(part.groupby(["question", "group"], as_index=False).agg(
            positive_count=("count", "sum"), total_n=("total_n", "first")))
    if not pieces:
        return pd.DataFrame(columns=["question","group","positive_count","total_n","positive_answer_sum"])
    out = pd.concat(pieces, ignore_index=True)
    out["positive_answer_sum"] = out.positive_count / out.total_n
    return out


def run_positive_pct(p, positive):
    """由项目 src/3.clean_pct/3.6sum_pospct.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 positive_pct 说明。
    """
    if positive:
        p.record("3.6sum_pospct.xlsx", positive_pct(p.table, positive))
