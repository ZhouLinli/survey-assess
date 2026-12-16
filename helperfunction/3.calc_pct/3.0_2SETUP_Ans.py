from helperfunction import split_option_question_map, strip_qa_symbols


def label_options(df, multi, label=False):
    """
    若每个选项列存 Yes/No 等通用值，设置 label=True 生成 Yes: 选项 标签。
    使用共同后缀拆分（split_option_question_map）提取完整选项名，支持选项内含冒号（如时间段）。

    调用位置：template_alchemer/src/3.calc_pct/3.0_2SETUP_Ans.py。
    """
    out = df.copy()
    if label:
        for cols in multi.values():
            split_map = split_option_question_map(cols)
            for col in cols:
                option = split_map[col][0] if col in split_map else strip_qa_symbols(col, preserve_abbrev_dot=True)
                out[col] = out[col].astype("string") + ": " + option
    return out


def run_label_options(p):
    """由项目 src/3.calc_pct/3.0_2SETUP_Ans.py 调用。p 为本次项目状态。"""
    p.df = p.record("3.0_2SETUP.csv", label_options(p.df, p.multi, p.MULTI_LABEL))
