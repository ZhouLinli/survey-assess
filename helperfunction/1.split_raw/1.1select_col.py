import re
import pandas as pd
from helperfunction import (
    AUTO_DROP_METADATA,
    AUTO_DROP_REDUNDANT_IDS,
    DEFAULT_DROP_COLS,
    PPID_VALUE_PATTERN,
)

_REDUNDANT_ID_NAME_RE = re.compile(
    r"^(response\s*id|respondent\s*id|contact\s*id|external\s*id|session\s*id|"
    r"record\s*id|submission\s*id|entry\s*id|user\s*id|unique\s*id|"
    r"e-?mail|student\s*e-?mail|institution\s*e-?mail|work\s*e-?mail|email\s*address|"
    r"first\s*name|last\s*name|full\s*name|preferred\s*name|middle\s*name|student\s*name)$",
    re.IGNORECASE,
)


def detect_ppid_column(df, id_col="ppid", pattern=PPID_VALUE_PATTERN, rename=None):
    """若表中尚无 id_col 且 RENAME 未映射到 id_col，按值正则（默认 ^P0000）自动识别 ppid 列。"""
    if not id_col or not pattern:
        return None
    cols = [str(c).strip() for c in df.columns]
    rename_map = dict(rename or {})
    if id_col in cols or id_col in rename_map.values():
        return None
    regex = re.compile(pattern)
    for orig_col, clean_col in zip(df.columns, cols):
        s = df[orig_col].dropna().astype(str).str.strip()
        s = s[s != ""]
        if len(s) < 2:
            continue
        if s.map(lambda v: bool(regex.match(v))).mean() >= 0.80:
            return clean_col
    return None


def _looks_high_cardinality_unique(series: pd.Series) -> bool:
    """判断一列是否属于高基数“每行唯一 / 几乎唯一”的标识符或姓名/邮箱/编码列（非长文本开放题与非连续数值题）。"""
    s = series.dropna().astype(str).str.strip()
    s = s[s != ""]
    n = len(s)
    if n < 5:
        return False
    if float(s.str.len().mean()) > 40.0:
        return False
    if pd.to_numeric(s, errors="coerce").notna().mean() >= 0.90:
        return False
    uniq_ratio = float(s.nunique()) / float(n)
    return s.nunique() == n or (n >= 15 and uniq_ratio >= 0.85)


def find_auto_drop_columns(
    df,
    keep=(),
    exclude=(),
    rename=None,
    protected=(),
    id_col="ppid",
    auto_drop_metadata=AUTO_DROP_METADATA,
    default_drop_cols=DEFAULT_DROP_COLS,
    auto_drop_redundant_ids=AUTO_DROP_REDUNDANT_IDS,
    has_id=False,
):
    """识别应自动剔除的平台无价值元数据列，以及在已有 ppid 后其余多余的逐人唯一/姓名/邮箱/ID 列。"""
    cols = [str(c).strip() for c in df.columns]
    rename_map = dict(rename or {})
    protected_lower = {
        str(c).strip().lower()
        for c in (id_col, *(keep or ()), *(protected or ()), *rename_map.keys(), *rename_map.values())
        if c
    }
    exclude_set = set(exclude or ())
    drop_lookup = {str(c).strip().lower() for c in (default_drop_cols or ())}

    meta_drops = []
    redundant_id_drops = []

    for orig_col, clean_col in zip(df.columns, cols):
        clow = clean_col.lower()
        if clean_col in exclude_set or clow in protected_lower:
            continue
        if auto_drop_metadata and clow in drop_lookup:
            meta_drops.append(clean_col)
            continue
        if auto_drop_redundant_ids and has_id:
            if _REDUNDANT_ID_NAME_RE.match(clean_col):
                redundant_id_drops.append(clean_col)
                continue
            if _looks_high_cardinality_unique(df[orig_col]):
                redundant_id_drops.append(clean_col)
    return meta_drops, redundant_id_drops


