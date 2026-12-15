import re



def label_options(df, multi, label=False):
    """
    若每个选项列存 Yes/No 等通用值，设置 label=True 生成 Yes: Art 等标签。否则保留已有选项文字。返回副本。

    调用位置：template_alchemer/src/3.calc_pct/3.0_2SETUP_Ans.py。
    """
    out = df.copy()
    if label:
        for cols in multi.values():
            for col in cols:
                option = re.sub(r"\W+$", "", col.split(":", 1)[0].strip())
                out[col] = out[col].astype("string") + ": " + option
    return out


def run_label_options(p):
    """由项目 src/3.calc_pct/3.0_2SETUP_Ans.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 label_options 说明。
    """
    p.df = p.record("3.0_2SETUP.csv", label_options(p.df, p.multi, p.MULTI_LABEL))
