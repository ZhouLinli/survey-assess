# 共享清洗/过滤规则来自 helperfunction/0.setup/0_3.1clean_pct.py（NEGATIVE_ANSWERS / KEEP_ANSWERS）。
from helperfunction import NEGATIVE_ANSWERS, KEEP_ANSWERS


def filter_pct(table, drop_pattern=NEGATIVE_ANSWERS, keep=KEEP_ANSWERS):
    """
    按 FIS 和 UG 删除展示值为空或为零的行；3.3 完整表保留真实零。drop_pattern 仅控制展示的答案，如 FIS 的 No|Not；keep 是例外。仅改变展示行，分母仍是过滤前该题全部有效人数。正向展示时去掉 Yes: 前缀；以 None 显式选择完整分布时保留矩阵选项标签；原表保存在 3.3。

    调用位置：template_alchemer/src/3.clean_pct/3.5filter_pct.py。
    """
    out = table.loc[table.percent.notna() & table.percent.ne(0)].copy()
    response = out.answer.astype("string").str.split(": ", n=1).str[0]
    if drop_pattern:
        negative = response.str.contains(drop_pattern, na=False)
        out = out.loc[~negative | response.isin(keep) | out.question_type.eq("num_sum")].copy()
        # After exclusion only the item's Yes rate remains, as in FIS 3.5.
        out["answer"] = out.answer.str.replace(r"^Yes: ", "", regex=True)
    else:
        checkbox = out.question_type.eq("multiselect question")
        out.loc[checkbox, "answer"] = out.loc[checkbox, "answer"].str.replace(r"^Yes: ", "", regex=True)
    return out


def run_filter_pct(p):
    """由项目 src/3.clean_pct/3.5filter_pct.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 filter_pct 说明。
    """
    p.table = p.record("3.5filter_pct.xlsx", filter_pct(p.table, getattr(p, "DROP_ANSWER_PATTERN", NEGATIVE_ANSWERS), getattr(p, "KEEP_ANSWERS", KEEP_ANSWERS)))
