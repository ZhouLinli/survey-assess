from helperfunction import email_keys



def merge_gp(df, roster, left_key, right_key, local_part=False):
    """
    用问卷和名册的规范化键做左连接，保留所有答卷。重复名册键报错，缺失键互不匹配。返回原行顺序及附加字段。

    调用位置：template_alchemer/src/2.add_var/2.1_2merge_gp.py。
    """
    left = df.assign(_roster_key=email_keys(df[left_key], local_part))
    right = roster.assign(_roster_key=email_keys(roster[right_key], local_part)).drop(columns=right_key)
    overlap = set(df).intersection(right)
    if overlap:
        raise ValueError(f"名册字段与问卷重名：{overlap}")
    return left.merge(right.dropna(subset=["_roster_key"]), on="_roster_key", how="left",
                      validate="many_to_one").drop(columns="_roster_key")


def run_merge_gp(p):
    """由项目 src/2.add_var/2.1_2merge_gp.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 merge_gp 说明。
    """
    if p.POP_FILE:
        p.df = p.record("2.1_2merge_gp.csv", merge_gp(p.df, p.pop, p.SURVEY_KEY, p.POP_KEY, p.EMAIL_KEY))
