from collections import Counter
from difflib import SequenceMatcher, get_close_matches
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import pandas as pd

from helperfunction import (
    AUTO_DETECT_POP,
    DEFAULT_POP_VALUES,
    POP_AUTO_RENAME_PATTERNS,
    PPID_VALUE_PATTERN,
    USE_BUILTIN_MAJOR_MAP,
    USE_POP_DEFAULTS,
    detect_ppid_column,
    email_keys,
    load_builtin_major_to_school,
    load_local_major_to_school,
)

_PII_BLOCKLIST_RE = re.compile(
    r"(?i)(?:^|\b)(?:first\s*name|last\s*name|full\s*name|preferred\s*name|middle\s*name|"
    r"student\s*name|legal\s*name|e-?mail|phone|mobile|cell|telephone|address|street|"
    r"city|zip|postal|ssn|social\s*security|dob|birth\s*date|date\s*of\s*birth|"
    r"password|username|netid|login)(?:\b|$)"
)
_PPID_HEADER_RE = re.compile(
    r"(?i)^(?:ppid|student[\s_-]*ppid|person[\s_-]*id|banner[\s_-]*id|student[\s_-]*id|"
    r"institution[\s_-]*id|campus[\s_-]*id|empl[\s_-]*id|university[\s_-]*id|uid|id)$"
)
_EMAIL_HEADER_RE = re.compile(r"(?i)(?:e-?mail)")
_AUXILIARY_CANONICAL_COLS = {"associations"}

_SCHOOL_HEURISTICS = (
    ("Business", r"(?i)\b(?:account(?:ing|ancy)|business|finance|financial|marketing|management|econom(?:ics|y)|entrepreneur|supply\s*chain|hospitality|real\s*estate|sport(?:s)?\s*management|mba|actuarial|commerce|operations)\b"),
    ("Engineering", r"(?i)\b(?:engineer(?:ing)?|computer\s*science|comput(?:ing|er)|software|cyber|data\s*(?:science|analytics)|information\s*(?:systems?|technology)|robotics|mechatronics|electrical|mechanical|civil|chemical|aerospace|biomedical\s*eng|industrial\s*eng|bioinformatics|artificial\s*intelligence)\b"),
    ("Health Sciences", r"(?i)\b(?:nurs(?:ing|e)|health|medic(?:al|ine)|pharmac(?:y|ology)|physical\s*therapy|occupational\s*therapy|physician\s*assistant|kinesiology|exercise\s*science|athletic\s*training|nutrition|dietetics|dental|radiolog|respiratory|speech[\s-]*language|audiology|public\s*health|clinical|pre-?med|biomedical\s*science|biomed)\b"),
    ("Education", r"(?i)\b(?:education|teaching|teacher|pedagogy|curriculum\s*&\s*instruction|special\s*ed|early\s*childhood|elementary\s*ed|secondary\s*ed|school\s*counseling)\b"),
    ("Communication", r"(?i)\b(?:communicat(?:ion|ions)|journalis(?:m|t)|media|film|cinema|broadcast|public\s*relations|advertising|digital\s*media|television|radio)\b"),
    ("Law & Public Policy", r"(?i)\b(?:law|legal|pre-?law|public\s*policy|public\s*administration|international\s*affairs|diplomacy|urban\s*planning)\b"),
    ("Social Work", r"(?i)\b(?:social\s*work|msw|bsw|human\s*services)\b"),
    ("Undeclared", r"(?i)\b(?:undeclared|undecided|exploratory|general\s*studies|non[\s-]*degree|non[\s-]*matric|visiting|open\s*option|unassigned)\b"),
    ("Arts & Sciences", r"(?i)\b(?:biolog|chemistr|physics|math(?:ematics)?|statist|psycholog|sociolog|anthropolog|history|english|literature|writing|philosoph|religio|theolog|political\s*science|government|international\s*relations|criminal\s*justice|criminolog|music|art\b|arts|fine\s*art|studio\s*art|graphic\s*design|design|theat(?:er|re)|dance|language|spanish|french|german|chinese|japanese|classics|linguist|geolog|geograph|environmental|neuroscience|cognitive|biochem|molecular|astrophys|astronomy|liberal\s*(?:arts|studies)|architecture|humanities)\b"),
)


def _clean_text_cell(value):
    if pd.isna(value):
        return value
    if isinstance(value, str):
        cleaned = value.strip()
        return None if cleaned == "" else cleaned
    return value


def _sample_values(series: pd.Series, limit: int = 4) -> str:
    s = series.dropna().astype("string").str.strip()
    s = s[s.ne("")]
    if s.empty:
        return ""
    return ", ".join(s.unique()[:limit].tolist())[:100]


def _tokenize_major(text: str) -> set[str]:
    stop = {"of", "and", "in", "the", "for", "with", "ba", "bs", "bfa", "bba", "ms", "ma", "phd", "major", "program", "studies", "track", "concentration", "option"}
    toks = re.findall(r"[a-z0-9]+", str(text).lower())
    return {t for t in toks if len(t) >= 2 and t not in stop}


def _align_to_preferred_school(school: str, preferred_schools) -> str:
    """若机构私有对照表已有对应学院命名（如 'College of Engineering' 对应 'Engineering'），自动对齐为机构正式学院名。"""
    s = str(school or "").strip()
    if not s or not preferred_schools:
        return s
    s_low = s.lower()
    for ps in preferred_schools:
        ps_clean = str(ps).strip()
        if ps_clean and ps_clean.lower() == s_low:
            return ps_clean
    for ps in preferred_schools:
        ps_clean = str(ps).strip()
        if not ps_clean:
            continue
        ps_low = ps_clean.lower()
        if s_low in ps_low or ps_low in s_low or any(
            w in ps_low for w in re.findall(r"[a-z]+", s_low) if len(w) >= 4 and w not in {"school", "college", "division", "unit"}
        ):
            return ps_clean
    return s


