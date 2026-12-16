from helperfunction import DEDUP_KEEP


def dedup_respondents(df, id_col, keep=DEDUP_KEEP):
    """
    每行须有真实的唯一受访者编号。重答按原始顺序留 first 或 last。缺失 ID 会将多人错误合并，故报错并提示修复。输出每人一行的表。

    调用位置：template_alchemer/src/3.calc_pct/3.0_3dedupppid.py。
    """
    if id_col not in df:
        raise ValueError(
            f"缺少 ID 列 {id_col!r}。请打开 data/3.0_0setup_prep.xlsx 查看 suggestion，并设置 0_0filepath.py 的 ID 或 0_1.1kept_col.py 的 RENAME"
        )
    if df[id_col].isna().any() or df[id_col].astype("string").str.strip().eq("").any():
        raise ValueError(
            f"{id_col} 有空值，请打开 data/3.0_0setup_prep.xlsx 查看 suggestion 并核对原始表或名册匹配"
        )
    return df.drop_duplicates(subset=id_col, keep=keep).copy()


def run_dedup_respondents(p):
    """由项目 src/3.calc_pct/3.0_3dedupppid.py 调用。p 为本次项目状态。"""
    p.df = p.record("3.0_3SETUP.csv", dedup_respondents(p.df, p.ID, p.DEDUP_KEEP))
