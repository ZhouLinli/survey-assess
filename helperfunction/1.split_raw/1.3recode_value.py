from helperfunction import USE_DEFAULT_RECODE
import re
from helperfunction import rename_values



def recode_value(df, protected=(), overrides=None, use_defaults=USE_DEFAULT_RECODE, earlier_profile=None, exact_by_question=None):
    """
    输入问卷、保护字段、优先规则和共享默认开关。按顺序用不区分大小写的正则替换；完全匹配可写 ^Good$。返回新表，缺失仍为空。ID、数值题和分组键应加入 protected。exact_by_question 可传 {原始题干: {原值: 新值}}；先逐题精确替换，再执行跨题规则，避免相同数字在不同量表中被误解。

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
        for pattern, replacement in rules.items():
            if replacement is None:
                missing_pattern = re.compile(pattern, re.I)
                values = values.mask(values.map(lambda value: bool(missing_pattern.search(value)) if isinstance(value, str) else False))
            else:
                values = values.str.replace(pattern, replacement, flags=re.I, regex=True)
        out[col] = values
    return out


def run_recode_value(p):
    """由项目 src/1.split_raw/1.3recode_value.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 recode_value 说明。
    """
    p.df = p.record("1.3recode_value.csv", recode_value(p.df, [*p.protect, *p.RECODE_EXCLUDE], p.RECODE, p.USE_DEFAULT_RECODE, p.RECODE_PROFILE,
        getattr(p, "RECODE_BY_QUESTION", None)))
