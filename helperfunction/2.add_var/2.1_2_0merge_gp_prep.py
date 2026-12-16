"""第 2.1_2 步前置诊断表：名册合并前检查主键匹配率、重复键与字段重名冲突。

仅当配置了 POP_FILE 时运行，导出 data/2.1_2_0merge_gp_prep.xlsx，快速发现：
- 名册列与问卷列重名（ERROR: COLUMN_OVERLAP）
- 名册主键重复（ERROR: DUPLICATE_ROSTER_KEY，many_to_one 合并会报错）
- 问卷缺少 SURVEY_KEY 或名册缺少 POP_KEY（ERROR: MISSING_MERGE_KEY）
- 匹配率偏低或存在未匹配答卷（WARN: LOW_MATCH_RATE / WARN: UNMATCHED_SURVEY_KEYS）
"""
import pandas as pd
from helperfunction import email_keys


def diagnose_merge_gp(df, roster, left_key, right_key, local_part=False):
    """在 merge_gp 之前检查键列、重复名册键、列重名与匹配率，返回含 flag 与 suggestion 的诊断表。"""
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
        # 1) 列名重名检查
        right_cols = [c for c in roster.columns if c != right_key]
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

        # 2) 名册主键重复检查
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

        # 3) 匹配率与缺失键检查
        total_resp = len(l_keys)
        null_left = int(l_keys.isna().sum())
        r_set = set(r_nonnull.unique())
        matched_n = int(l_keys.isin(r_set).sum())
        match_rate = matched_n / total_resp if total_resp else 0.0
        unmatched_samples = l_keys.dropna()[~l_keys.dropna().isin(r_set)].unique()[:5].tolist()

        if total_resp > 0 and match_rate < 0.70:
            rows.append({
                "check_item": "survey_roster_match_rate",
                "metric_value": f"{matched_n}/{total_resp} ({match_rate:.1%}), null_survey_keys={null_left}",
                "flag": "WARN: LOW_MATCH_RATE (<70%)",
                "suggestion": (
                    f"匹配率偏低（未匹配样例：{unmatched_samples}）；请检查 EMAIL_KEY={local_part} 开关、"
                    "大小写/域名差异或 0_2population.py 的 SURVEY_KEY / POP_KEY 是否对应。"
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

    return pd.DataFrame(rows).sort_values(["_sev", "check_item"], kind="stable").drop(columns="_sev")


def run_merge_gp_prep(p):
    """由流水线在 2.1_2merge_gp.py 之前自动调用（仅当设置 POP_FILE 时）。"""
    if p.POP_FILE:
        diag = diagnose_merge_gp(p.df, p.pop, p.SURVEY_KEY, p.POP_KEY, p.EMAIL_KEY)
        p.record("2.1_2_0merge_gp_prep.xlsx", diag)
        n_err = int(diag["flag"].str.startswith("ERROR:").sum())
        if n_err:
            print(f" [发现 {n_err} 处名册合并冲突 -> 详见 data/2.1_2_0merge_gp_prep.xlsx]", end="", flush=True)
