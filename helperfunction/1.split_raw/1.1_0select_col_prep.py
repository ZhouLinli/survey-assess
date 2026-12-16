"""第 1.1 步前置诊断表：审查 FIRST_QUESTION / KEEP / EXCLUDE / RENAME 与主键 ID 配置。

在 1.1select_col.py 正式裁列之前写出 data/1.1_0select_col_prep.xlsx，帮助快速定位：
- FIRST_QUESTION 匹配 0 列或多列（ERROR: FIRST_QUESTION_NOT_FOUND / AMBIGUOUS）
- KEEP / EXCLUDE 写错了列名（ERROR: MISSING_KEEP_COL / WARN: MISSING_EXCLUDE_COL）
- RENAME 导致重名列（ERROR: DUPLICATE_AFTER_RENAME）
- 裁列并改名后缺少 0_0filepath.py 指定的 ID 列（WARN: ID_NOT_FOUND_AFTER_SELECT）
"""
from collections import Counter
from difflib import get_close_matches
import pandas as pd


def diagnose_select_columns(df, first=None, keep=(), exclude=(), rename=None, id_col="ppid"):
    """逐列及逐配置项审查 1.1select_col 参数，返回含 flag 与 suggestion 的诊断表。"""
    raw_cols = [str(c).strip() for c in df.columns]
    raw_set = set(raw_cols)
    keep_list = list(keep or ())
    exclude_list = list(exclude or ())
    rename_map = dict(rename or {})

    rows = []

    # 1) 检查 FIRST_QUESTION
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

    # 2) 检查 KEEP / EXCLUDE 中不存在的列名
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

    # 3) 模拟保留列与改名后的列名冲突
    if first and len(matches) == 1:
        start_idx = raw_cols.index(matches[0])
        selected = list(dict.fromkeys([*(k for k in keep_list if k in raw_set), *raw_cols[start_idx:]]))
    else:
        selected = list(raw_cols)
    selected_after_ex = [c for c in selected if c not in set(exclude_list)]
    final_names = [rename_map.get(c, c) for c in selected_after_ex]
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
                f"请在 0_1.1kept_col.py 的 KEEP + RENAME 映射主键（疑似 ID 列：{id_like[:4]}），或在 1.4 COLUMN_RENAME 映射。"
            ),
            "_sev": 1,
        })

    # 4) 逐列一览
    selected_set = set(selected_after_ex)
    for idx, col in enumerate(raw_cols, start=1):
        if col in set(exclude_list):
            action, final_col, flag, sugg, sev = "excluded", "", "OK", "", 2
        elif col not in selected_set:
            action, final_col, flag, sugg, sev = "dropped_before_first_q", "", "OK", "", 2
        else:
            final_col = rename_map.get(col, col)
            action = "renamed" if final_col != col else "kept"
            if final_counts[final_col] > 1:
                flag = f"ERROR: DUPLICATE_AFTER_RENAME ({final_counts[final_col]} cols -> {final_col!r})"
                sugg = f"在 src/0.setup/0_1.1kept_col.py 检查 RENAME，避免多列同时映射为 {final_col!r}。"
                sev = 0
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

    return pd.DataFrame(rows).sort_values(["_sev", "check_scope"], kind="stable").drop(columns="_sev")


def run_select_col_prep(p):
    """由流水线在 1.1select_col.py 之前自动调用，导出 data/1.1_0select_col_prep.xlsx。"""
    diag = diagnose_select_columns(p.df, p.FIRST_QUESTION, p.KEEP, p.EXCLUDE, p.RENAME, p.ID)
    p.record("1.1_0select_col_prep.xlsx", diag)
    n_err = int(diag["flag"].str.startswith("ERROR:").sum())
    if n_err:
        print(f" [发现 {n_err} 处裁列配置错误 -> 详见 data/1.1_0select_col_prep.xlsx]", end="", flush=True)
