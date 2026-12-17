"""第 2.1_2 步前置诊断表：名册合并前检查主键匹配率、重复键、键格式/前导零差异与字段重名冲突。

仅当配置了 POP_FILE 时运行，导出 data/2.1_2_0merge_gp_prep.xlsx，快速发现：
- 名册列与问卷列重名（ERROR: COLUMN_OVERLAP）
- 名册主键重复（ERROR: DUPLICATE_ROSTER_KEY，many_to_one 合并会报错）
- 问卷缺少 SURVEY_KEY 或名册缺少 POP_KEY（ERROR: MISSING_SURVEY_KEY / ERROR: MISSING_POP_KEY）
- POP_COLUMNS 为空（WARN: EMPTY_POP_COLUMNS）
- 非邮箱主键（如 ppid）误开 EMAIL_KEY=True（WARN: EMAIL_KEY_ON_NON_EMAIL）
- 问卷与名册存在纯数字前导零长度不一致（WARN: LEADING_ZERO_MISMATCH）
- 匹配率偏低或存在未匹配答卷（WARN: LOW_MATCH_RATE / WARN: PARTIAL_UNMATCHED）
"""
import re
import numpy as np
import pandas as pd
from helperfunction import email_keys

_TRAILING_ZERO_RE = re.compile(r"^\d+\.0+$")
_DIGITS_ONLY_RE = re.compile(r"^\d+$")
_NON_EMAIL_KEY_NAMES = {"ppid", "id", "student_id", "studentid", "banner_id", "emplid"}


def _count_cleaned_format_keys(series):
    """统计被自动清理了 Excel 浮点尾随 .0 或两端空白的非空键条数。"""
    cleaned = 0
    for val in series:
        if pd.isna(val):
            continue
        if isinstance(val, (float, np.floating)):
            cleaned += 1
            continue
        if isinstance(val, str):
            stripped = val.strip()
            if not stripped:
                continue
            if stripped != val or _TRAILING_ZERO_RE.match(stripped):
                cleaned += 1
    return cleaned


def _detect_leading_zero_mismatches(unmatched_left, roster_keys):
    """检测未匹配问卷纯数字键是否在去除前导零后能命中名册键。"""
    r_by_stripped = {}
    for rk in roster_keys:
        if _DIGITS_ONLY_RE.match(rk):
            r_by_stripped.setdefault(rk.lstrip("0") or "0", rk)
    pairs = []
    seen = set()
    for lk in unmatched_left:
        if not _DIGITS_ONLY_RE.match(lk):
            continue
        core = lk.lstrip("0") or "0"
        rk = r_by_stripped.get(core)
        if rk is not None and rk != lk and (lk, rk) not in seen:
            seen.add((lk, rk))
            pairs.append(f"{lk!r} vs roster {rk!r}")
    return pairs