def select_col(
    df,
    first=None,
    keep=(),
    exclude=(),
    rename=None,
    id_col="ppid",
    ppid_pattern=PPID_VALUE_PATTERN,
    auto_drop_metadata=AUTO_DROP_METADATA,
    default_drop_cols=DEFAULT_DROP_COLS,
    auto_drop_redundant_ids=AUTO_DROP_REDUNDANT_IDS,
    protected=(),
):
    """
    输入原始表、第一题前缀、额外保留/排除列与重命名表。
    1. 自动识别匹配 PPID_VALUE_PATTERN（默认 P0000 开头）的列为 ppid；
    2. 自动剔除常见平台稀疏元数据列（Time Started、IP Address、Country、Is Manager、Job Title、Source 等）；
    3. 一旦确认存在 ppid，自动剔除其余多余的逐人唯一/姓名/邮箱/ID 列（如 First Name、Last Name、Email、Response ID）。
    """
    df = df.copy()
    df.columns = df.columns.astype(str).str.strip()
    cols = list(df)
    keep_list = list(keep or ())
    rename_map = dict(rename or {})

    auto_ppid = detect_ppid_column(df, id_col=id_col, pattern=ppid_pattern, rename=rename_map)
    if auto_ppid:
        if auto_ppid not in keep_list:
            keep_list.append(auto_ppid)
        rename_map[auto_ppid] = id_col

    has_id = bool(id_col and (id_col in cols or id_col in rename_map.values()))

    if first:
        matches = [i for i, col in enumerate(cols) if col.startswith(first)]
        if len(matches) != 1:
            raise ValueError(
                f"FIRST_QUESTION matched {len(matches)} column(s): {first!r}. "
                "Open data/1.1_0select_col_prep.xlsx to review `flag` and `suggestion`."
            )
        cols = list(dict.fromkeys([*keep_list, *cols[matches[0]:]]))

    meta_drops, redundant_id_drops = find_auto_drop_columns(
        df.loc[:, cols],
        keep=keep_list,
        exclude=exclude,
        rename=rename_map,
        protected=protected,
        id_col=id_col,
        auto_drop_metadata=auto_drop_metadata,
        default_drop_cols=default_drop_cols,
        auto_drop_redundant_ids=auto_drop_redundant_ids,
        has_id=has_id,
    )
    all_drops = [c for c in dict.fromkeys([*(exclude or ()), *meta_drops, *redundant_id_drops]) if c in cols]
    out = df.loc[:, cols].drop(columns=all_drops).rename(columns=rename_map)
    if not out.columns.is_unique:
        raise ValueError(
            "Step 1.1 produced duplicate column names. Open data/1.1_0select_col_prep.xlsx to review `flag` and `suggestion` and fix RENAME."
        )
    return out


def run_select_col(p):
    """由项目 src/1.split_raw/1.1select_col.py 调用。p 为本次项目状态。"""
    extra_prot = list(getattr(p, "PROTECTED", ()))
    pop_f = getattr(p, "POP_FILE", None)
    if isinstance(pop_f, str) and pop_f.strip().lower() == "auto":
        from helperfunction import discover_auto_pop_file
        try:
            pop_f = discover_auto_pop_file(p.PROJECT, raw_file=getattr(p, "RAW_FILE", None))
        except ValueError:
            pop_f = "auto"
    if pop_f and getattr(p, "SURVEY_KEY", None):
        extra_prot.append(p.SURVEY_KEY)
    p.df = p.record(
        "1.1raw_selectcol.csv",
        select_col(
            p.df,
            p.FIRST_QUESTION,
            p.KEEP,
            p.EXCLUDE,
            p.RENAME,
            id_col=p.ID,
            ppid_pattern=getattr(p, "PPID_VALUE_PATTERN", PPID_VALUE_PATTERN),
            auto_drop_metadata=getattr(p, "AUTO_DROP_METADATA", AUTO_DROP_METADATA),
            default_drop_cols=getattr(p, "DEFAULT_DROP_COLS", DEFAULT_DROP_COLS),
            auto_drop_redundant_ids=getattr(p, "AUTO_DROP_REDUNDANT_IDS", AUTO_DROP_REDUNDANT_IDS),
            protected=extra_prot,
        ),
    )
