def nonrespondents(cohort, roster_keys, responded, fields, name_col=None):
    """
    按标准键排除已回复者；返回指定联系字段。姓名为“姓, 名”时可同时生成姓名两列。请核对人数及空邮箱。

    调用位置：template_alchemer/src/1.contact_Collect/1.3contactlist.py。
    """
    out = cohort.loc[roster_keys.notna() & ~roster_keys.isin(responded)].copy()
    if name_col:
        parts = out[name_col].astype("string").str.partition(",")
        out["Last Name"] = parts[0].str.strip()
        out["First Name"] = parts[2].str.strip()
        fields = [*fields, "First Name", "Last Name"]
    return out.loc[:, list(dict.fromkeys(fields))]


def run_nonrespondents(p):
    """由项目 src/1.contact_Collect/1.3contactlist.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 nonrespondents 说明。
    """
    if p.CONTACT_ROSTER:
        from helperfunction import email_keys
        keys = email_keys(p.cohort[p.CONTACT_EMAIL], p.EMAIL_KEY)
        fields = [p.CONTACT_EMAIL, *p.CONTACT_FIELDS]
        p.record("1.3contactlist.csv", nonrespondents(p.cohort, keys, p.responded, fields, p.CONTACT_NAME))
