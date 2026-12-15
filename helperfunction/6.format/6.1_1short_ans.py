from helperfunction import SHORTEN_ANSWERS
import re



def short_answers(table, enabled=SHORTEN_ANSWERS):
    """
    返回保留 ans_origional 的表。启用后将 Very important 等级缩为 Very；原始答案继续用于辨别不同量表。

    调用位置：template_alchemer/src/6.format/6.1_1short_ans.py。
    """
    out = table.copy()
    out["ans_origional"] = out.answer
    if enabled:
        out["answer"] = out.answer.str.replace(r"^(Much more|Somewhat more|Very|Extremely|Somewhat)\b.*$", r"\1", flags=re.I, regex=True)
    return out


def run_short_answers(p):
    """由项目 src/6.format/6.1_1short_ans.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 short_answers 说明。
    """
    p.table = p.record("6.1_1short_ans.xlsx", short_answers(p.table, p.SHORTEN_ANSWERS))
