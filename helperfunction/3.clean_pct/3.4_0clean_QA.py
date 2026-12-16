from helperfunction import split_option_question_map


def clean_qa(table):
    """
    输入 3.3 的长表。Alchemer 单选/矩阵列常写成“选项:题干”（选项本身可能含冒号，如时间段 `5:00–9:00 p.m.`）。
    使用共同后缀模式（split_option_question_map）识别共享题干与选项，并清理首尾多余符号；
    输出的 question 为题干、answer 为“回答: 选项”。数值题和已经合并的多选题保持原粒度。

    调用位置：template_alchemer/src/3.clean_pct/3.4_0clean_QA.py。
    """
    out = table.copy()
    mask = out.question_type.eq("regular question") & out.question.astype("string").str.contains(":", regex=False, na=False)
    if not mask.any():
        return out

    mapping = split_option_question_map(out.loc[mask, "question"].dropna().unique().tolist())
    out["answer"] = out.answer.astype("string")
    for idx in out.index[mask]:
        q_raw = str(out.at[idx, "question"])
        if q_raw in mapping:
            option, question = mapping[q_raw]
            out.at[idx, "question"] = question
            out.at[idx, "answer"] = f"{out.at[idx, 'answer']}: {option}"
    return out


def run_clean_qa(p):
    """由项目 src/3.clean_pct/3.4_0clean_QA.py 调用。p 为本次项目状态。"""
    p.table = p.record("3.4_0pct_cleanQA.xlsx", clean_qa(p.table))