def guess_school_for_major(
    major: str,
    known_map: dict[str, str] | None = None,
    preferred_schools=(),
) -> tuple[str, str, str]:
    """根据已有 major_to_school 字典（优先学习本机构学院命名）与通用学科关键词猜测未映射专业所属学院。
    返回 (guessed_school, confidence, match_basis)。
    """
    raw = str(major or "").strip()
    if not raw:
        return "", "none", "empty"
    low = raw.lower()

    known_map = known_map or {}
    pref_list = list(dict.fromkeys(str(v).strip() for v in (preferred_schools or ()) if str(v).strip()))
    all_schools = pref_list + sorted(
        {str(v).strip() for v in known_map.values() if str(v).strip() and str(v).strip() not in pref_list}
    )

    if known_map:
        best_school = None
        best_score = 0.0
        best_ref = ""
        m_toks = _tokenize_major(low)
        for k_major, k_school in known_map.items():
            if not k_school:
                continue
            k_low = str(k_major).strip().lower()
            if not k_low:
                continue
            if (len(k_low) >= 4 and k_low in low) or (len(low) >= 4 and low in k_low):
                score = 0.88
            else:
                k_toks = _tokenize_major(k_low)
                tok_overlap = (len(m_toks & k_toks) / max(1, len(m_toks | k_toks))) if (m_toks and k_toks) else 0.0
                seq = SequenceMatcher(None, low, k_low).ratio()
                score = max(seq, 0.55 * tok_overlap + 0.45 * seq)
            if score > best_score:
                best_score = score
                best_school = str(k_school).strip()
                best_ref = str(k_major).strip()
        if best_school and best_score >= 0.72:
            conf = "high" if best_score >= 0.84 else "medium"
            aligned = _align_to_preferred_school(best_school, pref_list)
            return aligned, conf, f"similar to mapped major {best_ref!r} ({best_score:.0%})"

    for canonical_school, pattern in _SCHOOL_HEURISTICS:
        if re.search(pattern, raw):
            aligned = _align_to_preferred_school(canonical_school, all_schools)
            return aligned, "medium", f"keyword heuristic ({canonical_school})"

    return "Unknown (please review)", "low", "no keyword match — review manually"


def _normalize_lookup_frame(df: pd.DataFrame, lookup_key: str) -> pd.DataFrame:
    m = df.copy()
    m.columns = [str(c).strip() for c in m.columns]
    # 防止对照表自身含重名列导致 2D DataFrame
    if not m.columns.is_unique:
        m = m.loc[:, ~m.columns.duplicated(keep="first")].copy()
    col_low = {c.lower(): c for c in m.columns}

    key_col = (
        lookup_key
        if lookup_key in m.columns
        else col_low.get(lookup_key.lower())
        or col_low.get("curriculum")
        or col_low.get("major")
        or col_low.get("major_name")
        or col_low.get("major_code")
        or col_low.get("program")
    )
    school_col = (
        col_low.get("school")
        or col_low.get("college")
        or col_low.get("guessed_school")
        or col_low.get("division")
        or col_low.get("academic_unit")
    )
    if not key_col or not school_col or key_col == school_col:
        if len(m.columns) >= 2:
            key_col = m.columns[0]
            school_col = m.columns[1]
        else:
            raise ValueError(
                f"Major lookup table must include {lookup_key!r} and 'school' columns (found: {list(m.columns)})."
            )

    out = m.loc[:, [key_col, school_col]].copy()
    out.columns = [lookup_key, "school"]
    out[lookup_key] = out[lookup_key].map(_clean_text_cell)
    out["school"] = out["school"].map(_clean_text_cell)
    out = out.dropna(subset=[lookup_key, "school"])
    return out


def load_merged_major_lookup(
    project_lookup_df: pd.DataFrame | None = None,
    project_lookup_label: str | None = None,
    lookup_key: str = "curriculum",
    use_builtin: bool = USE_BUILTIN_MAJOR_MAP,
) -> tuple[pd.DataFrame | None, pd.DataFrame]:
    """按 3 层优先级合并专业→学院对照表：项目 LOOKUP_FILE > local_overrides/major_to_school > 包内置 major_to_school.csv。"""
    layers = []
    source_rows = []

    if project_lookup_df is not None:
        norm_df = _normalize_lookup_frame(project_lookup_df, lookup_key)
        layers.append(("1_project", norm_df))
        source_rows.append({
            "priority": "1 (Highest)",
            "layer": "Project LOOKUP_FILE",
            "location": str(project_lookup_label or "(DataFrame)"),
            "active": True,
            "mapping_count": len(norm_df),
            "notes": "Explicit project-level lookup file",
        })
    else:
        source_rows.append({
            "priority": "1 (Highest)",
            "layer": "Project LOOKUP_FILE",
            "location": "(not set)",
            "active": False,
            "mapping_count": 0,
            "notes": "Set LOOKUP_FILE in src/0.setup/0_2population.py if needed",
        })

    if use_builtin:
        local_df, local_path = load_local_major_to_school()
        if local_df is not None and not local_df.empty:
            norm_local = _normalize_lookup_frame(local_df, lookup_key)
            layers.append(("2_local", norm_local))
            source_rows.append({
                "priority": "2",
                "layer": "Institutional local_overrides/major_to_school",
                "location": str(local_path),
                "active": True,
                "mapping_count": len(norm_local),
                "notes": "Persistent institutional major-to-school map (gitignored; auto-loaded across all projects)",
            })
        else:
            source_rows.append({
                "priority": "2",
                "layer": "Institutional local_overrides/major_to_school",
                "location": "(not present — create local_overrides/major_to_school.xlsx to persist institutional majors)",
                "active": False,
                "mapping_count": 0,
                "notes": "Copy-paste the first two columns of Unmapped_Majors here to grow institutional coverage",
            })

        builtin_df, builtin_path = load_builtin_major_to_school()
        if builtin_df is not None and not builtin_df.empty:
            norm_bi = _normalize_lookup_frame(builtin_df, lookup_key)
            layers.append(("3_builtin", norm_bi))
            source_rows.append({
                "priority": "3 (Baseline)",
                "layer": "Package Built-In major_to_school.csv",
                "location": str(builtin_path),
                "active": True,
                "mapping_count": len(norm_bi),
                "notes": "Built-in general higher-ed major-to-school baseline",
            })

    if not layers:
        return None, pd.DataFrame(source_rows)

    combined = pd.concat([df for _, df in layers], ignore_index=True)
    combined["_join_key"] = email_keys(combined[lookup_key], local_part=False)
    combined = combined.dropna(subset=["_join_key"]).drop_duplicates(subset=["_join_key"], keep="first")
    combined = combined.drop(columns=["_join_key"]).reset_index(drop=True)
    return combined, pd.DataFrame(source_rows)


