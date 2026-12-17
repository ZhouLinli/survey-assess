from pathlib import Path
import re
import pandas as pd


def _infer_history_layout(columns) -> str:
    cols = {str(c).strip() for c in columns}
    if {"question", "answer", "group", "percent"}.issubset(cols):
        return "long"
    if {"item", "year", "prt"}.issubset(cols) or {"col", "year", "prt"}.issubset(cols):
        return "item"
    if any(re.fullmatch(r"[0-9]{4}", c) for c in cols) and ({"item", "col"} & cols):
        return "wide"
    return "unknown"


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
            raise ValueError("HISTORY_RECENT_YEARS must be a positive integer or None.")
        yr_num = pd.to_numeric(yr_str, errors="coerce")
        anchor = int(current_year) if current_year is not None else (int(yr_num.max()) if yr_num.notna().any() else None)
        if anchor is not None:
            min_yr = anchor - (k - 1)
            mask &= yr_num.isna() | ((yr_num >= min_yr) & (yr_num <= anchor))
    return out.loc[mask].reset_index(drop=True)


def _build_history_diag_df(rows: list[dict]) -> pd.DataFrame:
    from helperfunction import annotate_prep_impacts
    cols = ["check_item", "metric_value", "flag", "suggestion", "impact_if_ignored", "impact_if_fixed"]
    if not rows:
        return pd.DataFrame(columns=cols)
    return annotate_prep_impacts(
        pd.DataFrame(rows)
        .sort_values(["_sev", "check_item"], kind="stable")
        .drop(columns="_sev")
        .reset_index(drop=True),
        "4.1_1_0history_prep.xlsx",
    )


