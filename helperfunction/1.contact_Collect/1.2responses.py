import math
import re
import numpy as np
import pandas as pd

_TRAILING_ZERO_FLOAT_RE = re.compile(r"^(\d+)\.0+$")


def _normalize_single_key(value, local_part=False):
    """规范化单个连接键：去除两端空白、统一小写、剥离 Excel 纯数字浮点尾随 .0，严格保留前导零与缺失值。"""
    if pd.isna(value):
        return pd.NA
    if isinstance(value, bool):
        text = str(value).strip().lower()
    elif isinstance(value, (int, np.integer)):
        text = str(int(value))
    elif isinstance(value, (float, np.floating)):
        fval = float(value)
        if not math.isfinite(fval):
            return pd.NA
        text = str(int(fval)) if fval.is_integer() else str(fval).strip().lower()
    else:
        text = str(value).strip()
        if not text:
            return pd.NA
        m = _TRAILING_ZERO_FLOAT_RE.match(text)
        if m:
            # 纯字符串截尾：保留 "001042.0" -> "001042" 的前导零
            text = m.group(1)
        text = text.lower()
    if not text:
        return pd.NA
    if local_part and "@" in text:
        text = text.split("@", 1)[0].strip()
        if not text:
            return pd.NA
    return text


def email_keys(values, local_part=False):
    """
    输入邮箱或主键列（如 ppid / email）。返回去除两端空白、统一小写且自动剥离 Excel 纯数字浮点尾随 .0 的字符串列
    （严格保留前导零如 "001042" 与字母前缀如 "p0000123"，缺失与纯空白保留为缺失）。
    local_part=True 时只比较 @ 前的字符，仅适合同一机构的邮箱地址。

    调用位置：template_alchemer/src/1.contact_Collect/1.2responses.py。
    """
    idx = values.index if isinstance(values, pd.Series) else None
    normalized = [_normalize_single_key(v, local_part=local_part) for v in values]
    return pd.Series(normalized, index=idx, dtype="string")


def run_email_keys(p):
    """由项目 src/1.contact_Collect/1.2responses.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 email_keys 说明。
    """
    if p.CONTACT_ROSTER:
        p.reply = p.read(p.CONTACT_RESPONSES)
        p.responded = email_keys(p.reply[p.RESPONSE_EMAIL], p.EMAIL_KEY)
