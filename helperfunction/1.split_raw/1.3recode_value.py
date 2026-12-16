import re
import pandas as pd
from helperfunction import USE_DEFAULT_RECODE, rename_values


def _is_non_likert_numeric(values: pd.Series, max_unique: int = 10, max_scale_val: float = 10.0) -> bool:
    """判断一列是否为非李克特量表的连续数值或数字型 ID（如 Response ID 1–200、邮编、年份、工时等）。

    规则：非空值中 >=80% 可解析为数字，且满足以下任一条件即视为非李克特数值列，跳过全局正则重编码：
    - 不同取值数超过 max_unique（默认 10 个固定值）；
    - 最大数值超过 max_scale_val（默认 10）或存在负数。
    """
    non_null = values.dropna()
    if non_null.empty:
        return False
    nums = pd.to_numeric(non_null, errors="coerce")
    if nums.notna().mean() < 0.80:
        return False
    valid_nums = nums.dropna()
    if valid_nums.empty:
        return False
    if int(valid_nums.nunique()) > int(max_unique):
        return True
    if float(valid_nums.max()) > float(max_scale_val) or float(valid_nums.min()) < 0.0:
        return True
    return False


def recode_value(
    df,
    protected=(),
    overrides=None,
    use_defaults=USE_DEFAULT_RECODE,
    earlier_profile=None,
    exact_by_question=None,
    max_unique_for_numeric_recode: int = 10,
):
    """
    输入问卷、保护字段、优先规则和共享默认开关。按顺序用不区分大小写的正则替换；完全匹配可写 ^Good$。
    内置李克特量表安全护栏：若某列主要是数字且不同取值超过 10 个（或数值超出 0–10，如 Response ID 1–200），
    自动跳过全局正则重编码，防止把编号或连续数值误改为 Yes/No（显式配置的 exact_by_question 仍会生效）。

    调用位置：template_alchemer/src/1.split_raw/1.3recode_value.py。
    """
    out = df.copy()
    defaults = rename_values(earlier_profile) if use_defaults else {}
    rules = {**(overrides or {}), **{k: v for k, v in defaults.items() if k not in (overrides or {})}}
    for col in out.columns.difference(protected, sort=False):
        values = out[col].astype("string").str.strip()
        values = values.mask(values.str.fullmatch(r"(?i)nan|", na=False))
        if exact_by_question and col in exact_by_question:
            values = values.replace(exact_by_question[col])
        # 李克特量表安全护栏：非量表数字列（如 Response ID 1..200、连续小时数、年份）不应用全局正则
        if max_unique_for_numeric_recode and _is_non_likert_numeric(values, max_unique=max_unique_for_numeric_recode):
            out[col] = values
            continue
        for pattern, replacement in rules.items():
            if replacement is None:
                missing_pattern = re.compile(pattern, re.I)
                values = values.mask(values.map(lambda value: bool(missing_pattern.search(value)) if isinstance(value, str) else False))
            else:
                values = values.str.replace(pattern, replacement, flags=re.I, regex=True)
        out[col] = values
    return out


def run_recode_value(p):
    """由项目 src/1.split_raw/1.3recode_value.py 调用。p 为本次项目状态。"""
    p.df = p.record(
        "1.3recode_value.csv",
        recode_value(
            p.df,
            [*p.protect, *p.RECODE_EXCLUDE],
            p.RECODE,
            p.USE_DEFAULT_RECODE,
            p.RECODE_PROFILE,
            getattr(p, "RECODE_BY_QUESTION", None),
            getattr(p, "RECODE_MAX_UNIQUE", 10),
        ),
    )
