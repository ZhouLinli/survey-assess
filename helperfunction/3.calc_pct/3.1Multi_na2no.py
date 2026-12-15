def fill_unchecked(df, multi):
    """
    对已填写某一选项的受访者，可将同题其余空格标记为 No: 选项；整题未答保持缺失。仅在问卷设计明确空格表示未勾选时使用。返回处理后的表。

    调用位置：template_alchemer/src/3.calc_pct/3.1Multi_na2no.py。
    """
    out = df.copy()
    for cols in multi.values():
        answered = out[cols].notna().any(axis=1)
        for col in cols:
            out.loc[answered, col] = out.loc[answered, col].fillna("No: " + col.split(":", 1)[0].strip())
    return out


def run_fill_unchecked(p):
    """由项目 src/3.calc_pct/3.1Multi_na2no.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 fill_unchecked 说明。
    """
    if p.FILL_UNCHECKED:
        p.df = p.record("3.1Multi_na2no.csv", fill_unchecked(p.df, p.multi))
