import string


def clean_qa(table):
    """
    输入 3.3 的长表。Alchemer 单选矩阵列常写成“条目:题干”；输出的 question 为题干、answer 为“回答: 条目”。
    同步剥离题干开头残留的冒号/空白，防止双冒号 `::` 导致 `:What is ...`。数值题和已经合并的多选题保持原粒度。

    调用位置：template_alchemer/src/3.clean_pct/3.4_0clean_QA.py。
    """
    out = table.copy()
    mask = out.question_type.eq("regular question") & out.question.str.contains(":", regex=False)
    parts = out.loc[mask, "question"].str.split(":", n=1)
    out.loc[mask, "question"] = parts.str[1].str.lstrip(": \t").str.strip().str.rstrip(string.punctuation)
    out["answer"] = out.answer.astype("string")
    out.loc[mask, "answer"] += ": " + parts.str[0].str.strip().str.rstrip(string.punctuation)
    return out


def run_clean_qa(p):
    """由项目 src/3.clean_pct/3.4_0clean_QA.py 调用。p 为本次项目状态。"""
    p.table = p.record("3.4_0pct_cleanQA.xlsx", clean_qa(p.table))
