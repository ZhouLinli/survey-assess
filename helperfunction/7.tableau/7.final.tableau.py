import re
import pandas as pd


def _norm_group_sec(value):
    """将分组名规范化为大小写及下划线/空格不敏感形式（并容忍 demo_ 前缀）。"""
    s = str(value).strip()
    if s.casefold().startswith("demo_"):
        s = s[5:]
    return re.sub(r"[\s_]+", " ", s).casefold()


def tableau_output(table, include=(), rename=None, remove_single_detail=False):
    """
    输入已屏蔽及检验后的表。可按分组过滤（include）、改显示名（rename）、去掉只有一个类别的分组。
    include 与 rename 均优先精确匹配，未命中时自动回退至大小写及下划线/空格不敏感匹配。
    生成 Tableau 使用的数值与文字列，显著性文字区分“未检验”和“未达阈值”，
    若存在 Wilson 置信区间列则同步生成便于 Tooltip 展示的 wilson_ci_txt。

    调用位置：template_alchemer/src/7.tableau/7.final.tableau.py。
    """
    include_list = [g for g in (include or ()) if g is not None and str(g).strip()]
    if include_list:
        include_exact = set(include_list)
        include_norms = {_norm_group_sec(g) for g in include_list}
        mask = table.group_sec.map(
            lambda v: pd.notna(v) and (v in include_exact or _norm_group_sec(v) in include_norms)
        )
        out = table.loc[mask].copy()
    else:
        out = table.copy()

    rename_exact = dict(rename or {})
    if rename_exact:
        rename_norm = {_norm_group_sec(k): v for k, v in rename_exact.items()}
        out["group_sec"] = out.group_sec.map(
            lambda v: rename_exact[v]
            if v in rename_exact
            else (rename_norm.get(_norm_group_sec(v), v) if pd.notna(v) else v)
        )

    if remove_single_detail:
        n = out.groupby(["question", "original_answer", "group_sec"]).group_detail.transform("nunique")
        out = out.loc[n.gt(1) | out.group_sec.isin(["Overall", "Year"])].copy()
    out["statistical significance"] = out.sig.map({"***": "p < 0.001", "**": "p < 0.01", "": "p ≥ 0.01"}).where(out.p_value.notna(), "Not tested")
    out["practical significance"] = out.range_pp.map(lambda v: f"{v:g} percentage points" if pd.notna(v) else "Not compared")
    out["percent_cnt"] = [f"{v} (n={int(n)})" if pd.notna(n) else v for v, n in zip(out.percent_txt, out["count"].mask(out.question_type.eq("Num sum")))]
    for flag in ["sig", "practicalSig"]:
        out["percent_" + flag] = (out.percent_txt + " " + out[flag]).str.strip()
        out["percent_cnt_" + flag] = (out.percent_cnt + " " + out[flag]).str.strip()
    if {"wilson_lower", "wilson_upper"}.issubset(out.columns):
        out["wilson_ci_txt"] = [
            f"{lo:.0%}–{hi:.0%}" if pd.notna(lo) and pd.notna(hi) else ""
            for lo, hi in zip(out["wilson_lower"], out["wilson_upper"])
        ]
    return out.drop_duplicates()


def run_tableau_output(p, remove_single_detail):
    """由项目 src/7.tableau/7.final.tableau.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 tableau_output 说明。
    """
    from helperfunction import DEFAULT_GROUP_LABELS, USE_DEFAULT_GROUP_LABELS

    use_defaults = getattr(p, "USE_DEFAULT_GROUP_LABELS", USE_DEFAULT_GROUP_LABELS)
    base_labels = dict(DEFAULT_GROUP_LABELS) if use_defaults else {}
    merged_labels = {**base_labels, **(getattr(p, "GROUP_LABELS", None) or {})}
    p.table = p.record("7.1tableau.xlsx", tableau_output(p.table, p.INCLUDE_GROUPS, merged_labels, remove_single_detail))
    p.export("7.1tableau.xlsx", p.table)
