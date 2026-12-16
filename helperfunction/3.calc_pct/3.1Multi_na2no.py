from helperfunction import split_option_question_map, strip_qa_symbols


def fill_unchecked(df, multi):
    """
    对已填写某一选项的受访者，可将同题其余空格标记为 No: 选项；整题未答保持缺失。
    使用共同后缀拆分（split_option_question_map）提取完整选项名，支持选项内含冒号（如时间段）。

    调用位置：template_alchemer/src/3.calc_pct/3.1Multi_na2no.py。
    """
    out = df.copy()
    for cols in multi.values():
        answered = out[cols].notna().any(axis=1)
        split_map = split_option_question_map(cols)
        for col in cols:
            option = split_map[col][0] if col in split_map else strip_qa_symbols(col, preserve_abbrev_dot=True)
            out.loc[answered, col] = out.loc[answered, col].fillna("No: " + option)
    return out


def run_fill_unchecked(p):
    """由项目 src/3.calc_pct/3.1Multi_na2no.py 调用。p 为本次项目状态。"""
    if p.FILL_UNCHECKED:
        p.df = p.record("3.1Multi_na2no.csv", fill_unchecked(p.df, p.multi))
