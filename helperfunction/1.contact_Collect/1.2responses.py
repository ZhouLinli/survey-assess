def email_keys(values, local_part=False):
    """
    输入邮箱或键列。返回去除两端空白并小写的字符串列，缺失保留。local_part=True 时只比较 @ 前的字符，同名跨域地址会冲突。

    调用位置：template_alchemer/src/1.contact_Collect/1.2responses.py。
    """
    keys = values.astype("string").str.strip().str.lower().replace("", None)
    return keys.str.split("@", n=1).str[0] if local_part else keys


def run_email_keys(p):
    """由项目 src/1.contact_Collect/1.2responses.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 email_keys 说明。
    """
    if p.CONTACT_ROSTER:
        p.reply = p.read(p.CONTACT_RESPONSES)
        p.responded = email_keys(p.reply[p.RESPONSE_EMAIL], p.EMAIL_KEY)
