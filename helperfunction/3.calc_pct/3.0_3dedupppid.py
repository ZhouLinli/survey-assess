from helperfunction import DEDUP_KEEP
def dedup_respondents(df, id_col, keep=DEDUP_KEEP):
    """
    每行须有真实的唯一受访者编号。重答按原始顺序留 first 或 last。缺失 ID 会将多人错误合并，故报错并提示修复。输出每人一行的表。

    调用位置：template_alchemer/src/3.calc_pct/3.0_3dedupppid.py。
    """
    if id_col not in df:
        raise ValueError(f"缺少 ID 列 {id_col!r}。请设置 0_0filepath.py 的 ID 或 0_1.1kept_col.py 的 RENAME")
    if df[id_col].isna().any() or df[id_col].astype("string").str.strip().eq("").any():
        raise ValueError(f"{id_col} 有空值，请核对名册匹配或选择完整编号")
    return df.drop_duplicates(subset=id_col, keep=keep).copy()


def run_dedup_respondents(p):
    """由项目 src/3.calc_pct/3.0_3dedupppid.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 dedup_respondents 说明。
    """
    p.df = p.record("3.0_3SETUP.csv", dedup_respondents(p.df, p.ID, p.DEDUP_KEEP))