def _detect_ppid_by_position(df: pd.DataFrame, pattern: str, skip_indices: set[int]) -> int | None:
    """按列位置扫描匹配 PPID_VALUE_PATTERN（默认 ^P0000）的列，免疫重复列名干扰。"""
    if not pattern:
        return None
    regex = re.compile(pattern)
    for idx in range(df.shape[1]):
        if idx in skip_indices:
            continue
        s = df.iloc[:, idx].dropna().astype(str).str.strip()
        s = s[s != ""]
        if len(s) < 2:
            continue
        if s.map(lambda v: bool(regex.match(v))).mean() >= 0.80:
            return idx
    return None


def auto_detect_population_schema(
    roster: pd.DataFrame,
    pop_key: str | None = "ppid",
    pop_columns=(),
    pop_rename: dict | None = None,
    ppid_pattern: str = PPID_VALUE_PATTERN,
    auto_detect: bool = AUTO_DETECT_POP,
    derived: dict | None = None,
    has_major_lookup: bool = False,
    lookup_key: str = "curriculum",
) -> tuple[str, dict, list[str], pd.DataFrame]:
    """动态识别人口名册的主键（如 P0000 开头自动判为 ppid）与常见人口列，严防 PII 列与重名列冲突。
    - 优先按精确（大小写不敏感）名称认领标准字段（例如同时有 'Curriculum' 与 'Major' 时，'Curriculum' 优先对应 curriculum，
      'Major' 保持原名不冲突，彻底避免产生双 'curriculum' 列引发 Grouper not 1-dimensional 报错）。
    - 全程使用位置索引 iloc，即便原始 Excel 表头含重复列名也能安全完成审计而不崩溃。
    """
    df = roster.copy()
    raw_cols = [str(c).strip() for c in df.columns]
    df.columns = raw_cols

    explicit_rename = {str(k).strip(): str(v).strip() for k, v in (pop_rename or {}).items()}
    effective_rename = dict(explicit_rename)

    raw_pop_key = str(pop_key).strip() if pop_key is not None else ""
    target_key = "ppid" if (not raw_pop_key or raw_pop_key.lower() == "auto") else raw_pop_key

    # 1) 按位置查找或自动识别主键列
    key_source_idx: int | None = None
    for idx, col in enumerate(raw_cols):
        if explicit_rename.get(col) == target_key:
            key_source_idx = idx
            break
    if key_source_idx is None:
        for idx, col in enumerate(raw_cols):
            if col == target_key:
                key_source_idx = idx
                break

    key_detect_reason = "explicit"
    explicit_source_indices = {idx for idx, col in enumerate(raw_cols) if col in explicit_rename}
    if key_source_idx is None and auto_detect:
        if target_key.lower() == "ppid" or "id" in target_key.lower():
            val_idx = _detect_ppid_by_position(df, pattern=ppid_pattern, skip_indices=explicit_source_indices)
            if val_idx is not None:
                key_source_idx = val_idx
                if raw_cols[val_idx] != target_key:
                    effective_rename[raw_cols[val_idx]] = target_key
                key_detect_reason = f"auto_value_pattern({ppid_pattern})"
        if key_source_idx is None:
            hdr_re = _EMAIL_HEADER_RE if "email" in target_key.lower() else _PPID_HEADER_RE
            for idx, col in enumerate(raw_cols):
                if idx in explicit_source_indices:
                    continue
                if hdr_re.search(col):
                    key_source_idx = idx
                    if col != target_key:
                        effective_rename[col] = target_key
                    key_detect_reason = "auto_header_match"
                    break

    # 2) 动态自动识别常见人口列（两轮无冲突认领：先精确大小写匹配，再正则匹配）
    auto_renamed_indices: dict[int, str] = {}
    semantic_skipped_reason: dict[int, str] = {}
    claimed_canonicals: dict[str, str] = {}  # canonical -> winning raw column name

    # 记录已被显式 rename 或精确同名占用的目标名（区分原始精确同名与改名后目标）
    for idx, col in enumerate(raw_cols):
        if idx == key_source_idx:
            claimed_canonicals[target_key.lower()] = col
        elif col in explicit_rename:
            claimed_canonicals[explicit_rename[col].lower()] = col

    if auto_detect:
        # 2a) 第一轮：精确（大小写不敏感）命中标准名（如 "Curriculum" 优先赢得 "curriculum"，早于 "Major"）
        for idx, col in enumerate(raw_cols):
            if idx == key_source_idx or col in explicit_rename:
                continue
            if _PII_BLOCKLIST_RE.search(col):
                continue
            c_low = col.lower()
            for canonical, _ in POP_AUTO_RENAME_PATTERNS:
                if c_low == canonical.lower():
                    if canonical.lower() in claimed_canonicals:
                        semantic_skipped_reason[idx] = (
                            f"Canonical name {canonical!r} already claimed by {claimed_canonicals[canonical.lower()]!r}; kept original header to avoid collision"
                        )
                    else:
                        if col != canonical:
                            effective_rename[col] = canonical
                        auto_renamed_indices[idx] = canonical
                        claimed_canonicals[canonical.lower()] = col
                    break

        # 2b) 第二轮：正则命中标准名（仅当该 canonical 尚未被任何列占用时认领）
        occupied_final_names = {effective_rename.get(c, c).lower() for c in raw_cols} | set(claimed_canonicals.keys())
        for idx, col in enumerate(raw_cols):
            if idx == key_source_idx or col in explicit_rename or idx in auto_renamed_indices:
                continue
            if _PII_BLOCKLIST_RE.search(col):
                continue
            for canonical, pat in POP_AUTO_RENAME_PATTERNS:
                if re.search(pat, col):
                    if canonical.lower() in occupied_final_names:
                        winner = claimed_canonicals.get(canonical.lower(), canonical)
                        semantic_skipped_reason[idx] = (
                            f"Also matches {canonical!r}, already claimed by {winner!r}; skipped auto-rename to avoid collision"
                        )
                    else:
                        if col != canonical:
                            effective_rename[col] = canonical
                        auto_renamed_indices[idx] = canonical
                        claimed_canonicals[canonical.lower()] = col
                        occupied_final_names.add(canonical.lower())
                    break

    # 计算每一列改名后的最终列名，检查是否存在重名（例如原始 Excel 有两个相同表头，或 POP_RENAME 映射冲突）
    final_names_by_idx = [effective_rename.get(col, col) for col in raw_cols]
    final_counts = Counter(final_names_by_idx)
    dup_final_names = {name for name, cnt in final_counts.items() if cnt > 1}

    # 3) 确定有效 POP_COLUMNS
    explicit_cols = list(dict.fromkeys(pop_columns or []))
    if explicit_cols:
        effective_columns = explicit_cols
        auto_cols_mode = False
    elif auto_detect:
        auto_cols_mode = True
        canonical_names = {c for c, _ in POP_AUTO_RENAME_PATTERNS}
        auto_picked = []
        for name in final_names_by_idx:
            if name == target_key or name in _AUXILIARY_CANONICAL_COLS:
                continue
            if name in canonical_names and name not in auto_picked:
                auto_picked.append(name)
        will_have_school = ("school" in auto_picked) or (has_major_lookup and lookup_key in final_names_by_idx)
        if will_have_school and "school" not in auto_picked:
            auto_picked.append("school")
        if lookup_key in auto_picked and will_have_school:
            lk_idx = next((i for i, nm in enumerate(final_names_by_idx) if nm == lookup_key), None)
            if lk_idx is not None and int(df.iloc[:, lk_idx].dropna().nunique()) > 15:
                auto_picked.remove(lookup_key)
        for d_name in (derived or {}).keys():
            if d_name != target_key and d_name not in auto_picked:
                auto_picked.append(d_name)
        effective_columns = auto_picked
    else:
        effective_columns = []
        auto_cols_mode = False

    # 4) 生成 Column_Auto_Detect 逐列审计表（ERROR 置顶）
    audit_rows = []
    for idx, col in enumerate(raw_cols):
        series = df.iloc[:, idx]
        final_name = final_names_by_idx[idx]
        is_pii = bool(_PII_BLOCKLIST_RE.search(col))
        uniq_n = int(series.dropna().astype("string").str.strip().replace("", pd.NA).dropna().nunique())
        sev = 2
        if final_name in dup_final_names:
            role = "duplicate_collision"
            included = final_name in effective_columns
            flag = f"ERROR: DUPLICATE_POP_COLUMN ({final_name})"
            suggestion = (
                f"Step 1 [OPEN]: data/2.1_1_0pop_prep.xlsx ({final_counts[final_name]} columns collide on {final_name!r}). "
                f"Step 2 [EDIT]: Remove duplicate raw headers or map only one column to {final_name!r} in POP_RENAME (src/0.setup/0_2population.py). "
                "Step 3 [RERUN]: survey run --through 2."
            )
            sev = 0
        elif idx == key_source_idx:
            role = "ppid_key"
            included = False
            flag = f"OK ({key_detect_reason})"
            suggestion = ""
        elif is_pii and final_name not in effective_columns:
            role = "skipped_pii"
            included = False
            flag = "OK (PII skipped)"
            suggestion = "Direct PII column auto-skipped; excluded from demographic breakouts."
        elif final_name in effective_columns:
            role = "auto_demo" if (auto_cols_mode or idx in auto_renamed_indices) else "explicit_pop_col"
            included = True
            flag = "OK (auto-detected)" if (auto_cols_mode or idx in auto_renamed_indices) else "OK (explicit)"
            suggestion = ""
        elif final_name == lookup_key and has_major_lookup:
            role = "lookup_key_for_school"
            included = False
            flag = "OK (mapped to school)"
            suggestion = "Used to map demo_school via major_to_school. To also group directly by major: Step 1 [EDIT]: src/0.setup/0_2population.py -> add to POP_COLUMNS."
        elif final_name in _AUXILIARY_CANONICAL_COLS:
            role = "auxiliary_for_derived"
            included = False
            flag = "OK (auxiliary)"
            suggestion = "Available for custom derived groupings via POP_DERIVED."
        elif idx in semantic_skipped_reason:
            role = "skipped_semantic_duplicate"
            included = False
            flag = "INFO: DUPLICATE_SEMANTIC_SKIPPED"
            suggestion = (
                f"{semantic_skipped_reason[idx]}. To prefer {col!r} instead: "
                "Step 1 [EDIT]: src/0.setup/0_2population.py -> map explicitly in POP_RENAME. Step 2 [RERUN]: survey run --through 3."
            )
            sev = 1
        else:
            role = "ignored"
            included = False
            flag = "INFO: NOT_SELECTED"
            suggestion = f"Not auto-selected. To group by {col!r}: Step 1 [EDIT]: src/0.setup/0_2population.py -> add to POP_RENAME and POP_COLUMNS. Step 2 [RERUN]: survey run --through 3."
            sev = 1

        audit_rows.append({
            "col_index": idx + 1,
            "raw_column": col,
            "detected_role": role,
            "renamed_to": final_name,
            "included_in_pop_columns": included,
            "unique_n": uniq_n,
            "sample_values": _sample_values(series),
            "flag": flag,
            "suggestion": suggestion,
            "_sev": sev,
        })

    from helperfunction import annotate_prep_impacts
    col_audit_df = annotate_prep_impacts(
        pd.DataFrame(audit_rows)
        .sort_values(["_sev", "col_index"], kind="stable")
        .drop(columns="_sev")
        .reset_index(drop=True),
        "2.1_1_0pop_prep.xlsx",
    )
    return target_key, effective_rename, effective_columns, col_audit_df


