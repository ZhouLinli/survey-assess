import pandas as pd
import re


def _infer_history_layout(columns) -> str:
    cols = {str(c).strip() for c in columns}
    if {"question", "answer", "group", "percent"}.issubset(cols):
        return "long"
    if {"item", "year", "prt"}.issubset(cols) or {"col", "year", "prt"}.issubset(cols):
        return "item"
    if any(re.fullmatch(r"[0-9]{4}", c) for c in cols) and ({"item", "col"} & cols):
        return "wide"
    return "long"


def _parse_percent_series(series: pd.Series) -> pd.Series:
    s = series.astype("string").str.strip()
    is_pct_str = s.str.endswith("%", na=False)
    cleaned = s.str.rstrip("%").str.strip()
    nums = pd.to_numeric(cleaned, errors="raise").astype(float)
    nums = nums.where(~is_pct_str, nums / 100.0)
    return nums


def prep_history(history, layout="long"):
    """
    接收历史原表。支持四种 layout：
    - "long"（默认，即去年输出的 data/4.3merged.csv 格式）：列为 question, answer, group, percent（可选 total_n, count）；
    - "item"：列为 item, year, prt；
    - "wide"：列为 item + 多个四位年份列（如 2024, 2025）；
    - "auto"：按表头自动判定以上格式。
    支持 0–1 比例或 "56%" 百分比字符串，自动标准化为 0–1 比例；并校验源历史表自身无重复 (history_qa, group)。

    调用位置：template_alchemer/src/4.add_pct/4.1_1prep_history.py。
    """
    out = history.copy()
    out.columns = [str(c).strip() for c in out.columns]
    if layout == "auto":
        layout = _infer_history_layout(out.columns)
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
        out["history_qa"] = out.question.astype("string").str.strip() + " " + out.answer.astype("string").str.strip()
    else:
        raise ValueError(f"未知历史格式：{layout}（支持 'long' / 'item' / 'wide' / 'auto'）")

    out["history_qa"] = out["history_qa"].astype("string").str.strip()
    out = out.dropna(subset=["history_qa", "group", "percent"]).copy()
    raw_year = (
        out["group"]
        .astype(str)
        .str.replace(r"(?i)^year:\s*", "", regex=True)
        .str.strip()
        .str.replace(r"\.0$", "", regex=True)
    )
    out["group"] = "year:" + raw_year
    out["percent"] = _parse_percent_series(out["percent"])
    for col in ["total_n", "count"]:
        if col not in out:
            out[col] = pd.NA
        out[col] = pd.to_numeric(out[col], errors="raise")

    dup_mask = out.duplicated(["history_qa", "group"], keep=False)
    if dup_mask.any():
        dups = (
            out.loc[dup_mask, ["group", "history_qa"]]
            .drop_duplicates()
            .head(5)
            .apply(lambda r: f"[{r['group']}] {r['history_qa']}", axis=1)
            .tolist()
        )
        n_pairs = int(out.loc[dup_mask, ["group", "history_qa"]].drop_duplicates().shape[0])
        raise ValueError(
            f"历史源文件自身存在 {n_pairs} 组重复的 (年份, history_qa) 行（示例：{dups}）。"
            "请确认 HISTORY_FILE 使用的是仅含年度总体的汇总表（如去年 data/4.3merged.csv），"
            "而非混入人口分组的 4.4full_pct.xlsx / 7.1tableau.xlsx，并清理重复行后重跑。"
        )

    return out[["history_qa", "group", "percent", "total_n", "count"]]


def run_prep_history(p):
    """由项目 src/4.add_pct/4.1_1prep_history.py 调用。p 为本次项目状态。"""
    if p.HISTORY_FILE:
        p.history = p.record("4.0history.csv", prep_history(p.read(p.HISTORY_FILE), p.HISTORY_LAYOUT))
        p.record("4.1_1prep_qa_map.csv", p.history[["history_qa"]].drop_duplicates())
