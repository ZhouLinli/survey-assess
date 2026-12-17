from helperfunction import SHORTEN_ANSWERS
import re

_MODIFIER_RE = re.compile(r"^(Much more|Somewhat more|Very|Extremely|Somewhat)\s+(.+)$", re.I)
# 带有明确情感/态度词干的选项（如 Extremely satisfied / Very satisfied / Strongly agree）绝不砍成孤立副词
_PROTECTED_STEMS = {"satisfied", "dissatisfied", "agree", "disagree", "comfortable", "uncomfortable", "interested"}


def short_answers(table, enabled=SHORTEN_ANSWERS):
    """
    返回保留 ans_origional 的表。启用后执行上下文安全缩写：
    - 仅当同一道题的全部展示选项（>=2 个）都共享相同的尾部词干（例如 Extremely important + Very important），
      且该词干不属于核心态度词（satisfied / agree 等）时，才去掉冗余后缀缩为 Extremely / Very；
    - 绝不再把 Extremely satisfied + Satisfied 误砍为残缺的 Extremely + Satisfied。

    调用位置：template_alchemer/src/6.format/6.1_1short_ans.py。
    """
    out = table.copy()
    out["ans_origional"] = out.answer
    if not enabled or out.empty:
        return out

    group_col = "question" if "question" in out.columns else None
    groups = out.groupby(group_col, sort=False) if group_col else [(None, out)]
    for _, sub in groups:
        distinct = [str(v).strip() for v in sub["answer"].dropna().unique() if str(v).strip()]
        if len(distinct) < 2:
            continue
        parsed = []
        stems = set()
        all_match = True
        for val in distinct:
            m = _MODIFIER_RE.match(val)
            if not m:
                all_match = False
                break
            mod, stem = m.group(1), m.group(2).strip().lower()
            parsed.append((val, mod))
            stems.add(stem)
        if all_match and len(stems) == 1:
            stem = next(iter(stems))
            if stem not in _PROTECTED_STEMS:
                replace_map = dict(parsed)
                out.loc[sub.index, "answer"] = sub["answer"].map(
                    lambda v: replace_map.get(str(v).strip(), v) if isinstance(v, str) else v
                )
    return out


def run_short_answers(p):
    """由项目 src/6.format/6.1_1short_ans.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 short_answers 说明。
    """
    p.table = p.record("6.1_1short_ans.xlsx", short_answers(p.table, p.SHORTEN_ANSWERS))
