def select_col(df, first=None, keep=(), exclude=(), rename=None):
    """
    输入原始表、第一题的列名前缀、额外保留和排除列及重命名表。返回保留顺序的列。一个前缀应唯一指向第一题。

    调用位置：template_alchemer/src/1.split_raw/1.1select_col.py。
    """
    df = df.copy()
    df.columns = df.columns.astype(str).str.strip()
    cols = list(df)
    if first:
        matches = [i for i, col in enumerate(cols) if col.startswith(first)]
        if len(matches) != 1:
            raise ValueError(
                f"FIRST_QUESTION 匹配到 {len(matches)} 列：{first}；"
                "请打开 data/1.1_0select_col_prep.xlsx 查看 flag 与 suggestion。"
            )
        cols = list(dict.fromkeys([*keep, *cols[matches[0]:]]))
    out = df.loc[:, cols].drop(columns=list(exclude)).rename(columns=rename or {})
    if not out.columns.is_unique:
        raise ValueError(
            "1.1 产生重名列，请打开 data/1.1_0select_col_prep.xlsx 查看 flag 与 suggestion 并检查 RENAME。"
        )
    return out


def run_select_col(p):
    """由项目 src/1.split_raw/1.1select_col.py 调用。p 为本次项目状态。"""
    p.df = p.record("1.1raw_selectcol.csv", select_col(p.df, p.FIRST_QUESTION, p.KEEP, p.EXCLUDE, p.RENAME))
