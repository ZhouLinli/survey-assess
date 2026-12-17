from pathlib import Path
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


def filter_history_years(history, current_year=None, recent_years=None, exclude_years=()):
    """按配置筛选历史年份：默认保留全部历史年份；支持按 recent_years（含本年最近 N 年）或 exclude_years 剔除指定年份。"""
    out = history.copy()
    if out.empty:
        return out
    yr_str = (
        out["group"]
        .astype(str)
        .str.replace(r"(?i)^year:\s*", "", regex=True)
        .str.strip()
        .str.replace(r"\.0$", "", regex=True)
    )
    mask = pd.Series(True, index=out.index)
    if exclude_years:
        excl = {
            re.sub(r"\.0$", "", re.sub(r"(?i)^year:\s*", "", str(y).strip()).strip())
            for y in exclude_years
            if y is not None and str(y).strip() != ""
        }
        mask &= ~yr_str.isin(excl)
    if recent_years is not None:
        k = int(recent_years)
        if k < 1:
            raise ValueError("HISTORY_RECENT_YEARS 必须为正整数或 None")
        yr_num = pd.to_numeric(yr_str, errors="coerce")
        anchor = int(current_year) if current_year is not None else (int(yr_num.max()) if yr_num.notna().any() else None)
        if anchor is not None:
            min_yr = anchor - (k - 1)
            mask &= yr_num.isna() | ((yr_num >= min_yr) & (yr_num <= anchor))
    return out.loc[mask].reset_index(drop=True)


def prep_history(history, layout="long", current_year=None, recent_years=None, exclude_years=()):
    """
    接收历史原表。支持四种 layout：
    - "long"（默认，即去年输出的 data/4.3merged.csv 格式）：列为 question, answer, group, percent（可选 total_n, count）；
    - "item"：列为 item, year, prt；
    - "wide"：列为 item + 多个四位年份列（如 2024, 2025）；
    - "auto"：按表头自动判定以上格式。
    支持 0–1 比例或 "56%" 百分比字符串，自动标准化为 0–1 比例；并校验源历史表自身无重复 (history_qa, group)。
    支持通过 recent_years / exclude_years 过滤展示年份（默认全部保留）。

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

    out = out[["history_qa", "group", "percent", "total_n", "count"]]
    out = filter_history_years(
        out,
        current_year=current_year,
        recent_years=recent_years,
        exclude_years=exclude_years,
    )
    return out


def discover_auto_history_file(
    project_dir: Path,
    raw_file: str | None = None,
    exclude_files=(),
) -> str | None:
    """当 HISTORY_FILE == 'auto' 时，在 data/ 下自动查找 history* / historical* / prior* / prev* / trend* 历史汇总表。
    严格跳过流水线自身产物（如 4.3merged.csv / 4.0history.csv）、原始表、名册与映射补丁表；找不到返回 None 自动跳过。
    """
    data_dir = Path(project_dir) / "data"
    if not data_dir.is_dir():
        return None
    excluded = {Path(str(f)).name.lower() for f in (raw_file, *(exclude_files or ())) if f and str(f).strip().lower() != "auto"}
    candidates = []
    for item in sorted(data_dir.iterdir()):
        if not item.is_file():
            continue
        if item.suffix.lower() not in {".xlsx", ".xls", ".xlsm", ".csv"}:
            continue
        low = item.name.lower()
        if low in excluded or low.startswith(("~$", ".")) or re.match(r"^\d+\.\d+", low):
            continue
        if re.search(r"(?:^|[_\-\s])(?:pop|population|roster|qa[_\-\s]?map|recode|major[_\-\s]?to[_\-\s]?school|map[_\-\s]?curriculum)", low):
            continue
        if re.search(r"(?:^|[_\-\s])(?:hist(?:ory|orical)?|prior|prev(?:ious)?|past|trend|multi[_\-\s]?year|archived?)", low):
            candidates.append(item.name)
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        raise ValueError(
            f"HISTORY_FILE='auto' 在 data/ 下检测到多个疑似历史文件：{candidates}；"
            "请在 src/0.setup/0_4history.py 明确填写 HISTORY_FILE 文件名（或设 None 跳过）。"
        )
    return None


def run_prep_history(p):
    """由项目 src/4.add_pct/4.1_1prep_history.py 调用。p 为本次项目状态。"""
    hist_file = getattr(p, "HISTORY_FILE", None)
    if isinstance(hist_file, str) and hist_file.strip().lower() == "auto":
        hist_file = discover_auto_history_file(
            p.PROJECT,
            raw_file=getattr(p, "RAW_FILE", None),
            exclude_files=(
                getattr(p, "POP_FILE", None),
                getattr(p, "QA_MAP_FILE", None),
                getattr(p, "RECODE_MAP_FILE", None),
                getattr(p, "LOOKUP_FILE", None),
            ),
        )
        p.HISTORY_FILE = hist_file
        if hist_file:
            print(f" [自动发现历史表: {hist_file}]", end="", flush=True)
    if p.HISTORY_FILE:
        p.history = p.record(
            "4.0history.csv",
            prep_history(
                p.read(p.HISTORY_FILE),
                p.HISTORY_LAYOUT,
                current_year=getattr(p, "YEAR", None),
                recent_years=getattr(p, "HISTORY_RECENT_YEARS", None),
                exclude_years=getattr(p, "HISTORY_EXCLUDE_YEARS", ()),
            ),
        )
        p.record("4.1_1prep_qa_map.csv", p.history[["history_qa"]].drop_duplicates())
