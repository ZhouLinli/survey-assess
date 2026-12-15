from helperfunction import email_keys



def attach_contact_fields(responses, roster, response_key, roster_key, fields, local_part=False):
    """
    按规范化邮箱把本期名册字段加回已答卷。名册键须唯一；相同姓名不作为匹配依据。返回每份答卷一行。

    调用位置：template_alchemer/src/1.contact_Collect/1.4responses_roster.py。
    """
    right = roster.loc[:, fields].assign(_contact_key=email_keys(roster[roster_key], local_part))
    left = responses.assign(_contact_key=email_keys(responses[response_key], local_part))
    return left.merge(right.dropna(subset=["_contact_key"]), on="_contact_key", how="left", validate="many_to_one", suffixes=("", "_roster")).drop(columns="_contact_key")


def run_attach_contact_fields(p):
    """由项目 src/1.contact_Collect/1.4responses_roster.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 attach_contact_fields 说明。
    """
    if p.CONTACT_ROSTER:
        p.record("1.4responses_roster.csv", attach_contact_fields(
            p.reply, p.cohort, p.RESPONSE_EMAIL, p.CONTACT_EMAIL, p.CONTACT_FIELDS, p.EMAIL_KEY))
