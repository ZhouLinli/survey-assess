import pandas as pd
import re



def prep_history(history, layout="long"):
    """
    接收历史原表。long 格式是 FIS 的 question/answer/group/percent；item 格式是 UG 的 item/year/prt；wide 格式是一列 item 和多个四位年份列。返回 history_qa、group、percent 及可选分子分母。输入比例单位是 0–1。

    调用位置：template_alchemer/src/4.add_pct/4.1_1prep_history.py。
    """
    out = history.copy()
    if layout in {"wide", "item"} and "item" not in out and "col" in out:
        out = out.rename(columns={"col": "item"})
    if layout == "wide":
        years = [c for c in out if re.fullmatch(r"[0-9]{4}", str(c))]
        if not years:
            raise ValueError("wide 历史表没有四位年份列")
        out = out.melt(id_vars="item", value_vars=years, var_name="year", value_name="prt")
        layout = "item"
    if layout == "item":
        out = out.rename(columns={"item": "history_qa", "year": "group", "prt": "percent"})
    elif layout == "long":
        out["history_qa"] = out.question.astype("string") + " " + out.answer.astype("string")
    else:
        raise ValueError(f"未知历史格式：{layout}")
    out = out.dropna(subset=["history_qa", "group", "percent"]).copy()
    out["group"] = "year:" + out.group.astype(str).str.replace(r"(?i)^year:\s*", "", regex=True).str.strip()
    out["percent"] = pd.to_numeric(out.percent, errors="raise")
    for col in ["total_n", "count"]:
        if col not in out:
            out[col] = pd.NA
        out[col] = pd.to_numeric(out[col], errors="raise")
    return out[["history_qa", "group", "percent", "total_n", "count"]]


def run_prep_history(p):
    """由项目 src/4.add_pct/4.1_1prep_history.py 调用。p 为本次项目状态。
    下列调用使用项目设置，并按所示文件名保存中间表或更新 p，返回 None。
    各算法参数、注意事项和原始文件见本模块的 prep_history 说明。
    """
    if p.HISTORY_FILE:
        p.history = p.record("4.0history.csv", prep_history(p.read(p.HISTORY_FILE), p.HISTORY_LAYOUT))
        p.record("4.1_1prep_qa_map.csv", p.history[["history_qa"]].drop_duplicates())
