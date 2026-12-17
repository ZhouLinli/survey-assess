"""第 1.4 步前置诊断表：生成 old_name -> new_name 对照一览表并标出 flag 与 suggestion。

在 1.4rename_col.py 真正重命名并拦截冲突之前，先将全部列的转换预览写出到
data/1.4_0rename_col_prep.xlsx（存在 ERROR 的行自动排在最前），方便一键定位：
- 重名题干冲突（ERROR: DUPLICATE_NEW_NAME）
- 清理后变为空列名（ERROR: EMPTY_NEW_NAME）
- 过长题干提醒（WARN: LONG_NEW_NAME）
"""
from collections import Counter
import re
import pandas as pd
from helperfunction import EXACT_NAMES, clean_single_colname

_QUAL_HINT_RE = re.compile(
    r"(other|specify|comment|explain|describe|feedback|elaborate|备注|其他|说明|补充)",
    re.IGNORECASE,
)


def _suggest_unique_name(base_name: str, old_name: str, seq_idx: int) -> str:
    """根据原列名中的上下文片段生成一个可读的去重建议名。"""
    stem = base_name or "Question"
    # 尝试从原名冒号或括号后提取区分词
    if ":" in old_name:
        parts = [part.strip() for part in old_name.split(":", 1)]
        extra = parts[1] if parts[0].lower() == stem.lower() else parts[0]
        slug = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "_", extra).strip("_")[:24]
        if slug and slug.lower() != stem.lower():
            return f"{stem}_{slug}"
    return f"{stem}_{seq_idx}"


def diagnose_rename_columns(df, rename=None, protected=()):
    """生成 old_name -> after_exact_rename -> new_name 诊断表，含 flag 与 suggestion。"""
    exact_map = {**EXACT_NAMES, **(rename or {})}
    protected_set = set(protected or ())

    preview_rows = []
    for idx, orig_col in enumerate(df.columns, start=1):
        old_name = str(orig_col)
        after_exact = str(exact_map.get(old_name, old_name))
        is_prot = after_exact.startswith("ppid") or after_exact in protected_set
        new_name = clean_single_colname(after_exact, protected_set)

        s = df[orig_col].dropna().astype(str).str.strip()
        s = s[s != ""]
        non_null_n = int(len(s))
        unique_n = int(s.nunique()) if non_null_n else 0
        samples = " | ".join(s.unique()[:3].tolist())[:100]

        preview_rows.append({
            "col_index": idx,
            "old_name": old_name,
            "after_exact_rename": after_exact,
            "new_name": new_name,
            "is_protected": is_prot,
            "non_null_n": non_null_n,
            "unique_n": unique_n,
            "sample_values": samples,
        })

    counts = Counter(r["new_name"] for r in preview_rows)
    seen_dup_seq: Counter = Counter()

    out_rows = []
    for row in preview_rows:
        old_name = row["old_name"]
        new_name = row["new_name"]
        flags = []
        suggestions = []

        if not new_name:
            flags.append("ERROR: EMPTY_NEW_NAME")
            suggestions.append(
                f"Step 1 [OPEN]: data/1.4_0rename_col_prep.xlsx. Step 2 [EDIT]: src/0.setup/0_1.3recode_options.py -> add {{{old_name!r}: 'Clear_Question_Name'}} to COLUMN_RENAME. Step 3 [RERUN]: survey run --through 1."
            )
        elif counts[new_name] > 1:
            seen_dup_seq[new_name] += 1
            seq = seen_dup_seq[new_name]
            cand = _suggest_unique_name(new_name, old_name, seq)
            flags.append(f"ERROR: DUPLICATE_NEW_NAME ({counts[new_name]} cols -> {new_name!r})")
            looks_qual = bool(_QUAL_HINT_RE.search(old_name)) or (row["unique_n"] > 10 and row["non_null_n"] > 0 and row["unique_n"] / row["non_null_n"] > 0.4)
            if looks_qual:
                suggestions.append(
                    f"Step 1 [OPEN]: data/1.4_0rename_col_prep.xlsx. Step 2 [EDIT]: If open-ended, add {old_name!r} to QUAL_COLUMNS in src/0.setup/0_1.2name_qual.py; "
                    f"if quantitative, add {{{old_name!r}: {cand!r}}} to COLUMN_RENAME in src/0.setup/0_1.3recode_options.py. Step 3 [RERUN]: survey run --through 1."
                )
            else:
                suggestions.append(
                    f"Step 1 [OPEN]: data/1.4_0rename_col_prep.xlsx. Step 2 [EDIT]: src/0.setup/0_1.3recode_options.py -> add {{{old_name!r}: {cand!r}}} to COLUMN_RENAME. Step 3 [RERUN]: survey run --through 1."
                )
        elif len(new_name) > 120:
            flags.append("WARN: LONG_NEW_NAME (>120 chars)")
            suggestions.append(
                f"Optional: Step 1 [EDIT]: src/0.setup/0_1.3recode_options.py (COLUMN_RENAME) or 0_6.2renameRegp_Q.py (QUESTION_PATTERNS) -> shorten display stem."
            )

        flag_str = "; ".join(flags) if flags else "OK"
        severity = 0 if flag_str.startswith("ERROR:") else (1 if flag_str.startswith("WARN:") else 2)
        out_rows.append({
            **row,
            "flag": flag_str,
            "suggestion": " | ".join(suggestions),
            "_sev": severity,
        })

    from helperfunction import annotate_prep_impacts
    if not out_rows:
        return pd.DataFrame(columns=[
            "col_index", "old_name", "after_exact_rename", "new_name", "is_protected",
            "non_null_n", "unique_n", "sample_values", "flag", "suggestion",
            "impact_if_ignored", "impact_if_fixed",
        ])
    diag = pd.DataFrame(out_rows).sort_values(["_sev", "new_name", "col_index"], kind="stable").drop(columns="_sev")
    return annotate_prep_impacts(diag, "1.4_0rename_col_prep.xlsx")


def run_rename_col_prep(p):
    """由流水线在 1.4rename_col.py 之前自动调用，导出 data/1.4_0rename_col_prep.xlsx。"""
    diag = diagnose_rename_columns(p.df, p.COLUMN_RENAME, p.protect)
    p.record("1.4_0rename_col_prep.xlsx", diag)
    n_err = int(diag["flag"].str.startswith("ERROR:").sum())
    if n_err:
        print(f" [Found {n_err} cleaned-header collision(s) -> data/1.4_0rename_col_prep.xlsx]", end="", flush=True)