def diagnose_merge_gp(df, roster, left_key, right_key, local_part=False):
    """在 merge_gp 之前检查键列、重复名册键、键格式/前导零、列重名与匹配率，返回含 flag 与 suggestion 的诊断表。"""
    rows = []

    if left_key not in df.columns:
        rows.append({
            "check_item": "survey_key_exists",
            "metric_value": left_key,
            "flag": "ERROR: MISSING_SURVEY_KEY",
            "suggestion": f"问卷中找不到 SURVEY_KEY={left_key!r}；请在 src/0.setup/0_2population.py 核对 SURVEY_KEY（参照 data/1.5clear_q.csv）。",
            "_sev": 0,
        })
    if right_key not in roster.columns:
        rows.append({
            "check_item": "pop_key_exists",
            "metric_value": right_key,
            "flag": "ERROR: MISSING_POP_KEY",
            "suggestion": f"名册中找不到 POP_KEY={right_key!r}；请在 src/0.setup/0_2population.py 核对 POP_KEY 与 POP_RENAME。",
            "_sev": 0,
        })

    if not rows:
        # 1) POP_COLUMNS 是否为空检查
        right_cols = [c for c in roster.columns if c != right_key]
        if not right_cols:
            rows.append({
                "check_item": "pop_columns_check",
                "metric_value": "0 analysis columns",
                "flag": "WARN: EMPTY_POP_COLUMNS",
                "suggestion": "名册仅含主键列、未配置 POP_COLUMNS，合并不会新增任何分组字段；请在 src/0.setup/0_2population.py 填写 POP_COLUMNS。",
                "_sev": 1,
            })

        # 2) 非邮箱键（如 ppid）误开 EMAIL_KEY 提示
        left_low = str(left_key).strip().lower()
        right_low = str(right_key).strip().lower()
        looks_non_email = (
            "ppid" in left_low
            or "ppid" in right_low
            or left_low in _NON_EMAIL_KEY_NAMES
            or right_low in _NON_EMAIL_KEY_NAMES
        )
        if local_part and looks_non_email:
            has_at = (
                df[left_key].dropna().astype(str).str.contains("@", regex=False).any()
                or roster[right_key].dropna().astype(str).str.contains("@", regex=False).any()
            )
            if not has_at:
                rows.append({
                    "check_item": "email_key_sanity",
                    "metric_value": f"SURVEY_KEY={left_key}, POP_KEY={right_key}, EMAIL_KEY=True",
                    "flag": "WARN: EMAIL_KEY_ON_NON_EMAIL",
                    "suggestion": "按 ppid / ID 合并时无需截取 @ 前缀，建议在 src/0.setup/0_2population.py 设置 EMAIL_KEY = False。",
                    "_sev": 1,
                })

        # 3) 列名重名检查
        overlap = sorted(set(df.columns).intersection(right_cols))
        if overlap:
            rows.append({
                "check_item": "column_overlap",
                "metric_value": ", ".join(overlap),
                "flag": "ERROR: COLUMN_OVERLAP",
                "suggestion": f"名册字段 {overlap} 与问卷列重名；请在 src/0.setup/0_2population.py 的 POP_RENAME 中改名并同步更新 POP_COLUMNS。",
                "_sev": 0,
            })
        else:
            rows.append({
                "check_item": "column_overlap",
                "metric_value": "0 overlapping columns",
                "flag": "OK",
                "suggestion": "",
                "_sev": 2,
            })

        # 4) 名册主键重复检查
        l_keys = email_keys(df[left_key], local_part)
        r_keys = email_keys(roster[right_key], local_part)
        r_nonnull = r_keys.dropna()
        dup_mask = r_nonnull.duplicated(keep=False)
        dup_n = int(r_nonnull.duplicated().sum())
        if dup_n > 0:
            sample_dups = r_nonnull[dup_mask].unique()[:5].tolist()
            rows.append({
                "check_item": "roster_key_uniqueness",
                "metric_value": f"{dup_n} duplicate roster keys (e.g. {sample_dups})",
                "flag": "ERROR: DUPLICATE_ROSTER_KEY",
                "suggestion": "名册存在重复键会导致 many_to_one 合并报错；请去重名册或在 0_2population.py 改用唯一主键（或关闭 EMAIL_KEY）。",
                "_sev": 0,
            })
        else:
            rows.append({
                "check_item": "roster_key_uniqueness",
                "metric_value": f"{len(r_nonnull)} unique non-null roster keys",
                "flag": "OK",
                "suggestion": "",
                "_sev": 2,
            })

        # 5) 匹配率、缺失键与键格式/前导零诊断
        total_resp = len(l_keys)
        null_left = int(l_keys.isna().sum())
        r_set = set(r_nonnull.unique())
        matched_n = int(l_keys.isin(r_set).sum())
        match_rate = matched_n / total_resp if total_resp else 0.0
        l_nonnull = l_keys.dropna()
        unmatched_nonnull = l_nonnull[~l_nonnull.isin(r_set)].unique().tolist()
        unmatched_samples = unmatched_nonnull[:5]

        cleaned_left = _count_cleaned_format_keys(df[left_key])
        cleaned_right = _count_cleaned_format_keys(roster[right_key])
        lz_pairs = _detect_leading_zero_mismatches(unmatched_nonnull, r_set)
        if lz_pairs:
            rows.append({
                "check_item": "key_format_normalization",
                "metric_value": (
                    f"leading-zero mismatches={len(lz_pairs)} (e.g. {', '.join(lz_pairs[:3])}); "
                    f"auto-cleaned float/space keys: survey={cleaned_left}, roster={cleaned_right}"
                ),
                "flag": "WARN: LEADING_ZERO_MISMATCH",
                "suggestion": (
                    "检测到问卷与名册的纯数字键前导零位数不一致（例如一侧被 Excel 保存为数值丢掉了前导零）；"
                    "请统一两侧 ppid 位数（如用文本格式导出或在导出前 zfill 补零），以免漏匹配。"
                ),
                "_sev": 1,
            })
        else:
            rows.append({
                "check_item": "key_format_normalization",
                "metric_value": f"auto-cleaned float/space keys: survey={cleaned_left}, roster={cleaned_right}; leading-zero mismatches=0",
                "flag": "OK",
                "suggestion": "",
                "_sev": 2,
            })

        if total_resp > 0 and match_rate < 0.70:
            rows.append({
                "check_item": "survey_roster_match_rate",
                "metric_value": f"{matched_n}/{total_resp} ({match_rate:.1%}), null_survey_keys={null_left}",
                "flag": "WARN: LOW_MATCH_RATE (<70%)",
                "suggestion": (
                    f"匹配率偏低（未匹配样例：{unmatched_samples}）；请检查 EMAIL_KEY={local_part} 开关、"
                    "前导零/域名差异或 0_2population.py 的 SURVEY_KEY / POP_KEY 是否对应。"
                ),
                "_sev": 1,
            })
        elif matched_n < total_resp:
            rows.append({
                "check_item": "survey_roster_match_rate",
                "metric_value": f"{matched_n}/{total_resp} ({match_rate:.1%}), unmatched={total_resp - matched_n}",
                "flag": "WARN: PARTIAL_UNMATCHED",
                "suggestion": f"有 {total_resp - matched_n} 行未匹配名册（含空键 {null_left} 行；样例：{unmatched_samples}），左连接将保留为缺失。",
                "_sev": 1,
            })
        else:
            rows.append({
                "check_item": "survey_roster_match_rate",
                "metric_value": f"{matched_n}/{total_resp} (100.0%)",
                "flag": "OK",
                "suggestion": "",
                "_sev": 2,
            })

    from helperfunction import annotate_prep_impacts
    return annotate_prep_impacts(
        pd.DataFrame(rows).sort_values(["_sev", "check_item"], kind="stable").drop(columns="_sev"),
        "2.1_2_0merge_gp_prep.xlsx",
    )


