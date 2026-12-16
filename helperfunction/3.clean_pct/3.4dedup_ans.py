import pandas as pd


def _dedup_single_answer(val):
    """将精确重复的 `<X>: <X>`（即使 `<X>` 本身含冒号，如 `Friday evenings: 5:00–9:00 p.m.: Friday evenings: 5:00–9:00 p.m.`）压为 `<X>`。"""
    if pd.isna(val):
        return val
    s = str(val)
    n = len(s)
    if n >= 4 and (n - 2) % 2 == 0:
        half = (n - 2) // 2
        if s[half : half + 2] == ": " and s[:half] == s[half + 2 :]:
            return s[:half]
    return val


def dedup_answer(table):
    """
    输入带 answer 的表。将前后完全相同的 “Art: Art” 以及含冒号选项重复的
    “Friday evenings: 5:00–9:00 p.m.: Friday evenings: 5:00–9:00 p.m.” 压为单份选项，
    保留 “Yes: Art” 和缺失值。输出列结构相同。

    调用位置：template_alchemer/src/3.clean_pct/3.4dedup_ans.py。
    """
    out = table.copy()
    out["answer"] = out.answer.map(_dedup_single_answer)
    return out


def run_dedup_answer(p):
    """由项目 src/3.clean_pct/3.4dedup_ans.py 调用。p 为本次项目状态。"""
    p.table = p.record("3.4dedup_ans.xlsx", dedup_answer(p.table))
