"""第 1.1 步前置诊断表：审查 FIRST_QUESTION / KEEP / EXCLUDE / RENAME、自动 ppid 识别与自动元数据剔除。

在 1.1select_col.py 正式裁列之前写出 data/1.1_0select_col_prep.xlsx，帮助快速定位：
- 自动识别到的 ppid 列（匹配 PPID_VALUE_PATTERN，默认 ^P0000）及机构自定义改写提示
- 已自动剔除的平台稀疏元数据列（auto_dropped_metadata）与多余系统 ID 列（auto_dropped_redundant_id）
- 疑似仍可剔除的稀疏/元数据列（WARN: CANDIDATE_DROP_META，明确提示加进 0_1.1kept_col.py 的 EXCLUDE）
- FIRST_QUESTION / KEEP / EXCLUDE / RENAME 配置错误
"""
from collections import Counter
from difflib import get_close_matches
import re
import pandas as pd
from helperfunction import (
    AUTO_DROP_METADATA,
    AUTO_DROP_REDUNDANT_IDS,
    DEFAULT_DROP_COLS,
    PPID_VALUE_PATTERN,
    detect_ppid_column,
    find_auto_drop_columns,
)

_SUSPICIOUS_META_RE = re.compile(
    r"(timestamp|date|time|browser|device|os\b|url|link|token|collector|invite|custom\s*field|channel|geo|region|zip)",
    re.IGNORECASE,
)