def run_merge_gp_prep(p):
    """由流水线在 2.1_2merge_gp.py 之前自动调用（仅当设置 POP_FILE 时）。"""
    if p.POP_FILE:
        diag = diagnose_merge_gp(p.df, p.pop, p.SURVEY_KEY, p.POP_KEY, p.EMAIL_KEY)
        p.record("2.1_2_0merge_gp_prep.xlsx", diag)
        n_err = int(diag["flag"].str.startswith("ERROR:").sum())
        n_warn = int(diag["flag"].str.startswith("WARN:").sum())
        if n_err:
            print(f" [发现 {n_err} 处名册合并冲突 -> 详见 data/2.1_2_0merge_gp_prep.xlsx]", end="", flush=True)
        if hasattr(p, "add_note"):
            rate_row = diag.loc[diag["check_item"].eq("survey_roster_match_rate")]
            fmt_row = diag.loc[diag["check_item"].eq("key_format_normalization")]
            parts = []
            if not rate_row.empty:
                parts.append(f"匹配率 {rate_row.iloc[0]['metric_value']} ({rate_row.iloc[0]['flag']})")
            if not fmt_row.empty:
                parts.append(str(fmt_row.iloc[0]["metric_value"]))
            p.add_note(
                "2.1",
                "名册主键合并质量",
                "；".join(parts) if parts else "名册合并检查完成",
                review_file="data/2.1_2_0merge_gp_prep.xlsx",
                edit_where="src/0.setup/0_2population.py (POP_KEY / SURVEY_KEY / EMAIL_KEY / POP_RENAME)",
                severity="warn" if (n_err or n_warn) else "info",
            )
