from difflib import SequenceMatcher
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
    if not key_col or not school_col:
        if len(m.columns) >= 2:
            key_col = key_col or m.columns[0]
            school_col = school_col or m.columns[1]
        else:
            raise ValueError(
                f"专业对照表需包含 {lookup_key!r} 与 'school' 列（当前列：{list(m.columns)}）。"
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
            "notes": "单项目显式配置的对照表",
        })
    else:
        source_rows.append({
            "priority": "1 (Highest)",
            "layer": "Project LOOKUP_FILE",
            "location": "(not set)",
            "active": False,
            "mapping_count": 0,
            "notes": "可在 src/0.setup/0_2population.py 指定 LOOKUP_FILE",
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
                "notes": "机构持久化专业→学院表（gitignored，本机所有项目自动加载）",
            })
        else:
            source_rows.append({
                "priority": "2",
                "layer": "Institutional local_overrides/major_to_school",
                "location": "(not present — create local_overrides/major_to_school.xlsx to persist institutional majors)",
                "active": False,
                "mapping_count": 0,
                "notes": "推荐将 Unmapped_Majors 的前两列复制粘贴至此文件持续完善",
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
                "notes": "工具包内置通用高校专业基线库（可编辑安装下亦可直接扩充）",
            })

    if not layers:
        return None, pd.DataFrame(source_rows)

    combined = pd.concat([df for _, df in layers], ignore_index=True)
    combined["_join_key"] = email_keys(combined[lookup_key], local_part=False)
    combined = combined.dropna(subset=["_join_key"]).drop_duplicates(subset=["_join_key"], keep="first")
    combined = combined.drop(columns=["_join_key"]).reset_index(drop=True)
    return combined, pd.DataFrame(source_rows)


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
    """动态识别人口名册的主键（如 P0000 开头自动判为 ppid）与常见人口列，严防 PII 列混入。"""
    df = roster.copy()
    df.columns = [str(c).strip() for c in df.columns]
    explicit_rename = {str(k).strip(): str(v).strip() for k, v in (pop_rename or {}).items()}
    effective_rename = dict(explicit_rename)
    used_targets = set(effective_rename.values())

    raw_pop_key = str(pop_key).strip() if pop_key is not None else ""
    target_key = "ppid" if (not raw_pop_key or raw_pop_key.lower() == "auto") else raw_pop_key

    key_source_col = None
    for orig, tgt in effective_rename.items():
        if tgt == target_key and orig in df.columns:
            key_source_col = orig
            break
    if key_source_col is None and target_key in df.columns:
        key_source_col = target_key

    key_detect_reason = "explicit"
    if key_source_col is None and auto_detect:
        if target_key.lower() == "ppid" or "id" in target_key.lower():
            val_hit = detect_ppid_column(df, id_col=target_key, pattern=ppid_pattern, rename=effective_rename)
            if val_hit:
                key_source_col = val_hit
                effective_rename[val_hit] = target_key
                used_targets.add(target_key)
                key_detect_reason = f"auto_value_pattern({ppid_pattern})"
        if key_source_col is None:
            hdr_re = _EMAIL_HEADER_RE if "email" in target_key.lower() else _PPID_HEADER_RE
            for col in df.columns:
                if col in effective_rename:
                    continue
                if hdr_re.search(col):
                    key_source_col = col
                    effective_rename[col] = target_key
                    used_targets.add(target_key)
                    key_detect_reason = "auto_header_match"
                    break

    auto_renamed_cols: dict[str, str] = {}
    if auto_detect:
        occupied_targets = set(used_targets) | {c for c in df.columns if c not in effective_rename}
        for col in df.columns:
            if col == key_source_col or col in effective_rename:
                continue
            if _PII_BLOCKLIST_RE.search(col):
                continue
            for canonical, pat in POP_AUTO_RENAME_PATTERNS:
                if canonical in occupied_targets and col.lower() != canonical:
                    continue
                if re.search(pat, col):
                    if col != canonical:
                        effective_rename[col] = canonical
                    auto_renamed_cols[col] = canonical
                    occupied_targets.add(canonical)
                    used_targets.add(canonical)
                    break

    explicit_cols = list(dict.fromkeys(pop_columns or []))
    renamed_cols_after = [effective_rename.get(c, c) for c in df.columns]
    if explicit_cols:
        effective_columns = explicit_cols
        auto_cols_mode = False
    elif auto_detect:
        auto_cols_mode = True
        canonical_names = {c for c, _ in POP_AUTO_RENAME_PATTERNS}
        auto_picked = []
        for c in renamed_cols_after:
            if c == target_key or c in _AUXILIARY_CANONICAL_COLS:
                continue
            if c in canonical_names and c not in auto_picked:
                auto_picked.append(c)
        will_have_school = ("school" in auto_picked) or (has_major_lookup and lookup_key in renamed_cols_after)
        if will_have_school and "school" not in auto_picked:
            auto_picked.append("school")
        if lookup_key in auto_picked and will_have_school:
            raw_lk_col = next((orig for orig in df.columns if effective_rename.get(orig, orig) == lookup_key), None)
            if raw_lk_col is not None and int(df[raw_lk_col].dropna().nunique()) > 15:
                auto_picked.remove(lookup_key)
        for d_name in (derived or {}).keys():
            if d_name != target_key and d_name not in auto_picked:
                auto_picked.append(d_name)
        effective_columns = auto_picked
    else:
        effective_columns = []
        auto_cols_mode = False

    audit_rows = []
    for col in df.columns:
        final_name = effective_rename.get(col, col)
        is_pii = bool(_PII_BLOCKLIST_RE.search(col))
        uniq_n = int(df[col].dropna().astype("string").str.strip().replace("", pd.NA).dropna().nunique())
        if col == key_source_col:
            role = "ppid_key"
            included = False
            flag = f"OK ({key_detect_reason})"
            suggestion = ""
        elif is_pii and final_name not in effective_columns:
            role = "skipped_pii"
            included = False
            flag = "OK (PII skipped)"
            suggestion = "隐私列已自动忽略，不会并入分组分析。"
        elif final_name in effective_columns:
            role = "auto_demo" if (auto_cols_mode or col in auto_renamed_cols) else "explicit_pop_col"
            included = True
            flag = "OK (auto-detected)" if (auto_cols_mode or col in auto_renamed_cols) else "OK (explicit)"
            suggestion = ""
        elif final_name == lookup_key and has_major_lookup:
            role = "lookup_key_for_school"
            included = False
            flag = "OK (mapped to school)"
            suggestion = "已自动用于 major_to_school 映射为 demo_school；若也想直接按专业分组，请显式加入 POP_COLUMNS。"
        elif final_name in _AUXILIARY_CANONICAL_COLS:
            role = "auxiliary_for_derived"
            included = False
            flag = "OK (auxiliary)"
            suggestion = "可用于 POP_DERIVED 构造派生分组。"
        else:
            role = "ignored"
            included = False
            flag = "INFO: NOT_SELECTED"
            suggestion = f"未自动纳入分组；如需按 {col!r} 对比，请将其加入 0_2population.py 的 POP_RENAME 与 POP_COLUMNS。"

        audit_rows.append({
            "raw_column": col,
            "detected_role": role,
            "renamed_to": final_name,
            "included_in_pop_columns": included,
            "unique_n": uniq_n,
            "sample_values": _sample_values(df[col]),
            "flag": flag,
            "suggestion": suggestion,
        })

    return target_key, effective_rename, effective_columns, pd.DataFrame(audit_rows)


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
    out = roster.copy()
    out.columns = [str(c).strip() for c in out.columns]
    lookup_key = str(lookup_key or "curriculum").strip()

    merged_lookup, major_sources_df = load_merged_major_lookup(
        project_lookup_df=lookup,
        project_lookup_label=lookup_label,
        lookup_key=lookup_key,
        use_builtin=use_builtin_major_map,
    )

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
    if eff_key not in out.columns:
        raise ValueError(
            f"名册中找不到主键 POP_KEY={eff_key!r}；请在 src/0.setup/0_2population.py 核对 POP_KEY 与 POP_RENAME"
            f"（当前名册列：{list(out.columns)}）。"
        )

    cols = list(dict.fromkeys(eff_columns or []))
    if eff_key in cols:
        raise ValueError(
            f"POP_COLUMNS 不应包含主键 {eff_key!r}（主键仅用于合并，不应转为 demo_{eff_key} 分组）；"
            "请从 src/0.setup/0_2population.py 的 POP_COLUMNS 中移除该字段。"
        )

    unmapped_rows = []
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
                    "action": "核对 guessed_school 后，直接复制前两列粘贴到 local_overrides/major_to_school.xlsx（或 helperfunction/0.setup/major_to_school.csv）并重跑。",
                })

        if not major_sources_df.empty:
            cov_rate = (mapped_curr_rows / total_curr_rows) if total_curr_rows else 1.0
            major_sources_df = pd.concat(
                [
                    major_sources_df,
                    pd.DataFrame([{
                        "priority": "Summary",
                        "layer": "Coverage Check",
                        "location": f"{mapped_curr_rows}/{total_curr_rows} students ({cov_rate:.1%}), unmapped_unique_majors={len(unmapped_rows)}",
                        "active": True,
                        "mapping_count": len(known_map),
                        "notes": "全部专业已覆盖" if not unmapped_rows else "请打开 Unmapped_Majors 页签复制前两列补入 major_to_school 文件",
                    }]),
                ],
                ignore_index=True,
            )
        out = out.drop(columns=["_lookup_join_key"])
    elif lookup is not None and lookup_key not in out.columns:
        raise ValueError(
            f"名册中找不到对照键 LOOKUP_KEY={lookup_key!r}；请检查 POP_RENAME 与 LOOKUP_KEY。"
        )

    unmapped_majors_df = pd.DataFrame(
        unmapped_rows,
        columns=[lookup_key, "guessed_school", "confidence", "match_basis", "student_count", "action"],
    )

    for name, transform in (derived or {}).items():
        out[name] = transform(out)

    missing_cols = [c for c in cols if c not in out.columns]
    if missing_cols:
        raise ValueError(
            f"名册中找不到 POP_COLUMNS 指定的列：{missing_cols}；"
            f"请检查 src/0.setup/0_2population.py 的 POP_RENAME / LOOKUP_FILE / POP_DERIVED"
            f"（可用列：{list(out.columns)}）。"
        )

    out = out.loc[:, [eff_key, *cols]].copy()
    replacements = replacements or {}
    for col in cols:
        out[col] = out[col].map(_clean_text_cell)
        rules = {**(DEFAULT_POP_VALUES.get(col, {}) if use_defaults else {}), **replacements.get(col, {})}
        if rules:
            out[col] = out[col].replace(rules)
    pop_df = out.rename(columns={c: "demo_" + c for c in cols})
    return pop_df, eff_key, col_audit_df, unmapped_majors_df, major_sources_df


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
    pop_df, _, _, _, _ = prepare_population_with_audit(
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
            f"POP_FILE='auto' 在 data/ 下检测到多个疑似名册文件：{candidates}；"
            "请在 src/0.setup/0_2population.py 明确填写 POP_FILE 文件名（或设 None 跳过）。"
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
    """由项目 src/2.add_var/2.1_1pop_gp.py 调用。p 为本次项目状态。"""
    pop_file = getattr(p, "POP_FILE", None)
    auto_discovered_pop = False
    if isinstance(pop_file, str) and pop_file.strip().lower() == "auto":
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
        p.POP_FILE = pop_file
        auto_discovered_pop = bool(pop_file)
    if not pop_file:
        return

    lookup_file = getattr(p, "LOOKUP_FILE", None)
    lookup = p.read(lookup_file) if lookup_file else None
    auto_detect = getattr(p, "AUTO_DETECT_POP", AUTO_DETECT_POP)
    use_builtin_major = getattr(p, "USE_BUILTIN_MAJOR_MAP", USE_BUILTIN_MAJOR_MAP)
    ppid_pattern = getattr(p, "PPID_VALUE_PATTERN", PPID_VALUE_PATTERN)

    pop_df, eff_key, col_audit_df, unmapped_df, sources_df = prepare_population_with_audit(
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

    p.POP_KEY = eff_key
    prep_path = p.PROJECT / "data" / "2.1_1_0pop_prep.xlsx"
    _save_multi_sheet_excel(
        prep_path,
        {
            "Column_Auto_Detect": col_audit_df,
            "Unmapped_Majors": unmapped_df,
            "Active_Major_Sources": sources_df,
        },
    )
    p.pop_prep = col_audit_df
    p.unmapped_majors = unmapped_df
    p.pop = p.record("2.1_1pop_gp.csv", pop_df)

    demo_cols = [c.removeprefix("demo_") for c in pop_df.columns if c.startswith("demo_")]
    notes = []
    if auto_discovered_pop:
        notes.append(f"自动发现名册: {pop_file}")
    if not getattr(p, "POP_COLUMNS", None) and demo_cols:
        notes.append(f"自动识别分组: {', '.join(demo_cols)}")
    if not unmapped_df.empty:
        notes.append(
            f"发现 {len(unmapped_df)} 个未映射专业(含猜测学院) -> 详见 data/2.1_1_0pop_prep.xlsx [Unmapped_Majors]"
        )
    if notes:
        print(f" [{'；'.join(notes)}]", end="", flush=True)
