"""第 3 步前置诊断表：在 3.0_1SETUP_Q 与 3.0_3dedupppid 之前核查 MULTI / NUMERIC / ID 配置。

写出 data/3.0_0setup_prep.xlsx，含 flag 与带模糊匹配的 suggestion，一眼排查：
- MULTI / NUMERIC 列名与 1.5 清理后的表头不一致（自动模糊推荐最相近的真实列名）
- MULTI 内部重复或与 NUMERIC 冲突
- 缺少主键 ID 列，或 ID 列存在空值（报错原因）
- 同一 ID 存在重复提交（提示去重条数与 DEDUP_KEEP 策略）
"""
from collections import Counter
from difflib import get_close_matches
import pandas as pd


def diagnose_step3_setup(df, id_col, skip, multi, numeric, dedup_keep="last"):
    """核查第 3 步配置完整性，返回含 flag 与 suggestion 的诊断表。"""
    cols = list(df.columns)
    skip_set = set(skip or ())
    groups = [c for c in cols if c.startswith("demo_") and c != id_col and c not in skip_set]
    questions = [c for c in cols if c not in {*skip_set, *groups, id_col}]
    q_set = set(questions)

    rows = []

    # 1) 检查 ID 列与空值、重复值
    if id_col not in df.columns:
        near = get_close_matches(str(id_col), cols, n=3, cutoff=0.35)
        rows.append({
            "check_scope": "config:ID",
            "configured_item": str(id_col),
            "role": "id",
            "flag": "ERROR: MISSING_ID_COL",
            "suggestion": (
                f"当前表缺少 ID={id_col!r}；请在 0_1.1kept_col.py 的 RENAME/KEEP 映射主键，"
                f"或在 0_0filepath.py 更改 ID（相近列：{near or cols[:3]}）。"
            ),
            "_sev": 0,
        })
    else:
        id_s = df[id_col].astype("string").str.strip()
        null_n = int((df[id_col].isna() | id_s.eq("")).sum())
        dup_n = int(id_s[id_s.notna() & id_s.ne("")].duplicated().sum())
        if null_n > 0:
            rows.append({
                "check_scope": "config:ID",
                "configured_item": str(id_col),
                "role": "id",
                "flag": f"ERROR: NULL_ID_ROWS ({null_n} rows)",
                "suggestion": (
                    f"{id_col!r} 有 {null_n} 行空值，3.0_3dedupppid 将报错中断；"
                    "请检查 data/1.1raw_selectcol.csv 是否含空白测试行或多余表头行，清理原始表或调高 MIN_ROW_VALUES。"
                ),
                "_sev": 0,
            })
        elif dup_n > 0:
            rows.append({
                "check_scope": "config:ID",
                "configured_item": str(id_col),
                "role": "id",
                "flag": f"WARN: DUPLICATE_ID_ROWS ({dup_n} dup rows)",
                "suggestion": f"3.0_3dedupppid 将按 DEDUP_KEEP={dedup_keep!r} 自动去重 {dup_n} 行（保留 {len(df) - dup_n} 人）。",
                "_sev": 1,
            })
        else:
            rows.append({
                "check_scope": "config:ID",
                "configured_item": str(id_col),
                "role": "id",
                "flag": "OK",
                "suggestion": f"共 {len(df)} 行唯一受访者编号。",
                "_sev": 2,
            })

    # 2) 检查 MULTI 配置
    multi = multi or {}
    all_opts = [c for sub in multi.values() for c in sub]
    opt_counts = Counter(all_opts)
    num_set = set(numeric or ())

    for q_name, opt_cols in multi.items():
        if not opt_cols:
            rows.append({
                "check_scope": f"MULTI:{q_name}",
                "configured_item": "",
                "role": "multi",
                "flag": "ERROR: EMPTY_MULTI_LIST",
                "suggestion": f"src/0.setup/0_3.0setup_questions.py 中 MULTI[{q_name!r}] 不能为空列表。",
                "_sev": 0,
            })
            continue
        for c in opt_cols:
            if c not in q_set:
                near = get_close_matches(str(c), questions, n=2, cutoff=0.45)
                reason = "被列在 SKIP_QUESTIONS/PROTECTED/demo_" if c in df.columns else "列名与 1.5 清理后表头不一致"
                hint = f"最接近的 1.5 清理后列名：{near}" if near else "请核对 data/1.5clear_q.csv 表头"
                rows.append({
                    "check_scope": f"MULTI:{q_name}",
                    "configured_item": str(c),
                    "role": "multi",
                    "flag": "ERROR: MISSING_MULTI_COL",
                    "suggestion": f"{reason}；请更新 0_3.0setup_questions.py 中 MULTI[{q_name!r}]。{hint}",
                    "_sev": 0,
                })
            elif opt_counts[c] > 1:
                rows.append({
                    "check_scope": f"MULTI:{q_name}",
                    "configured_item": str(c),
                    "role": "multi",
                    "flag": "ERROR: DUPLICATE_MULTI_OPTION",
                    "suggestion": f"选项列 {c!r} 在 MULTI 中重复出现 {opt_counts[c]} 次，请只保留在一组中。",
                    "_sev": 0,
                })
            elif c in num_set:
                rows.append({
                    "check_scope": f"MULTI:{q_name}",
                    "configured_item": str(c),
                    "role": "multi",
                    "flag": "ERROR: OVERLAP_MULTI_NUMERIC",
                    "suggestion": f"{c!r} 同时出现在 MULTI 与 NUMERIC 中，请从其中一处移除。",
                    "_sev": 0,
                })
            else:
                rows.append({
                    "check_scope": f"MULTI:{q_name}",
                    "configured_item": str(c),
                    "role": "multi",
                    "flag": "OK",
                    "suggestion": "",
                    "_sev": 2,
                })

    # 3) 检查 NUMERIC 配置
    for c in (numeric or ()):
        if c not in q_set:
            near = get_close_matches(str(c), questions, n=2, cutoff=0.45)
            hint = f"最接近的 1.5 清理后列名：{near}" if near else "请核对 data/1.5clear_q.csv 表头"
            rows.append({
                "check_scope": "config:NUMERIC",
                "configured_item": str(c),
                "role": "numeric",
                "flag": "ERROR: MISSING_NUMERIC_COL",
                "suggestion": f"1.5 清理后表中找不到数值列 {c!r}；请更新 0_3.0setup_questions.py 的 NUMERIC。{hint}",
                "_sev": 0,
            })
        else:
            # 顺手检查是否含非法非数值文字，防止 3.2_5num_sum 崩溃
            nonnull = df[c].dropna().astype(str).str.strip()
            nonnull = nonnull[nonnull != ""]
            bad_vals = nonnull[pd.to_numeric(nonnull, errors="coerce").isna()].unique()[:4].tolist()
            if bad_vals:
                rows.append({
                    "check_scope": "config:NUMERIC",
                    "configured_item": str(c),
                    "role": "numeric",
                    "flag": "ERROR: NON_NUMERIC_VALUES",
                    "suggestion": f"数值列 {c!r} 含非数字文本 {bad_vals}；请在 0_1.3recode_options.py 的 RECODE_BY_QUESTION 清理，或移出 NUMERIC。",
                    "_sev": 0,
                })
            else:
                rows.append({
                    "check_scope": "config:NUMERIC",
                    "configured_item": str(c),
                    "role": "numeric",
                    "flag": "OK",
                    "suggestion": "",
                    "_sev": 2,
                })

    # 4) 附带当前可分析问题总览计数
    rows.append({
        "check_scope": "summary",
        "configured_item": f"single={len([c for c in questions if c not in {*num_set, *all_opts}])}, multi_groups={len(multi)}, numeric={len(num_set)}, demo_groups={len(groups)}",
        "role": "overview",
        "flag": "OK",
        "suggestion": "",
        "_sev": 2,
    })

    from helperfunction import annotate_prep_impacts
    return annotate_prep_impacts(
        pd.DataFrame(rows).sort_values(["_sev", "check_scope", "configured_item"], kind="stable").drop(columns="_sev"),
        "3.0_0setup_prep.xlsx",
    )


def run_step3_setup_prep(p):
    """由流水线在 3.0_1SETUP_Q.py 之前自动调用，导出 data/3.0_0setup_prep.xlsx。"""
    skip = [*p.SKIP_QUESTIONS, *p.PROTECTED, p.SURVEY_KEY]
    diag = diagnose_step3_setup(p.df, p.ID, skip, p.MULTI, p.NUMERIC, p.DEDUP_KEEP)
    p.record("3.0_0setup_prep.xlsx", diag)
    n_err = int(diag["flag"].str.startswith("ERROR:").sum())
    if n_err:
        print(f" [发现 {n_err} 处第 3 步配置错误 -> 详见 data/3.0_0setup_prep.xlsx]", end="", flush=True)