def diagnose_history_prep(
    history: pd.DataFrame,
    layout: str = "auto",
    current_year=None,
    recent_years=None,
    exclude_years=(),
    source_name: str = "",
) -> pd.DataFrame:
    """第 4.1_1 步前置诊断表：在 prep_history 执行前核查历史源表格式、重复行、百分比尺度与年份重叠，返回含 flag 与 step-by-step suggestion 的表。"""
    rows: list[dict] = []
    out = history.copy()
    out.columns = [str(c).strip() for c in out.columns]
    cols_set = set(out.columns)

    # 1) 表头唯一性检查
    if not out.columns.is_unique:
        dups = out.columns[out.columns.duplicated()].tolist()
        rows.append({
            "check_item": "history_headers",
            "metric_value": f"duplicate columns: {dups}",
            "flag": "ERROR: DUPLICATE_HISTORY_COLUMNS",
            "suggestion": (
                f"Step 1 [OPEN]: {source_name or 'HISTORY_FILE'}. Step 2 [EDIT]: Remove or rename duplicate headers {dups}. Step 3 [RERUN]: survey run --through 4."
            ),
            "_sev": 0,
        })
        return _build_history_diag_df(rows)

    # 2) Layout 自动识别与必需列校验
    eff_layout = _infer_history_layout(out.columns) if layout == "auto" else layout
    if eff_layout not in {"long", "item", "wide"}:
        rows.append({
            "check_item": "history_layout",
            "metric_value": f"layout={layout!r}, cols={list(out.columns)[:10]}",
            "flag": "ERROR: INVALID_HISTORY_LAYOUT",
            "suggestion": (
                "Step 1 [OPEN]: Verify HISTORY_FILE matches `long` (question, answer, group, percent), `item` (item/col, year, prt), or `wide` (item/col + 4-digit year columns). "
                "Step 2 [EDIT]: Remove extra blank header rows or update HISTORY_FILE / HISTORY_LAYOUT in src/0.setup/0_4history.py. Step 3 [RERUN]: survey run --through 4."
            ),
            "_sev": 0,
        })
        return _build_history_diag_df(rows)

    missing_req = []
    if eff_layout == "long":
        missing_req = [c for c in ("question", "answer", "group", "percent") if c not in cols_set]
    elif eff_layout == "item":
        if not ({"item", "col"} & cols_set):
            missing_req.append("item (or col)")
        missing_req.extend(c for c in ("year", "prt") if c not in cols_set)
    elif eff_layout == "wide":
        if not ({"item", "col"} & cols_set):
            missing_req.append("item (or col)")
        if not any(re.fullmatch(r"[0-9]{4}", c) for c in cols_set):
            missing_req.append("4-digit year columns (e.g. 2024, 2025)")

    if missing_req:
        rows.append({
            "check_item": "history_layout",
            "metric_value": f"layout={eff_layout!r}, missing={missing_req}",
            "flag": "ERROR: MISSING_HISTORY_COLUMNS",
            "suggestion": (
                f"Step 1 [OPEN]: {source_name or 'HISTORY_FILE'} (missing required columns: {missing_req}). "
                "Step 2 [EDIT]: Add missing columns or copy prior data/4.3merged.csv as data/history_2025.csv. Step 3 [RERUN]: survey run --through 4."
            ),
            "_sev": 0,
        })
        return _build_history_diag_df(rows)

    rows.append({
        "check_item": "history_layout",
        "metric_value": f"detected layout={eff_layout!r} ({len(out)} raw rows)",
        "flag": "OK",
        "suggestion": "",
        "_sev": 2,
    })

    # 3) 展开并检查重复 (year, history_qa)、非数字/越界百分比与本年年份冲突
    work = out.copy()
    if eff_layout in {"wide", "item"} and "item" not in work and "col" in work:
        work = work.rename(columns={"col": "item"})
    if eff_layout == "wide":
        years = [c for c in work if re.fullmatch(r"[0-9]{4}", str(c))]
        work = work.melt(id_vars="item", value_vars=years, var_name="year", value_name="prt")
        eff_layout = "item"
    if eff_layout == "item":
        work = work.rename(columns={"item": "history_qa", "year": "group", "prt": "percent"})
    else:
        work["history_qa"] = work.question.astype("string").str.strip() + " " + work.answer.astype("string").str.strip()

    work["history_qa"] = work["history_qa"].astype("string").str.strip()
    work = work.dropna(subset=["history_qa", "group", "percent"]).copy()
    raw_year = (
        work["group"]
        .astype(str)
        .str.replace(r"(?i)^year:\s*", "", regex=True)
        .str.strip()
        .str.replace(r"\.0$", "", regex=True)
    )
    work["group"] = "year:" + raw_year

    # 3a) 检查百分比合法性
    pct_s = work["percent"].astype("string").str.strip()
    is_pct_str = pct_s.str.endswith("%", na=False)
    pct_num = pd.to_numeric(pct_s.str.rstrip("%").str.strip(), errors="coerce")
    bad_non_num = work.loc[pct_num.isna(), ["group", "history_qa", "percent"]].head(3)
    if not bad_non_num.empty:
        samples = bad_non_num.apply(lambda r: f"[{r['group']}] {r['history_qa']}={r['percent']}", axis=1).tolist()
        rows.append({
            "check_item": "history_percent_format",
            "metric_value": f"{int(pct_num.isna().sum())} non-numeric percent rows (e.g. {samples})",
            "flag": "ERROR: NON_NUMERIC_HISTORY_PERCENT",
            "suggestion": (
                "Step 1 [OPEN]: Source history file (clear non-numeric markers like 'N/A', 'masked', '-' to blank). "
                "Step 2 [EDIT]: Format percentages as 0-1 decimals (0.56) or '56%' strings. Step 3 [RERUN]: survey run --through 4."
            ),
            "_sev": 0,
        })
    else:
        pct_norm = pct_num.where(~is_pct_str, pct_num / 100.0)
        is_num_q = (
            work["question_type"].astype("string").str.strip().str.casefold().isin({"num_sum", "num sum"})
            if "question_type" in work.columns
            else pd.Series(False, index=work.index)
        )
        out_of_range = (~is_num_q) & ~pct_norm.between(0, 1)
        if out_of_range.any():
            samples = (
                work.loc[out_of_range, ["group", "history_qa", "percent"]]
                .head(3)
                .apply(lambda r: f"[{r['group']}] {r['history_qa']}={r['percent']}", axis=1)
                .tolist()
            )
            rows.append({
                "check_item": "history_percent_format",
                "metric_value": f"{int(out_of_range.sum())} rows outside [0,1] (e.g. {samples})",
                "flag": "WARN: PERCENT_OUTSIDE_0_1",
                "suggestion": (
                    "Step 1 [OPEN]: Source history file to check whether values outside [0,1] are numeric means or bare percentages (e.g., 56). "
                    "Step 2 [EDIT]: If percentages, divide by 100 (0.56) or append '%'. Step 3 [RERUN]: survey run --through 4."
                ),
                "_sev": 1,
            })
        else:
            rows.append({
                "check_item": "history_percent_format",
                "metric_value": f"{len(work)} valid numeric rows",
                "flag": "OK",
                "suggestion": "",
                "_sev": 2,
            })

    # 3b) 检查源表重复 (year, history_qa)
    dup_mask = work.duplicated(["history_qa", "group"], keep=False)
    if dup_mask.any():
        dups = (
            work.loc[dup_mask, ["group", "history_qa"]]
            .drop_duplicates()
            .head(5)
            .apply(lambda r: f"[{r['group']}] {r['history_qa']}", axis=1)
            .tolist()
        )
        n_pairs = int(work.loc[dup_mask, ["group", "history_qa"]].drop_duplicates().shape[0])
        rows.append({
            "check_item": "history_source_uniqueness",
            "metric_value": f"{n_pairs} duplicate (year, history_qa) pairs (e.g. {dups})",
            "flag": "ERROR: DUPLICATE_HISTORY_SOURCE_ROWS",
            "suggestion": (
                "Step 1 [OPEN]: Source history file (must be an overall-by-year table such as prior data/4.3merged.csv, NOT demographic-expanded 4.4full_pct.xlsx / 7.1tableau.xlsx). "
                "Step 2 [EDIT]: Deduplicate or replace with overall summary file. Step 3 [RERUN]: survey run --through 4."
            ),
            "_sev": 0,
        })
    else:
        rows.append({
            "check_item": "history_source_uniqueness",
            "metric_value": f"{len(work)} unique (year, history_qa) rows",
            "flag": "OK",
            "suggestion": "",
            "_sev": 2,
        })

    # 3c) 检查年份筛选结果 & 是否混入本年 YEAR
    years_before = sorted(raw_year.dropna().unique().tolist())
    try:
        filtered = filter_history_years(
            work,
            current_year=current_year,
            recent_years=recent_years,
            exclude_years=exclude_years,
        )
    except ValueError as exc:
        rows.append({
            "check_item": "history_year_filter",
            "metric_value": str(exc),
            "flag": "ERROR: INVALID_YEAR_FILTER",
            "suggestion": "Step 1 [OPEN]: src/0.setup/0_4history.py. Step 2 [EDIT]: Set HISTORY_RECENT_YEARS to a positive integer (e.g., 5) or None. Step 3 [RERUN]: survey run --through 4.",
            "_sev": 0,
        })
        return _build_history_diag_df(rows)

    years_after = sorted(
        filtered["group"].astype(str).str.replace(r"(?i)^year:\s*", "", regex=True).str.strip().unique().tolist()
    )
    cur_yr_str = str(int(current_year)) if current_year is not None else ""
    if cur_yr_str and cur_yr_str in years_after:
        rows.append({
            "check_item": "history_year_overlap",
            "metric_value": f"current YEAR={cur_yr_str} also present in history years={years_after}",
            "flag": "WARN: CURRENT_YEAR_IN_HISTORY",
            "suggestion": (
                f"Step 1 [OPEN]: src/0.setup/0_0filepath.py (confirm YEAR is updated to current year). "
                f"Step 2 [EDIT]: Add HISTORY_EXCLUDE_YEARS = [{cur_yr_str}] in src/0.setup/0_4history.py or remove {cur_yr_str} rows from history file. Step 3 [RERUN]: survey run --through 4."
            ),
            "_sev": 1,
        })
    elif filtered.empty and not work.empty:
        rows.append({
            "check_item": "history_year_filter",
            "metric_value": f"0 rows kept (source years={years_before}, recent={recent_years}, exclude={list(exclude_years or ())})",
            "flag": "WARN: EMPTY_AFTER_YEAR_FILTER",
            "suggestion": "Step 1 [OPEN]: src/0.setup/0_4history.py. Step 2 [EDIT]: Increase HISTORY_RECENT_YEARS (or set None) / adjust HISTORY_EXCLUDE_YEARS. Step 3 [RERUN]: survey run --through 4.",
            "_sev": 1,
        })
    else:
        rows.append({
            "check_item": "history_year_filter",
            "metric_value": f"kept years={years_after} ({len(filtered)} rows)",
            "flag": "OK",
            "suggestion": "",
            "_sev": 2,
        })

    return _build_history_diag_df(rows)


