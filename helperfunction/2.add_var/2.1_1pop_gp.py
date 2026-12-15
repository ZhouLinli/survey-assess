# 共享默认值来自 helperfunction/0.setup：USE_POP_DEFAULTS、DEFAULT_POP_VALUES
from helperfunction import USE_POP_DEFAULTS, DEFAULT_POP_VALUES


def prepare_population(roster, key, columns, rename, replacements, lookup=None, lookup_key=None, use_defaults=USE_POP_DEFAULTS, derived=None):
    """
    先改名，再可选按专业等键接对照表。columns 显式列出要输出的字段，避免把姓名等纳入分组。返回键和 demo_ 前缀的分析字段；重复对照键报错。use_defaults 启用 FIS 的列限定编码；derived 为 {新字段: 接收名册并返回一列的函数}，例如由 associations 构造运动员标志。

    调用位置：template_alchemer/src/2.add_var/2.1_1pop_gp.py。
    """
    out = roster.rename(columns=rename).copy()
    if lookup is not None:
        out[lookup_key] = out[lookup_key].astype("string").str.strip().str.lower()
        lookup = lookup.copy()
        lookup[lookup_key] = lookup[lookup_key].astype("string").str.strip().str.lower()
        out = out.merge(lookup.dropna(subset=[lookup_key]), on=lookup_key, how="left", validate="many_to_one")
    for name, transform in (derived or {}).items():
        out[name] = transform(out)
    out = out.loc[:, [key, *columns]].copy()
    for col in columns:
        rules = {**(DEFAULT_POP_VALUES.get(col, {}) if use_defaults else {}), **replacements.get(col, {})}
        if rules:
            out[col] = out[col].replace(rules)
    return out.rename(columns={c: "demo_" + c for c in columns})


def run_prepare_population(p):
    """由项目 src/2.add_var/2.1_1pop_gp.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 prepare_population 说明。
    """
    if p.POP_FILE:
        lookup = p.read(p.LOOKUP_FILE) if p.LOOKUP_FILE else None
        p.pop = p.record("2.1_1pop_gp.csv", prepare_population(p.read(p.POP_FILE), p.POP_KEY,
            p.POP_COLUMNS, p.POP_RENAME, p.POP_VALUES, lookup, p.LOOKUP_KEY, p.USE_POP_DEFAULTS, p.POP_DERIVED))
