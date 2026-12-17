import numpy as np
import pandas as pd
from helperfunction import MASK_N, WILSON_UNSTABLE_PP

_Z_95 = 1.959963984540054


def wilson_ci_bounds(count, total_n, z=_Z_95):
    """计算单个二项比例的 Wilson 置信区间 (lower, upper)，范围 [0, 1]。"""
    p = count / total_n
    z2 = z * z
    denom = 1.0 + z2 / total_n
    center = (p + z2 / (2.0 * total_n)) / denom
    half = (z * np.sqrt((p * (1.0 - p) + z2 / (4.0 * total_n)) / total_n)) / denom
    return max(0.0, float(center - half)), min(1.0, float(center + half))


def mask_small_groups(table, min_n=MASK_N, historical_years=(), unstable_pp=WILSON_UNSTABLE_PP):
    """
    发布表按每题、每组的有效人数 total_n 屏蔽。默认沿用 FIS 的 <5 界限，本期未知分母也屏蔽。
    historical_years 来自已映射的旧汇总；这些年度已发布的百分比可以显示，缺失分母保持空白。
    将 percent 和 count 清空，percent_txt 标 masked，以免图表把隐藏比例画成真实 0%。内部 6.6 表保留原数值。

    同时为所有未屏蔽且有真实整数分子分母的非数值题行计算 95% Wilson 置信区间：
    - wilson_lower / wilson_upper：0–1 比例区间
    - wilson_width_pp：区间宽度（百分点）
    - unstable_ci：宽度 > unstable_pp（默认 20pp）时标为 "Unstable (>20pp)"，否则 "Stable"

    调用位置：template_alchemer/src/7.tableau/7.0maskn.py。
    """
    if min_n < 1:
        raise ValueError("MASK_N must be a positive integer (>= 1).")
    out = table.copy()
    verified_history = out.group_sec.eq("Year") & out.group_detail.astype(str).isin(map(str, historical_years))
    small = (out.total_n.isna() & ~verified_history) | out.total_n.lt(min_n).fillna(False)
    out.loc[small, ["percent", "count"]] = float("nan")
    out.loc[small, "percent_txt"] = "masked"

    # 计算 95% Wilson 置信区间（仅限未屏蔽、非 Num sum、且具备有效整数分子分母的行）
    out["wilson_lower"] = float("nan")
    out["wilson_upper"] = float("nan")
    out["wilson_width_pp"] = float("nan")
    out["unstable_ci"] = ""

    eligible = (
        ~small
        & out.question_type.ne("Num sum")
        & out["count"].notna()
        & out["total_n"].notna()
    )
    unstable_label = f"Unstable (>{unstable_pp:g}pp)"
    for idx in out.index[eligible]:
        k = float(out.at[idx, "count"])
        n = float(out.at[idx, "total_n"])
        if n >= 1 and 0 <= k <= n and k.is_integer() and n.is_integer():
            lo, hi = wilson_ci_bounds(k, n)
            width_pp = round((hi - lo) * 100.0, 2)
            out.at[idx, "wilson_lower"] = round(lo, 6)
            out.at[idx, "wilson_upper"] = round(hi, 6)
            out.at[idx, "wilson_width_pp"] = width_pp
            out.at[idx, "unstable_ci"] = unstable_label if width_pp > unstable_pp else "Stable"
    return out


def run_mask_small_groups(p):
    """由项目 src/7.tableau/7.0maskn.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 mask_small_groups 说明。
    """
    history = getattr(p, "history", None)
    years = [] if history is None else history.group.str.removeprefix("year:").dropna().unique().tolist()
    unstable_pp = getattr(p, "WILSON_UNSTABLE_PP", WILSON_UNSTABLE_PP)
    p.table = p.record("7.2masked.xlsx", mask_small_groups(p.table, p.MASK_N, years, unstable_pp))
