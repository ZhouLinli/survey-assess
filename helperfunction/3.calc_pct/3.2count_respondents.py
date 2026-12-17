import re
import pandas as pd

COLUMNS = ["question", "answer", "group", "count", "total_n", "percent", "question_type"]


def _norm_label(text):
    return re.sub(r"[\s_]+", " ", str(text).strip()).casefold()


def summarize_answers(df, questions, id_col, groups=None, multi=False):
    """
    3.2 四个比例入口共用。questions 为 {题干: 列列表}，groups=None 表示总体。count 为选择该答案的不同人数，total_n 为本题（及该组）任一选项有值的人数；2 人选中、3 人作答时 percent=2/3。多选各行比例可合计超过 1。输入应已按 ID 去重。输出固定七列表，即使没有该题型。

    调用位置：template_alchemer/src/3.calc_pct/3.2_1Multi_pct.py。
    """
    rows = []
    for question, cols in questions.items():
        answered = df.loc[df[cols].notna().any(axis=1)]
        q_norm = _norm_label(question)
        for group in ([None] if groups is None else groups):
            name = group.removeprefix("demo_") if group else ""
            # 仅跳过分组列与自身完全同名的自交叉，避免含 "class"/"school"/"major" 等词的正常题干被子串误杀
            if group and _norm_label(name) == q_norm:
                continue
            parts = answered.groupby(group, sort=False, observed=True) if group else [("overall", answered)]
            for value, part in parts:
                denominator = part[id_col].nunique()
                if not denominator:
                    continue
                long = part.melt(id_vars=id_col, value_vars=cols, value_name="_answer")
                counts = long.groupby("_answer", sort=False)[id_col].nunique()
                for answer, n in counts.items():
                    label = f"{name}: {value}" if group else "overall"
                    rows.append((question, answer, label, n, denominator, n / denominator,
                                 "multiselect question" if multi else "regular question"))
    return pd.DataFrame(rows, columns=COLUMNS)