def diagnose_select_columns(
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
    """逐列及逐配置项审查 1.1select_col 参数，返回含 flag 与 suggestion 的诊断表。"""
    raw_cols = [str(c).strip() for c in df.columns]
    raw_set = set(raw_cols)
    keep_list = list(keep or ())
    exclude_list = list(exclude or ())
    rename_map = dict(rename or {})

    rows = []

    # 1) 自动 ppid 识别检查
    auto_ppid = detect_ppid_column(df, id_col=id_col, pattern=ppid_pattern, rename=rename_map)
    if auto_ppid:
        if auto_ppid not in keep_list:
            keep_list.append(auto_ppid)
        rename_map[auto_ppid] = id_col
        rows.append({
            "check_scope": "auto:PPID",
            "raw_column": auto_ppid,
            "action": "auto_detected_ppid",
            "final_column": id_col,
            "flag": "OK (auto-detected ppid)",
            "suggestion": (
                f"已按默认正则 PPID_VALUE_PATTERN={ppid_pattern!r} 自动将该列识别并重命名为 {id_col!r}；"
                "若贵校主键格式不同，可在 src/0.setup/0_1.1kept_col.py 覆盖 PPID_VALUE_PATTERN 或直接填写 RENAME。"
            ),
            "_sev": 2,
        })

    # 2) 检查 FIRST_QUESTION
    matches = []
    if first:
        matches = [c for c in raw_cols if c.startswith(first)]
        if len(matches) == 0:
            near = get_close_matches(first, raw_cols, n=2, cutoff=0.4)
            hint = f"最接近的表头：{near}" if near else "请打开 output/0_raw_profile.csv 复制准确首题表头"
            rows.append({
                "check_scope": "config:FIRST_QUESTION",
                "raw_column": first,
                "action": "match_prefix",
                "final_column": "",
                "flag": "ERROR: FIRST_QUESTION_MATCHED_0",
                "suggestion": f"在 src/0.setup/0_1.1kept_col.py 修改 FIRST_QUESTION（或设为 None 保留全部列）。{hint}",
                "_sev": 0,
            })
        elif len(matches) > 1:
            rows.append({
                "check_scope": "config:FIRST_QUESTION",
                "raw_column": first,
                "action": "match_prefix",
                "final_column": "",
                "flag": f"ERROR: FIRST_QUESTION_MATCHED_{len(matches)}",
                "suggestion": f"前缀同时命中 {matches[:4]}；请在 0_1.1kept_col.py 填更长的唯一前缀。",
                "_sev": 0,
            })

    # 3) 检查 KEEP / EXCLUDE 中不存在的列名
    for k in keep_list:
        if k not in raw_set:
            near = get_close_matches(k, raw_cols, n=2, cutoff=0.4)
            rows.append({
                "check_scope": "config:KEEP",
                "raw_column": k,
                "action": "keep",
                "final_column": "",
                "flag": "ERROR: MISSING_KEEP_COL",
                "suggestion": f"原始表无此列；请核对 0_1.1kept_col.py 的 KEEP。相近列名：{near or '无'}",
                "_sev": 0,
            })
    for ex in exclude_list:
        if ex not in raw_set:
            near = get_close_matches(ex, raw_cols, n=2, cutoff=0.4)
            rows.append({
                "check_scope": "config:EXCLUDE",
                "raw_column": ex,
                "action": "exclude",
                "final_column": "",
                "flag": "ERROR: MISSING_EXCLUDE_COL",
                "suggestion": f"原始表无此列（drop 会报错）；请从 0_1.1kept_col.py 的 EXCLUDE 移除或改名。相近列名：{near or '无'}",
                "_sev": 0,
            })

    # 4) 模拟保留列、自动剔除列与最终列名
    if first and len(matches) == 1:
        start_idx = raw_cols.index(matches[0])
        selected = list(dict.fromkeys([*(k for k in keep_list if k in raw_set), *raw_cols[start_idx:]]))
    else:
        selected = list(raw_cols)

    has_id = bool(id_col and (id_col in raw_cols or id_col in rename_map.values()))
    df_clean = df.copy()
    df_clean.columns = raw_cols
    meta_drops, redundant_id_drops = find_auto_drop_columns(
        df_clean.loc[:, selected],
        keep=keep_list,
        exclude=exclude_list,
        rename=rename_map,
        protected=protected,
        id_col=id_col,
        auto_drop_metadata=auto_drop_metadata,
        default_drop_cols=default_drop_cols,
        auto_drop_redundant_ids=auto_drop_redundant_ids,
        has_id=has_id,
    )
    meta_drop_set = set(meta_drops)
    red_id_set = set(redundant_id_drops)
    all_drop_set = set(exclude_list) | meta_drop_set | red_id_set

    selected_after_drop = [c for c in selected if c not in all_drop_set]
    final_names = [rename_map.get(c, c) for c in selected_after_drop]
    final_counts = Counter(final_names)

    if id_col and id_col not in final_names:
        id_like = [c for c in raw_cols if any(tok in c.lower() for tok in ("id", "ppid", "email", "response"))]
        rows.append({
            "check_scope": "config:ID",
            "raw_column": id_col,
            "action": "require_id",
            "final_column": "",
            "flag": "WARN: ID_NOT_PRESENT_AFTER_1.1",
            "suggestion": (
                f"当前 0_0filepath.py 设置 ID={id_col!r}，但 1.1 后表中不含该列；"
                f"请在 0_1.1kept_col.py 的 KEEP + RENAME 映射主键（疑似 ID 列：{id_like[:4]}），或调整 PPID_VALUE_PATTERN。"
            ),
            "_sev": 1,
        })

    # 5) 逐列一览
    selected_set = set(selected_after_drop)
    for idx, col in enumerate(raw_cols, start=1):
        if col in set(exclude_list):
            action, final_col, flag, sugg, sev = "excluded_by_config", "", "OK", "", 2
        elif col in meta_drop_set:
            action = "auto_dropped_metadata"
            final_col = ""
            flag = "OK (auto-dropped metadata)"
            sugg = "已按 DEFAULT_DROP_COLS 自动剔除；如需保留请加入 0_1.1kept_col.py 的 KEEP（或设 AUTO_DROP_METADATA = False）。"
            sev = 2
        elif col in red_id_set:
            action = "auto_dropped_redundant_id"
            final_col = ""
            flag = "OK (auto-dropped redundant ID)"
            sugg = f"已存在主键 {id_col!r}，自动剔除多余的逐人唯一/姓名/邮箱/ID 列（如 First Name、Last Name、Email、Response ID）；如需保留请加入 0_1.1kept_col.py 的 KEEP。"
            sev = 2
        elif col not in selected_set:
            action, final_col, flag, sugg, sev = "dropped_before_first_q", "", "OK", "", 2
        else:
            final_col = rename_map.get(col, col)
            action = "auto_detected_ppid" if col == auto_ppid else ("renamed" if final_col != col else "kept")
            if final_counts[final_col] > 1:
                flag = f"ERROR: DUPLICATE_AFTER_RENAME ({final_counts[final_col]} cols -> {final_col!r})"
                sugg = f"在 src/0.setup/0_1.1kept_col.py 检查 RENAME，避免多列同时映射为 {final_col!r}。"
                sev = 0
            elif final_col != id_col and _SUSPICIOUS_META_RE.search(col):
                flag = "WARN: CANDIDATE_DROP_META"
                sugg = f"疑似平台元数据/辅助列；如确认无分析价值，请将 {col!r} 加入 src/0.setup/0_1.1kept_col.py 的 EXCLUDE = [...] 即可剔除。"
                sev = 1
            else:
                flag, sugg, sev = "OK", "", 2

        rows.append({
            "check_scope": f"col_{idx:03d}",
            "raw_column": col,
            "action": action,
            "final_column": final_col,
            "flag": flag,
            "suggestion": sugg,
            "_sev": sev,
        })

    from helperfunction import annotate_prep_impacts
    return annotate_prep_impacts(
        pd.DataFrame(rows).sort_values(["_sev", "check_scope"], kind="stable").drop(columns="_sev"),
        "1.1_0select_col_prep.xlsx",
    )


def run_select_col_prep(p):
    """由流水线在 1.1select_col.py 之前自动调用，导出 data/1.1_0select_col_prep.xlsx。"""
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
    diag = diagnose_select_columns(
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
    )
    p.record("1.1_0select_col_prep.xlsx", diag)
    n_err = int(diag["flag"].str.startswith("ERROR:").sum())
    if n_err:
        print(f" [发现 {n_err} 处裁列配置错误 -> 详见 data/1.1_0select_col_prep.xlsx]", end="", flush=True)

    if hasattr(p, "add_note"):
        auto_ppid_rows = diag.loc[diag["action"].eq("auto_detected_ppid"), "raw_column"].tolist()
        meta_drops = diag.loc[diag["action"].eq("auto_dropped_metadata"), "raw_column"].tolist()
        id_drops = diag.loc[diag["action"].eq("auto_dropped_redundant_id"), "raw_column"].tolist()
        parts = []
        if auto_ppid_rows:
            parts.append(f"自动识别主键 {auto_ppid_rows[0]!r} -> {p.ID!r}")
        if meta_drops:
            preview = ", ".join(meta_drops[:4]) + (f" 等{len(meta_drops)}列" if len(meta_drops) > 4 else "")
            parts.append(f"自动剔除平台元数据 {len(meta_drops)} 列 ({preview})")
        if id_drops:
            preview = ", ".join(id_drops[:4]) + (f" 等{len(id_drops)}列" if len(id_drops) > 4 else "")
            parts.append(f"自动剔除多余 ID/个资 {len(id_drops)} 列 ({preview})")
        if parts:
            p.add_note(
                "1.1",
                "裁列与主键识别",
                "；".join(parts),
                review_file="data/1.1_0select_col_prep.xlsx",
                edit_where="src/0.setup/0_1.1kept_col.py (RENAME / KEEP / EXCLUDE / PPID_VALUE_PATTERN)",
            )
