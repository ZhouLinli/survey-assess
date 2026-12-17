import re
import pandas as pd


def _norm_group_sec(value):
    """将分组名规范化为大小写及下划线/空格不敏感形式（并容忍 demo_ 前缀）。"""
    s = str(value).strip()
    if s.casefold().startswith("demo_"):
        s = s[5:]
    return re.sub(r"[\s_]+", " ", s).casefold()


def practical_difference(table, group_sections):
    """
    在指定分组内计算未屏蔽亚组最高与最低比例的百分点差，例如 (0.60−0.50)×100=10 个百分点。
    - group_sections 匹配对大小写、下划线与空格不敏感（如 "class"/"Class"、"res_comm"/"Res Comm"/"Res comm" 均可命中）。
    - 自动排除已被 7.0 掩码的极小亚组（percent_txt == "masked"）及缺失比例行，对同组其余 >=2 个未屏蔽亚组继续计算百分点差。
    - 3/5/10 分别标一、二、三个撇号；阈值来自 DEI 的展示约定。数值题及单一未屏蔽组不参与。

    调用位置：template_alchemer/src/7.tableau/7.1_2practicalSig.py。
    """
    out = table.copy()
    out["range_pp"] = float("nan")
    out["practicalSig"] = ""
    if isinstance(group_sections, str):
        if group_sections.strip().lower() == "auto":
            target_norms = {
                _norm_group_sec(v)
                for v in out.group_sec.dropna().unique().tolist()
                if _norm_group_sec(v) not in {"", "overall", "year"}
            }
        else:
            target_norms = {_norm_group_sec(group_sections)} if group_sections.strip() else set()
    else:
        target_norms = {_norm_group_sec(g) for g in (group_sections or ()) if g is not None and str(g).strip()}
    if not target_norms:
        return out

    unmasked = (
        out.percent_txt.astype("string").ne("masked").fillna(True)
        if "percent_txt" in out.columns
        else pd.Series(True, index=out.index)
    )
    sec_match = out.group_sec.map(lambda v: pd.notna(v) and _norm_group_sec(v) in target_norms)
    not_num = ~out.question_type.astype("string").str.strip().str.casefold().isin({"num sum", "num_sum"}).fillna(False)
    eligible = out.loc[unmasked & out.percent.notna() & sec_match & not_num]
    for _, rows in eligible.groupby(["ORIGIONAL_question", "original_answer", "group_sec"], sort=False):
        if len(rows) < 2 or rows.group_detail.duplicated().any():
            continue
        difference = round((rows.percent.max() - rows.percent.min()) * 100, 10)
        out.loc[rows.index, "range_pp"] = difference
        out.loc[rows.index, "practicalSig"] = "'" * sum(difference >= t for t in (3, 5, 10))
    return out


def run_practical_difference(p):
    """由项目 src/7.tableau/7.1_2practicalSig.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 practical_difference 说明。
    """
    p.table = p.record("7.1_2practicalSig.xlsx", practical_difference(p.table, p.PRACTICAL_GROUPS))
