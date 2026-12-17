import pandas as pd
# 共享默认值来自 helperfunction/0.setup：USE_POP_DEFAULTS、DEFAULT_POP_VALUES
from helperfunction import USE_POP_DEFAULTS, DEFAULT_POP_VALUES, email_keys


def _clean_text_cell(value):
    if pd.isna(value):
        return value
    if isinstance(value, str):
        cleaned = value.strip()
        return None if cleaned == "" else cleaned
    return value


def prepare_population(roster, key, columns, rename, replacements, lookup=None, lookup_key=None, use_defaults=USE_POP_DEFAULTS, derived=None):
    """
    先清理表头空白并改名，再可选按专业等键接对照表。columns 显式列出要输出的字段，避免把姓名等纳入分组。
    返回键和 demo_ 前缀的分析字段；重复对照键报错。use_defaults 启用 FIS 的列限定编码；
    derived 为 {新字段: 接收名册并返回一列的函数}，例如由 associations 构造运动员标志。

    调用位置：template_alchemer/src/2.add_var/2.1_1pop_gp.py。
    """
    out = roster.copy()
    out.columns = [str(c).strip() for c in out.columns]
    out = out.rename(columns=rename or {})
    if key not in out.columns:
        raise ValueError(
            f"名册中找不到主键 POP_KEY={key!r}；请在 src/0.setup/0_2population.py 核对 POP_KEY 与 POP_RENAME"
            f"（当前名册列：{list(out.columns)}）。"
        )

    cols = list(dict.fromkeys(columns or []))
    if key in cols:
        raise ValueError(
            f"POP_COLUMNS 不应包含主键 {key!r}（主键仅用于合并，不应转为 demo_{key} 分组）；"
            "请从 src/0.setup/0_2population.py 的 POP_COLUMNS 中移除该字段。"
        )

    if lookup is not None:
        lk = lookup.copy()
        lk.columns = [str(c).strip() for c in lk.columns]
        if lookup_key not in out.columns:
            raise ValueError(
                f"名册中找不到对照键 LOOKUP_KEY={lookup_key!r}；请检查 POP_RENAME 与 LOOKUP_KEY。"
            )
        if lookup_key not in lk.columns:
            raise ValueError(
                f"对照表中找不到 LOOKUP_KEY={lookup_key!r}（当前对照表列：{list(lk.columns)}）。"
            )
        out["_lookup_join_key"] = email_keys(out[lookup_key], local_part=False)
        lk["_lookup_join_key"] = email_keys(lk[lookup_key], local_part=False)
        lk_valid = lk.dropna(subset=["_lookup_join_key"]).drop(columns=[lookup_key])
        out = out.merge(lk_valid, on="_lookup_join_key", how="left", validate="many_to_one").drop(
            columns=["_lookup_join_key"]
        )

    for name, transform in (derived or {}).items():
        out[name] = transform(out)

    missing_cols = [c for c in cols if c not in out.columns]
    if missing_cols:
        raise ValueError(
            f"名册中找不到 POP_COLUMNS 指定的列：{missing_cols}；"
            f"请检查 src/0.setup/0_2population.py 的 POP_RENAME / LOOKUP_FILE / POP_DERIVED"
            f"（可用列：{list(out.columns)}）。"
        )

    out = out.loc[:, [key, *cols]].copy()
    replacements = replacements or {}
    for col in cols:
        out[col] = out[col].map(_clean_text_cell)
        rules = {**(DEFAULT_POP_VALUES.get(col, {}) if use_defaults else {}), **replacements.get(col, {})}
        if rules:
            out[col] = out[col].replace(rules)
    return out.rename(columns={c: "demo_" + c for c in cols})


def run_prepare_population(p):
    """由项目 src/2.add_var/2.1_1pop_gp.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 prepare_population 说明。
    """
    if p.POP_FILE:
        lookup = p.read(p.LOOKUP_FILE) if p.LOOKUP_FILE else None
        p.pop = p.record("2.1_1pop_gp.csv", prepare_population(p.read(p.POP_FILE), p.POP_KEY,
            p.POP_COLUMNS, p.POP_RENAME, p.POP_VALUES, lookup, p.LOOKUP_KEY, p.USE_POP_DEFAULTS, p.POP_DERIVED))
