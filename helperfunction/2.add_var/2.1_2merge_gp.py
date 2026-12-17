from helperfunction import email_keys


def merge_gp(df, roster, left_key, right_key, local_part=False):
    """
    用问卷和名册的规范化键做左连接，保留所有答卷（自动兼容 Excel 浮点尾随 .0、前后空白并保留前导零）。
    重复名册键或重名字段报错，缺失键互不匹配。返回原行顺序及附加字段。

    调用位置：template_alchemer/src/2.add_var/2.1_2merge_gp.py。
    """
    if left_key not in df.columns:
        raise ValueError(
            f"SURVEY_KEY={left_key!r} not found in survey table. Check data/2.1_2_0merge_gp_prep.xlsx and update SURVEY_KEY in src/0.setup/0_2population.py."
        )
    if right_key not in roster.columns:
        raise ValueError(
            f"POP_KEY={right_key!r} not found in roster table. Check data/2.1_2_0merge_gp_prep.xlsx and update POP_KEY in src/0.setup/0_2population.py."
        )
    left = df.assign(_roster_key=email_keys(df[left_key], local_part))
    right = roster.assign(_roster_key=email_keys(roster[right_key], local_part)).drop(columns=right_key)
    overlap = set(df).intersection(right)
    if overlap:
        raise ValueError(
            f"Roster columns overlap with survey columns: {overlap}. Open data/2.1_2_0merge_gp_prep.xlsx to review `flag` and `suggestion`."
        )
    right_valid = right.dropna(subset=["_roster_key"])
    dup_mask = right_valid["_roster_key"].duplicated(keep=False)
    if dup_mask.any():
        samples = right_valid.loc[dup_mask, "_roster_key"].unique()[:5].tolist()
        raise ValueError(
            f"Duplicate roster keys found in {right_key!r} (samples: {samples}). Open data/2.1_2_0merge_gp_prep.xlsx and deduplicate the roster."
        )
    return left.merge(right_valid, on="_roster_key", how="left",
                      validate="many_to_one").drop(columns="_roster_key")


def run_merge_gp(p):
    """由项目 src/2.add_var/2.1_2merge_gp.py 调用。p 为本次项目状态。"""
    if p.POP_FILE:
        p.df = p.record("2.1_2merge_gp.csv", merge_gp(p.df, p.pop, p.SURVEY_KEY, p.POP_KEY, p.EMAIL_KEY))