def _build_diag_df(rows: list[dict]) -> pd.DataFrame:
    from helperfunction import annotate_prep_impacts
    cols = ["check_item", "target", "metric_value", "flag", "suggestion", "impact_if_ignored", "impact_if_fixed"]
    if not rows:
        return pd.DataFrame(columns=cols)
    return annotate_prep_impacts(
        pd.DataFrame(rows)
        .sort_values(["_sev", "check_item", "target"], kind="stable")
        .drop(columns="_sev")
        .reset_index(drop=True),
        "2.1_1_0pop_prep.xlsx",
    )


def prepare_population_with_audit(
    roster,
    key="ppid",
    columns=(),
    rename=None,
    replacements=None,
    lookup=None,
    lookup_key="curriculum",
    use_defaults=USE_POP_DEFAULTS,
    derived=None,
    auto_detect=AUTO_DETECT_POP,
    ppid_pattern=PPID_VALUE_PATTERN,
    use_builtin_major_map=USE_BUILTIN_MAJOR_MAP,
    lookup_label=None,
):
    """动态识别名册字段 + 3 层 major_to_school 映射 + 生成完整 4 页签前置诊断表。
    注意：发生任何配置/重名/缺列错误时，不再半途崩溃丢失诊断表，而是把所有 ERROR 与 step-by-step suggestion
    写入返回的 diag_df（并设 pop_df=None），由调用方先保存 data/2.1_1_0pop_prep.xlsx 再统一报错。
    返回 (pop_df_or_None, effective_key, diag_df, col_audit_df, unmapped_majors_df, major_sources_df)。
    """
    out = roster.copy()
    raw_cols = [str(c).strip() for c in out.columns]
    out.columns = raw_cols
    lookup_key = str(lookup_key or "curriculum").strip()

    diag_rows: list[dict] = []

    # 1) 加载并校验 3 层专业对照表
    merged_lookup = None
    major_sources_df = pd.DataFrame(columns=["priority", "layer", "location", "active", "mapping_count", "notes"])
    try:
        merged_lookup, major_sources_df = load_merged_major_lookup(
            project_lookup_df=lookup,
            project_lookup_label=lookup_label,
            lookup_key=lookup_key,
            use_builtin=use_builtin_major_map,
        )
    except Exception as exc:
        diag_rows.append({
            "check_item": "lookup_table_check",
            "target": str(lookup_label or "LOOKUP_FILE"),
            "metric_value": str(exc),
            "flag": "ERROR: INVALID_LOOKUP_FILE",
            "suggestion": (
                f"Step 1 [OPEN]: {lookup_label or 'LOOKUP_FILE'} (verify {lookup_key!r} and 'school' headers with no blank header rows). "
                "Step 2 [EDIT]: Fix lookup table headers. Step 3 [RERUN]: survey run --through 3."
            ),
            "_sev": 0,
        })

    # 2) 动态识别主键、重命名与分析列（免疫重复表头）
    eff_key, eff_rename, eff_columns, col_audit_df = auto_detect_population_schema(
        out,
        pop_key=key,
        pop_columns=columns,
        pop_rename=rename,
        ppid_pattern=ppid_pattern,
        auto_detect=auto_detect,
        derived=derived,
        has_major_lookup=(merged_lookup is not None and not merged_lookup.empty),
        lookup_key=lookup_key,
    )

    out = out.rename(columns=eff_rename)
    col_counts = Counter(out.columns)
    dup_cols = sorted(name for name, cnt in col_counts.items() if cnt > 1)
    if dup_cols:
        for dc in dup_cols:
            sources = col_audit_df.loc[col_audit_df["renamed_to"] == dc, "raw_column"].tolist()
            diag_rows.append({
                "check_item": "duplicate_renamed_columns",
                "target": dc,
                "metric_value": f"{col_counts[dc]} columns mapped to {dc!r} (from {sources})",
                "flag": "ERROR: DUPLICATE_POP_COLUMN",
                "suggestion": (
                    f"Step 1 [OPEN]: data/2.1_1_0pop_prep.xlsx (sheet Column_Auto_Detect) to inspect columns colliding on {dc!r}. "
                    f"Step 2 [EDIT]: Deduplicate raw headers or keep only 1 column mapped to {dc!r} in POP_RENAME (src/0.setup/0_2population.py). "
                    "Step 3 [RERUN]: survey run --through 2."
                ),
                "_sev": 0,
            })
    else:
        diag_rows.append({
            "check_item": "duplicate_renamed_columns",
            "target": "(all roster columns)",
            "metric_value": f"{len(out.columns)} unique columns",
            "flag": "OK",
            "suggestion": "",
            "_sev": 2,
        })

    # 3) 主键存在性检查
    if eff_key not in out.columns:
        near = get_close_matches(str(eff_key), list(out.columns), n=3, cutoff=0.35)
        diag_rows.append({
            "check_item": "pop_key_check",
            "target": str(eff_key),
            "metric_value": f"missing (available: {list(out.columns)[:8]})",
            "flag": "ERROR: MISSING_POP_KEY",
            "suggestion": (
                f"Step 1 [OPEN]: data/2.1_1_0pop_prep.xlsx (sheet Column_Auto_Detect; closest: {near or list(out.columns)[:4]}). "
                f"Step 2 [EDIT]: src/0.setup/0_2population.py -> map the roster ID column to {eff_key!r} in POP_RENAME (or update POP_KEY). "
                "Step 3 [RERUN]: survey run --through 2."
            ),
            "_sev": 0,
        })
    else:
        diag_rows.append({
            "check_item": "pop_key_check",
            "target": str(eff_key),
            "metric_value": "found",
            "flag": "OK",
            "suggestion": "",
            "_sev": 2,
        })

    cols = list(dict.fromkeys(eff_columns or []))
    if eff_key in cols:
        diag_rows.append({
            "check_item": "pop_columns_check",
            "target": str(eff_key),
            "metric_value": f"POP_KEY {eff_key!r} found inside POP_COLUMNS",
            "flag": "ERROR: POP_KEY_IN_POP_COLUMNS",
            "suggestion": (
                f"Step 1 [OPEN]: src/0.setup/0_2population.py. "
                f"Step 2 [EDIT]: Remove primary key {eff_key!r} from POP_COLUMNS (keys are for joining, not demo_{eff_key} grouping). "
                "Step 3 [RERUN]: survey run --through 2."
            ),
            "_sev": 0,
        })

    unmapped_rows: list[dict] = []
    has_blocking_err = any(r["flag"].startswith("ERROR:") for r in diag_rows)
    if has_blocking_err:
        unmapped_df = pd.DataFrame(columns=[lookup_key, "guessed_school", "confidence", "match_basis", "student_count", "action"])
        return None, eff_key, _build_diag_df(diag_rows), col_audit_df, unmapped_df, major_sources_df

    # 4) 专业 -> 学院映射（此时已保证 out.columns 唯一，绝不会出现 Grouper not 1-dimensional）
    if merged_lookup is not None and not merged_lookup.empty and lookup_key in out.columns:
        lk = merged_lookup.copy()
        out["_lookup_join_key"] = email_keys(out[lookup_key], local_part=False)
        lk["_lookup_join_key"] = email_keys(lk[lookup_key], local_part=False)
        known_map = {
            str(k).strip(): str(v).strip()
            for k, v in zip(lk[lookup_key], lk["school"])
            if pd.notna(k) and pd.notna(v) and str(k).strip() and str(v).strip()
        }
        lk_valid = lk.dropna(subset=["_lookup_join_key"]).drop_duplicates(subset=["_lookup_join_key"], keep="first")

        if "school" in out.columns:
            mapped_school = out["_lookup_join_key"].map(lk_valid.set_index("_lookup_join_key")["school"])
            cur_school = out["school"].map(_clean_text_cell)
            out["school"] = cur_school.where(cur_school.notna(), mapped_school)
        else:
            lk_merge = lk_valid.drop(columns=[lookup_key])
            out = out.merge(lk_merge, on="_lookup_join_key", how="left", validate="many_to_one")

        has_curr = out["_lookup_join_key"].notna()
        unmapped_mask = has_curr & out["school"].map(_clean_text_cell).isna()
        total_curr_rows = int(has_curr.sum())
        mapped_curr_rows = int((has_curr & ~unmapped_mask).sum())

        if unmapped_mask.any():
            pref_schools = []
            if lookup is not None:
                pref_schools.extend(_normalize_lookup_frame(lookup, lookup_key)["school"].dropna().astype(str).tolist())
            if use_builtin_major_map:
                _loc_df, _ = load_local_major_to_school()
                if _loc_df is not None and not _loc_df.empty:
                    pref_schools.extend(_normalize_lookup_frame(_loc_df, lookup_key)["school"].dropna().astype(str).tolist())
            raw_unmapped = out.loc[unmapped_mask, lookup_key].map(_clean_text_cell).dropna().astype(str)
            counts = raw_unmapped.value_counts()
            for curr_val, cnt in counts.items():
                guess, conf, basis = guess_school_for_major(
                    curr_val, known_map=known_map, preferred_schools=pref_schools
                )
                unmapped_rows.append({
                    lookup_key: curr_val,
                    "guessed_school": guess,
                    "confidence": conf,
                    "match_basis": basis,
                    "student_count": int(cnt),
                    "action": "Step 1 [OPEN]: Verify guessed_school. Step 2 [EDIT]: Copy first two columns into local_overrides/major_to_school.xlsx (or helperfunction/0.setup/major_to_school.csv). Step 3 [RERUN]: survey run --through 3.",
                })

        cov_rate = (mapped_curr_rows / total_curr_rows) if total_curr_rows else 1.0
        if unmapped_rows:
            diag_rows.append({
                "check_item": "major_school_coverage",
                "target": lookup_key,
                "metric_value": f"{mapped_curr_rows}/{total_curr_rows} students ({cov_rate:.1%}), {len(unmapped_rows)} unmapped majors",
                "flag": "WARN: UNMAPPED_MAJORS",
                "suggestion": (
                    "Step 1 [OPEN]: data/2.1_1_0pop_prep.xlsx (sheet Unmapped_Majors) and verify guessed_school. "
                    "Step 2 [EDIT]: Copy the first two columns into local_overrides/major_to_school.xlsx (or helperfunction/0.setup/major_to_school.csv). "
                    "Step 3 [RERUN]: survey run --through 3."
                ),
                "_sev": 1,
            })
        else:
            diag_rows.append({
                "check_item": "major_school_coverage",
                "target": lookup_key,
                "metric_value": f"{mapped_curr_rows}/{total_curr_rows} students (100.0%)",
                "flag": "OK",
                "suggestion": "",
                "_sev": 2,
            })

        if not major_sources_df.empty:
            major_sources_df = pd.concat(
                [
                    major_sources_df,
                    pd.DataFrame([{
                        "priority": "Summary",
                        "layer": "Coverage Check",
                        "location": f"{mapped_curr_rows}/{total_curr_rows} students ({cov_rate:.1%}), unmapped_unique_majors={len(unmapped_rows)}",
                        "active": True,
                        "mapping_count": len(known_map),
                        "notes": "100% major coverage" if not unmapped_rows else "Review Unmapped_Majors sheet and append rows to major_to_school",
                    }]),
                ],
                ignore_index=True,
            )
        out = out.drop(columns=["_lookup_join_key"])
    elif lookup is not None and lookup_key not in out.columns:
        near = get_close_matches(lookup_key, list(out.columns), n=3, cutoff=0.35)
        diag_rows.append({
            "check_item": "lookup_table_check",
            "target": lookup_key,
            "metric_value": f"missing LOOKUP_KEY {lookup_key!r} in roster",
            "flag": "ERROR: MISSING_LOOKUP_KEY",
            "suggestion": (
                f"Step 1 [OPEN]: data/2.1_1_0pop_prep.xlsx (sheet Column_Auto_Detect; closest: {near or list(out.columns)[:5]}). "
                f"Step 2 [EDIT]: src/0.setup/0_2population.py -> rename major column to {lookup_key!r} in POP_RENAME (or update LOOKUP_KEY). "
                "Step 3 [RERUN]: survey run --through 2."
            ),
            "_sev": 0,
        })

    unmapped_majors_df = pd.DataFrame(
        unmapped_rows,
        columns=[lookup_key, "guessed_school", "confidence", "match_basis", "student_count", "action"],
    )

    # 5) 执行 POP_DERIVED
    for name, transform in (derived or {}).items():
        try:
            out[name] = transform(out)
        except Exception as exc:
            diag_rows.append({
                "check_item": "pop_derived_check",
                "target": str(name),
                "metric_value": str(exc),
                "flag": "ERROR: POP_DERIVED_FAILED",
                "suggestion": f"Step 1 [OPEN]: data/2.1_1_0pop_prep.xlsx (sheet Column_Auto_Detect -> renamed_to). Step 2 [EDIT]: src/0.setup/0_2population.py -> fix column names referenced in POP_DERIVED[{name!r}]. Step 3 [RERUN]: survey run --through 2.",
                "_sev": 0,
            })

    # 6) 校验 POP_COLUMNS
    missing_cols = [c for c in cols if c not in out.columns]
    if missing_cols:
        for mc in missing_cols:
            near = get_close_matches(str(mc), list(out.columns), n=3, cutoff=0.4)
            diag_rows.append({
                "check_item": "pop_columns_check",
                "target": str(mc),
                "metric_value": f"missing column (closest: {near})",
                "flag": "ERROR: MISSING_POP_COLUMN",
                "suggestion": (
                    f"Step 1 [OPEN]: data/2.1_1_0pop_prep.xlsx (sheet Column_Auto_Detect -> renamed_to; closest: {near or list(out.columns)[:6]}). "
                    f"Step 2 [EDIT]: src/0.setup/0_2population.py -> fix {mc!r} in POP_COLUMNS or update POP_RENAME / LOOKUP_FILE / POP_DERIVED. "
                    "Step 3 [RERUN]: survey run --through 2."
                ),
                "_sev": 0,
            })
    elif not cols:
        diag_rows.append({
            "check_item": "pop_columns_check",
            "target": "(POP_COLUMNS)",
            "metric_value": "0 analysis columns selected",
            "flag": "WARN: EMPTY_POP_COLUMNS",
            "suggestion": "Step 1 [OPEN]: data/2.1_1_0pop_prep.xlsx (sheet Column_Auto_Detect). Step 2 [EDIT]: src/0.setup/0_2population.py -> set POP_RENAME and POP_COLUMNS (or keep AUTO_DETECT_POP = True). Step 3 [RERUN]: survey run --through 3.",
            "_sev": 1,
        })
    else:
        diag_rows.append({
            "check_item": "pop_columns_check",
            "target": ", ".join(cols),
            "metric_value": f"{len(cols)} analysis columns ready",
            "flag": "OK",
            "suggestion": "",
            "_sev": 2,
        })

    diag_df = _build_diag_df(diag_rows)
    if diag_df["flag"].str.startswith("ERROR:").any():
        return None, eff_key, diag_df, col_audit_df, unmapped_majors_df, major_sources_df

    out = out.loc[:, [eff_key, *cols]].copy()
    replacements = replacements or {}
    for col in cols:
        out[col] = out[col].map(_clean_text_cell)
        rules = {**(DEFAULT_POP_VALUES.get(col, {}) if use_defaults else {}), **replacements.get(col, {})}
        if rules:
            out[col] = out[col].replace(rules)
    pop_df = out.rename(columns={c: "demo_" + c for c in cols})
    return pop_df, eff_key, diag_df, col_audit_df, unmapped_majors_df, major_sources_df


