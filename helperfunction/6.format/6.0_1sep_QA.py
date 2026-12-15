import re
import string



def separate_qa(table, keep_terms=(), yes_as_question=False):
    """
    保存 ORIGIONAL_question。若回答含 Yes 且题干含指定关键词，将关键词留在题干、余文移至答案。FIS 还把剩余纯 Yes 显示成题干，可用 yes_as_question 开启。返回新表。

    调用位置：template_alchemer/src/6.format/6.0_1sep_QA.py。
    """
    out = table.copy()
    out["ORIGIONAL_question"] = out.question
    if keep_terms:
        terms = "|".join(re.escape(term) for term in keep_terms)
        parts = out.loc[out.answer.str.contains("Yes", na=False), "question"].str.extract(f"(.*?)({terms})(.*)").dropna()
        out.loc[parts.index, "question"] = parts[1]
        labels = (parts[0] + parts[2]).str.strip().str.strip(string.punctuation + " ")
        labels = labels[labels.ne("")]
        out.loc[labels.index, "answer"] = labels
    if yes_as_question:
        out["answer"] = out.answer.mask(out.answer.eq("Yes"), out.question)
    return out


def run_separate_qa(p, yes_as_question):
    """由项目 src/6.format/6.0_1sep_QA.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 separate_qa 说明。
    """
    p.table = p.record("6.0_1sep_QA.xlsx", separate_qa(p.table, p.YES_QUESTION_TERMS, yes_as_question))
