from difflib import get_close_matches


def crosstab_gp(df, columns):
    """
    输入问卷及需要同时作为分组分析的问题。输出额外的 demo_ 列及去除完全重复行后的表。原题保留，可在 SKIP_QUESTIONS 排除。

    调用位置：template_alchemer/src/2.add_var/2.3crosstab_gp.py。
    """
    out = df.copy()
    for column in columns or ():
        if column not in out.columns:
            near = get_close_matches(str(column), list(out.columns), n=3, cutoff=0.45)
            hint = f"最相近列名：{near}" if near else "请核对 data/1.5clear_q.csv 表头"
            raise ValueError(
                f"GROUP_COLUMNS 中的列 {column!r} 不存在；请检查 src/0.setup/0_2population.py 的 GROUP_COLUMNS（需填 Step 1.5 清理后的列名）。{hint}"
            )
        target = "demo_" + column
        if target in out:
            raise ValueError(f"已有分组列 {target}")
        out[target] = out[column]
    return out.drop_duplicates()


def run_crosstab_gp(p):
    """由项目 src/2.add_var/2.3crosstab_gp.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 crosstab_gp 说明。
    """
    p.df = p.record("2.3crosstab_gp.csv", crosstab_gp(p.df, p.GROUP_COLUMNS))