def prepare_population(
    roster,
    key,
    columns,
    rename,
    replacements,
    lookup=None,
    lookup_key=None,
    use_defaults=USE_POP_DEFAULTS,
    derived=None,
    auto_detect=AUTO_DETECT_POP,
    ppid_pattern=PPID_VALUE_PATTERN,
    use_builtin_major_map=USE_BUILTIN_MAJOR_MAP,
):
    """先自动识别或按显式规则改名，再按 3 层 major_to_school 对照表映射 school（如存在 curriculum 列）。"""
    pop_df, _, diag_df, _, _, _ = prepare_population_with_audit(
        roster=roster,
        key=key,
        columns=columns,
        rename=rename,
        replacements=replacements,
        lookup=lookup,
        lookup_key=lookup_key or "curriculum",
        use_defaults=use_defaults,
        derived=derived,
        auto_detect=auto_detect,
        ppid_pattern=ppid_pattern,
        use_builtin_major_map=use_builtin_major_map,
    )
    if pop_df is None:
        errs = diag_df.loc[diag_df["flag"].str.startswith("ERROR:")]
        first = errs.iloc[0]
        raise ValueError(
            f"Roster preparation found {len(errs)} error(s) (first: [{first['flag']}] {first['target']} — {first['metric_value']}). "
            f"Open data/2.1_1_0pop_prep.xlsx to review top ERROR rows. Fix: {first['suggestion']}"
        )
    return pop_df