def prep_history(history, layout="long", current_year=None, recent_years=None, exclude_years=()):
    """
    接收历史原表。支持四种 layout：long / item / wide / auto。
    支持 0–1 比例或 "56%" 百分比字符串，自动标准化为 0–1 比例；并校验源历史表自身无重复 (history_qa, group)。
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
            raise ValueError("Wide history file has no 4-digit year columns. Open data/4.1_1_0history_prep.xlsx to review `flag` and `suggestion`.")
        out = out.melt(id_vars="item", value_vars=years, var_name="year", value_name="prt")
        layout = "item"
    if layout == "item":
        out = out.rename(columns={"item": "history_qa", "year": "group", "prt": "percent"})
    elif layout == "long":
        out["history_qa"] = out.question.astype("string").str.strip() + " " + out.answer.astype("string").str.strip()
    else:
        raise ValueError(
            f"Unknown HISTORY_LAYOUT={layout!r} (expected 'long', 'item', 'wide', or 'auto'). Open data/4.1_1_0history_prep.xlsx."
        )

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
            f"Found {n_pairs} duplicate (year, history_qa) pair(s) — duplicate rows in the source history file (samples: {dups}). "
            "Open data/4.1_1_0history_prep.xlsx and confirm HISTORY_FILE is an overall-by-year summary (e.g., prior data/4.3merged.csv), not demographic-expanded 4.4/7.1 files."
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
    """当 HISTORY_FILE == 'auto' 时，在 data/ 下自动查找 history* / historical* / prior* / prev* / trend* 历史汇总表。"""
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
        if re.search(r"(?:^|[_\-\s])(?:pop|population|roster|qa[_\-\s]?map|map[_\-\s]?qa|history[_\-\s]?map|question[_\-\s]?map|fullmap|recode|major[_\-\s]?to[_\-\s]?school|map[_\-\s]?curriculum)", low):
            continue
        if re.search(r"(?:^|[_\-\s])(?:hist(?:ory|orical)?|prior|prev(?:ious)?|past|trend|multi[_\-\s]?year|archived?)", low):
            candidates.append(item.name)
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        raise ValueError(
            f"HISTORY_FILE='auto' found multiple candidate history files in data/: {candidates}. "
            "Open data/4.1_1_0history_prep.xlsx and set an explicit HISTORY_FILE filename (or None) in src/0.setup/0_4history.py."
        )
    return None


def run_prep_history(p):
    """由项目 src/4.add_pct/4.1_1prep_history.py 调用。p 为本次项目状态。
    无论成功或失败，均先保存前置诊断表 data/4.1_1_0history_prep.xlsx。
    """
    hist_file = getattr(p, "HISTORY_FILE", None)
    if isinstance(hist_file, str) and hist_file.strip().lower() == "auto":
        try:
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
        except ValueError as exc:
            err_df = _build_history_diag_df([{
                "check_item": "history_file_discovery",
                "metric_value": str(exc),
                "flag": "ERROR: MULTIPLE_AUTO_HISTORY_FILES",
                "suggestion": (
                    "Step 1 [OPEN]: Project data/ folder to identify the active history file. "
                    "Step 2 [EDIT]: src/0.setup/0_4history.py -> set HISTORY_FILE = 'history_2025.csv' (or None). Step 3 [RERUN]: survey run --through 4."
                ),
                "_sev": 0,
            }])
            p.record("4.1_1_0history_prep.xlsx", err_df)
            print(" [History auto-discovery conflict -> data/4.1_1_0history_prep.xlsx]", end="", flush=True)
            raise
        p.HISTORY_FILE = hist_file
        if hist_file:
            print(f" [Auto-detected history: {hist_file}]", end="", flush=True)
    if not p.HISTORY_FILE:
        if hasattr(p, "add_note") and hist_file is None:
            p.add_note(
                "4.1",
                "Prior-Year History Auto-Discovery",
                "HISTORY_FILE='auto' found no history*/prior*/prev* file in data/; skipped historical merge",
                edit_where="Drop history_2025.csv into data/ or set HISTORY_FILE in src/0.setup/0_4history.py",
            )
    if p.HISTORY_FILE:
        raw_hist = p.read(p.HISTORY_FILE)
        diag = diagnose_history_prep(
            raw_hist,
            layout=p.HISTORY_LAYOUT,
            current_year=getattr(p, "YEAR", None),
            recent_years=getattr(p, "HISTORY_RECENT_YEARS", 5),
            exclude_years=getattr(p, "HISTORY_EXCLUDE_YEARS", ()),
            source_name=str(p.HISTORY_FILE),
        )
        p.history_prep = p.record("4.1_1_0history_prep.xlsx", diag)
        n_err = int(diag["flag"].str.startswith("ERROR:").sum())
        if n_err:
            print(f" [Found {n_err} history source error(s) -> data/4.1_1_0history_prep.xlsx]", end="", flush=True)

        p.history = p.record(
            "4.0history.csv",
            prep_history(
                raw_hist,
                p.HISTORY_LAYOUT,
                current_year=getattr(p, "YEAR", None),
                recent_years=getattr(p, "HISTORY_RECENT_YEARS", 5),
                exclude_years=getattr(p, "HISTORY_EXCLUDE_YEARS", ()),
            ),
        )
        p.record("4.1_1prep_qa_map.csv", p.history[["history_qa"]].drop_duplicates())
        if hasattr(p, "add_note"):
            yrs = sorted(p.history["group"].astype(str).str.removeprefix("year:").unique().tolist())
            lay_row = diag.loc[diag["check_item"].eq("history_layout"), "metric_value"].tolist()
            lay_txt = lay_row[0] if lay_row else str(p.HISTORY_LAYOUT)
            p.add_note(
                "4.1",
                "Historical Data Load & Year Filter",
                f"File={p.HISTORY_FILE}; {lay_txt}; kept years={yrs}",
                review_file="data/4.1_1_0history_prep.xlsx",
                edit_where="src/0.setup/0_4history.py (HISTORY_FILE / HISTORY_LAYOUT / HISTORY_RECENT_YEARS / HISTORY_EXCLUDE_YEARS)",
                severity="warn" if diag["flag"].str.startswith(("ERROR:", "WARN:")).any() else "info",
            )
