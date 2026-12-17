import math
import pandas as pd


def round_distribution_to_100(percents: list[float]) -> list[int]:
    """对完整互斥单选题分布（sum ≈ 1.0，每项 > 0）执行「非零保底 1% + 最大余数法」：
    - 保证所有非真 0 项至少显示 1%（绝不出现 83% + 16% + 0% = 99%）；
    - 保证该完整分布的整数显示百分比严格加总为 100%。
    """
    n = len(percents)
    if n == 0:
        return []
    raw = [float(p) * 100.0 for p in percents]
    if n > 100:
        floors = [int(math.floor(x)) for x in raw]
        rem = 100 - sum(floors)
        order = sorted(range(n), key=lambda i: raw[i] - floors[i], reverse=True)
        for i in order[:max(0, rem)]:
            floors[i] += 1
        return floors

    vals = [max(1, int(math.floor(x))) for x in raw]
    diff = 100 - sum(vals)
    if diff > 0:
        order = sorted(range(n), key=lambda i: (raw[i] - vals[i]), reverse=True)
        for i in order[:diff]:
            vals[i] += 1
    elif diff < 0:
        for _ in range(-diff):
            candidates = [i for i in range(n) if vals[i] > 1]
            if not candidates:
                break
            pick = max(candidates, key=lambda i: (vals[i] - raw[i], vals[i]))
            vals[pick] -= 1
    return vals


def _format_single_pct(v) -> str:
    if pd.isna(v):
        return ""
    val = float(v)
    if val == 0.0:
        return "0%"
    if 0.0 < val < 0.005:
        return "<1%"
    return f"{val:.0%}"


def display_text(table):
    """
    生成 percent_txt 与 subsec_txt（底层精确浮点 percent 保持不变，供统计检验与图表条长使用）：
    - 数值题（num_sum）：显示原单位数值；
    - 完整互斥单选题（regular question 且同组各正项比例之和 ≈ 100%）：采用「非零保底 1% + 最大余数法」，
      使展示标签严格加总至 100%（例如 83.4% / 16.2% / 0.4% → 83% / 16% / 1%）；
    - 多选题或过滤后的非完整分布：极小非零项（0 < p < 0.5%）统一显示 "<1%"，绝不误标为 "0%"。

    调用位置：template_alchemer/src/6.format/6.4add_txt.py。
    """
    out = table.copy()
    out["percent_txt"] = out.percent.map(_format_single_pct)

    qtype_low = out.question_type.astype("string").str.strip().str.casefold()
    numeric = qtype_low.eq("num_sum") | qtype_low.eq("num sum")
    out.loc[numeric, "percent_txt"] = out.loc[numeric, "percent"].map(lambda v: f"{v:g}" if pd.notna(v) else "")

    # 识别完整互斥单选题分布并应用非零保底 1% + 最大余数凑 100%
    reg_mask = qtype_low.eq("regular question") & out.percent.notna() & out.percent.gt(0)
    if reg_mask.any():
        q_col = "ORIGIONAL_question" if "ORIGIONAL_question" in out.columns else "question"
        sub_key = out["subanswer"].fillna("") if "subanswer" in out.columns else pd.Series("", index=out.index)
        g_cols = [c for c in (q_col, "group_sec", "group_detail") if c in out.columns]
        reg_df = out.loc[reg_mask].assign(_sub_key=sub_key.loc[reg_mask])
        for _, grp in reg_df.groupby([*g_cols, "_sub_key"], sort=False, dropna=False):
            if len(grp) < 2:
                continue
            if "total_n" in grp.columns and grp["total_n"].dropna().nunique() > 1:
                continue
            total_p = float(grp["percent"].sum())
            if abs(total_p - 1.0) <= 0.005:
                rounded = round_distribution_to_100(grp["percent"].astype(float).tolist())
                out.loc[grp.index, "percent_txt"] = [f"{v}%" for v in rounded]

    out["subsec_txt"] = out.section + "." + out.subsec_num.astype(str) + "." + out.subsection
    return out


def run_display_text(p):
    """由项目 src/6.format/6.4add_txt.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 display_text 说明。
    """
    p.table = p.record("6.4add_txt.xlsx", display_text(p.table))