def discover_auto_pop_file(
    project_dir: Path,
    raw_file: str | None = None,
    exclude_files=(),
) -> str | None:
    """当 POP_FILE == 'auto' 时，在 data/ 下自动查找 population* / roster* 名册文件（找不到返回 None 自动跳过）。"""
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
        if re.search(r"(?:^|[_\-\s])(?:hist(?:ory|orical)?|qa[_\-\s]?map|recode|major[_\-\s]?to[_\-\s]?school|map[_\-\s]?curriculum)", low):
            continue
        if re.search(r"(?:^|[_\-\s])(?:pop|population|roster|student[_\-\s]?list|demo(?:graphic)?s?)", low):
            candidates.append(item.name)
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        raise ValueError(
            f"POP_FILE='auto' found multiple candidate roster files in data/: {candidates}. "
            "Open data/2.1_1_0pop_prep.xlsx and set an explicit POP_FILE filename (or None) in src/0.setup/0_2population.py."
        )
    return None


_discover_auto_pop_file = discover_auto_pop_file


def _save_multi_sheet_excel(path: Path, sheets: dict[str, pd.DataFrame]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".xlsx", delete=False) as f:
        temp = Path(f.name)
    try:
        with pd.ExcelWriter(temp, engine="openpyxl") as writer:
            for name, frame in sheets.items():
                frame.to_excel(writer, sheet_name=name[:31], index=False)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def run_prepare_population(p):
    """由项目 src/2.add_var/2.1_1pop_gp.py 调用。p 为本次项目状态。
    无论成功还是报错，均先写出 4 页签诊断表 data/2.1_1_0pop_prep.xlsx（Pop_Diagnostics + Column_Auto_Detect + Unmapped_Majors + Active_Major_Sources），
    确保遇到任何问题都能直接打开该 Excel 按 flag 与 step-by-step suggestion 排查。
    """
    prep_path = p.PROJECT / "data" / "2.1_1_0pop_prep.xlsx"
    pop_file = getattr(p, "POP_FILE", None)
    auto_discovered_pop = False
    if isinstance(pop_file, str) and pop_file.strip().lower() == "auto":
        try:
            pop_file = discover_auto_pop_file(
                p.PROJECT,
                raw_file=getattr(p, "RAW_FILE", None),
                exclude_files=(
                    getattr(p, "HISTORY_FILE", None),
                    getattr(p, "QA_MAP_FILE", None),
                    getattr(p, "RECODE_MAP_FILE", None),
                    getattr(p, "LOOKUP_FILE", None),
                ),
            )
        except ValueError as exc:
            err_df = _build_diag_df([{
                "check_item": "pop_file_discovery",
                "target": "POP_FILE='auto'",
                "metric_value": str(exc),
                "flag": "ERROR: MULTIPLE_AUTO_POP_FILES",
                "suggestion": (
                    "Step 1 [OPEN]: Project data/ folder to identify the active roster file. "
                    "Step 2 [EDIT]: src/0.setup/0_2population.py -> set POP_FILE = 'population_2026.xlsx' (or remove duplicate files). "
                    "Step 3 [RERUN]: survey run --through 2."
                ),
                "_sev": 0,
            }])
            _save_multi_sheet_excel(prep_path, {"Pop_Diagnostics": err_df})
            print(" [Roster auto-discovery conflict -> data/2.1_1_0pop_prep.xlsx]", end="", flush=True)
            raise
        p.POP_FILE = pop_file
        auto_discovered_pop = bool(pop_file)
    if not pop_file:
        if hasattr(p, "add_note") and isinstance(getattr(p, "POP_FILE", None), str) is False:
            p.add_note(
                "2.1",
                "Roster Auto-Discovery",
                "POP_FILE='auto' found no population*/roster* file in data/; skipped roster merge",
                edit_where="Drop population_*.xlsx into data/ or set POP_FILE in src/0.setup/0_2population.py",
            )
        return

    lookup_file = getattr(p, "LOOKUP_FILE", None)
    lookup = p.read(lookup_file) if lookup_file else None
    auto_detect = getattr(p, "AUTO_DETECT_POP", AUTO_DETECT_POP)
    use_builtin_major = getattr(p, "USE_BUILTIN_MAJOR_MAP", USE_BUILTIN_MAJOR_MAP)
    ppid_pattern = getattr(p, "PPID_VALUE_PATTERN", PPID_VALUE_PATTERN)

    pop_df, eff_key, diag_df, col_audit_df, unmapped_df, sources_df = prepare_population_with_audit(
        roster=p.read(pop_file),
        key=getattr(p, "POP_KEY", "ppid"),
        columns=getattr(p, "POP_COLUMNS", []),
        rename=getattr(p, "POP_RENAME", {}),
        replacements=getattr(p, "POP_VALUES", {}),
        lookup=lookup,
        lookup_key=getattr(p, "LOOKUP_KEY", "curriculum"),
        use_defaults=getattr(p, "USE_POP_DEFAULTS", USE_POP_DEFAULTS),
        derived=getattr(p, "POP_DERIVED", {}),
        auto_detect=auto_detect,
        ppid_pattern=ppid_pattern,
        use_builtin_major_map=use_builtin_major,
        lookup_label=lookup_file,
    )

    # 无论是否报错，先保存 4 页签前置诊断表 data/2.1_1_0pop_prep.xlsx！
    _save_multi_sheet_excel(
        prep_path,
        {
            "Pop_Diagnostics": diag_df,
            "Column_Auto_Detect": col_audit_df,
            "Unmapped_Majors": unmapped_df,
            "Active_Major_Sources": sources_df,
        },
    )
    p.pop_diag = diag_df
    p.pop_prep = col_audit_df
    p.unmapped_majors = unmapped_df

    errs = diag_df.loc[diag_df["flag"].str.startswith("ERROR:")]
    if pop_df is None or not errs.empty:
        first = errs.iloc[0]
        print(f" [Found {len(errs)} roster error(s) -> data/2.1_1_0pop_prep.xlsx]", end="", flush=True)
        raise ValueError(
            f"Roster preparation found {len(errs)} error(s) (first: [{first['flag']}] {first['target']} — {first['metric_value']}). "
            "Open data/2.1_1_0pop_prep.xlsx to review top ERROR rows and step-by-step fixes."
        )

    p.POP_KEY = eff_key
    p.pop = p.record("2.1_1pop_gp.csv", pop_df)

    demo_cols = [c.removeprefix("demo_") for c in pop_df.columns if c.startswith("demo_")]
    key_rows = col_audit_df.loc[col_audit_df["detected_role"].eq("ppid_key")]
    key_raw = key_rows["raw_column"].iloc[0] if not key_rows.empty else eff_key
    auto_map_pairs = [
        f"{r['raw_column']}->{r['renamed_to']}"
        for _, r in col_audit_df.loc[col_audit_df["included_in_pop_columns"].eq(True)].iterrows()
    ]
    pii_skipped = col_audit_df.loc[col_audit_df["detected_role"].eq("skipped_pii"), "raw_column"].tolist()
    sem_skipped = col_audit_df.loc[col_audit_df["detected_role"].eq("skipped_semantic_duplicate"), "raw_column"].tolist()

    notes = []
    if auto_discovered_pop:
        notes.append(f"Auto-detected roster: {pop_file}")
    if not getattr(p, "POP_COLUMNS", None) and demo_cols:
        notes.append(f"Key {key_raw}->{eff_key}; auto-detected groups: {', '.join(demo_cols)}")
    if not unmapped_df.empty:
        notes.append(
            f"{len(unmapped_df)} unmapped major(s) (with guessed schools) -> data/2.1_1_0pop_prep.xlsx [Unmapped_Majors]"
        )
    if notes:
        print(f" [{'; '.join(notes)}]", end="", flush=True)

    if hasattr(p, "add_note"):
        detail_parts = [
            f"File={pop_file}" + (" (auto-detected)" if auto_discovered_pop else ""),
            f"Key={key_raw}->{eff_key}",
            f"Groups ({len(demo_cols)})=[{', '.join(demo_cols)}]",
        ]
        if auto_map_pairs:
            detail_parts.append(f"Mapped={', '.join(auto_map_pairs[:6])}" + ("..." if len(auto_map_pairs) > 6 else ""))
        if pii_skipped:
            detail_parts.append(f"Skipped {len(pii_skipped)} PII col(s) ({', '.join(pii_skipped[:3])})")
        if sem_skipped:
            detail_parts.append(f"Skipped semantic dup(s) ({', '.join(sem_skipped[:3])})")
        if not unmapped_df.empty:
            um_preview = ", ".join(unmapped_df.iloc[:, 0].astype(str).head(3).tolist())
            detail_parts.append(f"{len(unmapped_df)} unmapped major(s) (e.g., {um_preview}; see [Unmapped_Majors])")
        p.add_note(
            "2.1",
            "Roster Auto-Detection & Major Lookup",
            "; ".join(detail_parts),
            review_file="data/2.1_1_0pop_prep.xlsx",
            edit_where="src/0.setup/0_2population.py (POP_FILE / POP_KEY / POP_RENAME / POP_COLUMNS / POP_VALUES) or local_overrides/major_to_school.xlsx",
            severity="warn" if not unmapped_df.empty else "info",
        )
