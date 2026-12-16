from helperfunction import MAX_ANSWER_LENGTH
import pandas as pd
import re

QUAL_PATTERNS = (
    "^Comments",
    "^Comment or Example",
    "^What, if any,",
    "^In what situations",
    "^Please type",
    "^Feedback",
    r"(?i)^Other\s*-\s*Write\s*In",
)


def split_qualquan(df, forced=(), protected=(), patterns=(), max_length=MAX_ANSWER_LENGTH):
    """
    输入问卷表、指定开放题、必须保留的定量列、额外题干正则及最大答案长度。返回 (qual, quan)。qual 各列独立上移，仅供阅读评论，不能按行与问卷重新合并。

    调用位置：template_alchemer/src/1.split_raw/1.2qualquan.py。
    """
    missing = set(forced) - set(df)
    if missing or set(forced).intersection(protected):
        raise ValueError(f"检查强制开放题与保护列配置：{missing or set(forced).intersection(protected)}")
    starts = (*QUAL_PATTERNS, *patterns)
    columns = [col for col in df if col not in protected and (
        col in forced or any(re.match(expr, col) for expr in starts)
        or df[col].astype("string").str.len().fillna(0).gt(max_length).any())]
    qual = pd.DataFrame({c: df[c].dropna().loc[lambda s: s.ne("")].reset_index(drop=True) for c in columns})
    return qual, df.drop(columns=columns).copy()


def run_split_qualquan(p):
    """由项目 src/1.split_raw/1.2qualquan.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 split_qualquan 说明。
    """
    from helperfunction import raw_protected_columns
    p.protect = list(dict.fromkeys(c for c in [p.ID, p.SURVEY_KEY, *p.PROTECTED, *p.NUMERIC] if c))
    p.protect.extend(raw_protected_columns(p.df, p.protect, p.COLUMN_RENAME))
    qual, p.df = split_qualquan(p.df, p.QUAL_COLUMNS, [*p.protect, *p.QUANT_COLUMNS], p.QUAL_PATTERNS, p.MAX_ANSWER_LENGTH)
    p.record("1.2qual.csv", qual)
    p.record("1.2quan.csv", p.df)
    from helperfunction import numeric_candidates
    p.record("3.0numeric_candidates.csv", numeric_candidates(p.df, p.protect))
