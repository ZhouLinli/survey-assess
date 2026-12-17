from collections import Counter, defaultdict
from datetime import date
from difflib import SequenceMatcher, get_close_matches
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import pandas as pd

from helperfunction import (
    AUTO_APPEND_MAJOR_MAP,
    AUTO_APPEND_USE_GUESSED_IMMEDIATELY,
    AUTO_DETECT_POP,
    DEFAULT_POP_VALUES,
    INCLUDE_PROGRAM_GROUP,
    POP_AUTO_RENAME_PATTERNS,
    PPID_VALUE_PATTERN,
    PROGRAM_GROUP_MIN_N,
    STRICT_INSTITUTIONAL_SCHOOLS,
    USE_BUILTIN_MAJOR_MAP,
    USE_POP_DEFAULTS,
    detect_ppid_column,
    email_keys,
    find_local_major_to_school_path,
    get_local_overrides_dir,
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
    ("Non Matriculated", r"(?i)\b(?:non[\s-]*matric(?:ulated)?|non[\s-]*degree|visiting|lifelong\s*learning|audit|village)\b"),
    ("Undeclared", r"(?i)\b(?:undeclared|undecided|exploratory|general\s*studies|open\s*option|unassigned)\b"),
    ("Fashion", r"(?i)\b(?:fashion|apparel|merchandising|textile|couture|styling|garment|retail\s*buying)\b"),
    ("Business", r"(?i)\b(?:account(?:ing|ancy)|business|buisness|buissness|finance|financial|marketing|management|managment|econom(?:ics|y)|entrepreneur|entreprenuer|supply\s*chain|hospitality|event(?:s)?\s*(?:management|planner)|resort|casino|tourism|sport(?:s)?\s*management|esports?|gaming\s*management|sales|human\s*resource|real\s*estate|mba|actuarial|commerce|operations)\b"),
    ("Communication", r"(?i)\b(?:communicat(?:ion|ions)|comm\b|journalis(?:m|t)|media|film|cinema|broadcast|public\s*relations|advertising|digital\s*media|television|radio|video\s*production|graphic(?:s)?\s*design|interactive\s*design|industrial\s*design|entertainment)\b"),
    ("Engineering", r"(?i)\b(?:engineer(?:ing)?|computer\s*science|comput(?:ing|er)|software|cyber(?:security)?|data\s*(?:science|analytics)|information\s*(?:systems?|technology)|robotics|mechatronics|electrical|mechanical|civil|chemical|aerospace|biomedical\s*eng|industrial\s*eng|bioinformatics|artificial\s*intelligence|applied\s*math(?:ematics)?|math(?:ematics)?|statist|biolog|biochem|forensic|neuroscience|nueroscience|environmental)\b"),
    ("Health Sciences", r"(?i)\b(?:nurs(?:ing|e)|health|medic(?:al|ine)|pharmac(?:y|ology)|parmaceu|physical\s*therapy|occupational\s*therapy|physician\s*assistant|kinesiology|exercise|excerise|athletic\s*training|nutrition|dietetics|dental|radiolog|respiratory|speech[\s-]*language|audiology|public\s*health|community\s*health|clinical|pre-?med|pre-?dental|pre-?vet|surgical|prosthetic|orthotic|biomedical\s*science|biomed)\b"),
    ("Education", r"(?i)\b(?:education|early\s*(?:childhood|ed)|elementary\s*ed|secondary\s*ed|teaching|teacher|pedagogy|curriculum\s*(?:&|and)\s*instruction|instruction\s*and\s*curriculum|child\s*development|special\s*ed|school\s*counseling)\b"),
    ("Law & Public Policy", r"(?i)\b(?:criminal\s*justice|criminaljustice|criminology|crime|law|legal|pre-?law|paralegal|public\s*policy|public\s*affairs|public\s*administration|international\s*affairs|diplomacy|urban\s*planning|human\s*rights)\b"),
    ("Social Work", r"(?i)\b(?:psycholog|pyscholog|phycog|physcholog|social\s*work|msw|bsw|human\s*services|sociolog|anthropolog)\b"),
    ("Arts & Sciences", r"(?i)\b(?:chemistr|physics|history|english|literature|writing|philosoph|religio|theolog|political\s*science|government|international\s*(?:relations|studies)|global\s*studies|music|art\b|arts|fine\s*art|studio\s*art|theat(?:er|re)|dance|language|spanish|french|german|chinese|japanese|classics|linguist|geolog|geograph|cognitive|molecular|astrophys|astronomy|liberal\s*(?:arts|studies)|interdisciplinary|individualized|architecture|humanities)\b"),
)

_UNKNOWN_SCHOOL = "Unknown (please review)"


def _is_placeholder_school(val) -> bool:
    """Return True if a school cell is an unresolved placeholder (must not leak into demo_school or allowed_schools)."""
    if pd.isna(val):
        return True
    s = str(val).strip().lower()
    return s in {"", "unknown", "unknown (please review)", "tbd", "needs review", "unmapped", "none", "n/a", "na"}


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
    stop = {
        "of", "and", "in", "the", "for", "with", "ba", "bs", "bfa", "bba", "ms", "ma", "phd",
        "major", "program", "studies", "science", "sciences", "track", "concentration",
        "option", "bachelors", "completion", "general", "applied",
    }
    toks = re.findall(r"[a-z0-9]+", str(text).lower())
    return {t for t in toks if len(t) >= 2 and t not in stop}


def _align_to_preferred_school(school: str, preferred_schools, strict_only: bool = False) -> str | None:
    """Align a canonical heuristic school name to the institution's preferred school vocabulary."""
    s = str(school or "").strip()
    if not s:
        return None if strict_only else ""
    if not preferred_schools:
        return None if strict_only else s
    s_low = s.lower()
    for ps in preferred_schools:
        ps_clean = str(ps).strip()
        if ps_clean and ps_clean.lower() == s_low:
            return ps_clean
    # Singular/plural match (e.g. "Health Sciences" <-> "Health Science")
    s_sing = s_low.rstrip("s")
    for ps in preferred_schools:
        ps_clean = str(ps).strip()
        if ps_clean and ps_clean.lower().rstrip("s") == s_sing:
            return ps_clean
    for ps in preferred_schools:
        ps_clean = str(ps).strip()
        if not ps_clean:
            continue
        ps_low = ps_clean.lower()
        if s_low in ps_low or ps_low in s_low or any(
            w in ps_low for w in re.findall(r"[a-z]+", s_low) if len(w) >= 4 and w not in {"school", "college", "division", "unit", "science", "sciences", "studies"}
        ):
            return ps_clean
    return None if strict_only else s


def _build_heuristic_to_school_router(known_map: dict[str, str], allowed_schools: set[str]) -> dict[str, str]:
    """Learn how generic discipline clusters map to this institution's exact school names from existing entries."""
    votes: dict[str, Counter] = defaultdict(Counter)
    for major_k, sch_v in (known_map or {}).items():
        sch_clean = str(sch_v or "").strip()
        if not sch_clean or (allowed_schools and sch_clean not in allowed_schools):
            continue
        for heur_name, pat in _SCHOOL_HEURISTICS:
            if re.search(pat, str(major_k)):
                votes[heur_name][sch_clean] += 1
    router = {}
    for heur_name, counter in votes.items():
        if counter:
            router[heur_name] = counter.most_common(1)[0][0]
    return router


def guess_school_for_major(
    major: str,
    known_map: dict[str, str] | None = None,
    preferred_schools=(),
    allowed_schools=None,
) -> tuple[str, str, str]:
    """Guess the target school for an unmapped major.

    When `allowed_schools` is provided (strict institutional vocabulary mode), guesses are strictly
    constrained to ONLY the institution's valid school names (or 'Unknown (please review)') — never
    inventing external school names that do not exist at the institution.
    Returns `(guessed_school, confidence, match_basis)`.
    """
    raw = str(major or "").strip()
    if not raw:
        return "", "none", "empty"
    low = raw.lower()

    known_map = known_map or {}
    allowed_list = list(dict.fromkeys(str(v).strip() for v in (allowed_schools or ()) if str(v).strip()))
    allowed_set = set(allowed_list)
    strict_mode = bool(allowed_set)

    pref_list = list(dict.fromkeys(str(v).strip() for v in (preferred_schools or ()) if str(v).strip()))
    if strict_mode:
        pref_list = [p for p in pref_list if p in allowed_set] or allowed_list
    all_schools = pref_list + sorted(
        {str(v).strip() for v in known_map.values() if str(v).strip() and str(v).strip() not in pref_list and (not strict_mode or str(v).strip() in allowed_set)}
    )

    # 1) Match against existing mapped curricula (substring, token overlap, sequence similarity)
    if known_map:
        best_school, best_score, best_ref = None, 0.0, ""
        m_toks = _tokenize_major(low)
        for k_major, k_school in known_map.items():
            sch_clean = str(k_school or "").strip()
            if not sch_clean or (strict_mode and sch_clean not in allowed_set):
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
                best_school, best_score, best_ref = sch_clean, score, str(k_major).strip()
        sim_thresh = 0.65 if strict_mode else 0.72
        if best_school and best_score >= sim_thresh:
            conf = "high" if best_score >= 0.82 else "medium"
            aligned = best_school if strict_mode else (_align_to_preferred_school(best_school, pref_list) or best_school)
            return aligned, conf, f"similar to mapped major {best_ref!r} ({best_score:.0%})"

    # 2) Discipline keyword heuristics routed dynamically to the institution's own school vocabulary
    router = _build_heuristic_to_school_router(known_map, allowed_set) if strict_mode else {}
    for canonical_school, pattern in _SCHOOL_HEURISTICS:
        if re.search(pattern, raw):
            if strict_mode:
                routed = router.get(canonical_school) or _align_to_preferred_school(canonical_school, allowed_list, strict_only=True)
                if routed and routed in allowed_set:
                    return routed, "medium", f"institutional discipline heuristic ({canonical_school} -> {routed})"
            else:
                aligned = _align_to_preferred_school(canonical_school, all_schools, strict_only=False)
                return aligned or canonical_school, "medium", f"keyword heuristic ({canonical_school})"

    return _UNKNOWN_SCHOOL, "low", "no match in institutional vocabulary — review manually"


def guess_program_group_for_major(
    major: str,
    guessed_school: str,
    known_pg_map: dict[str, tuple[str, str]] | None = None,
) -> str:
    """Guess a sub-school `program_group` constrained to the groups already observed under `guessed_school`."""
    if not guessed_school or guessed_school == _UNKNOWN_SCHOOL or not known_pg_map:
        return ""
    raw = str(major or "").strip().lower()
    m_toks = _tokenize_major(raw)

    # Candidate pairs (curriculum, program_group) belonging to guessed_school
    candidates = [
        (str(k).strip().lower(), str(pg).strip())
        for k, (sch, pg) in known_pg_map.items()
        if str(sch).strip() == str(guessed_school).strip() and str(pg).strip()
    ]
    if not candidates:
        return str(guessed_school).strip()

    unique_pgs = list(dict.fromkeys(pg for _, pg in candidates))
    if len(unique_pgs) == 1:
        return unique_pgs[0]

    # 1) High-confidence direct/token similarity against curricula within the same school
    best_pg, best_score = "", 0.0
    for k_low, pg in candidates:
        k_toks = _tokenize_major(k_low)
        if (len(k_low) >= 4 and k_low in raw) or (len(raw) >= 4 and raw in k_low):
            score = 0.90
        elif m_toks and k_toks and (m_toks & k_toks):
            tok_overlap = len(m_toks & k_toks) / max(1, len(m_toks | k_toks))
            seq = SequenceMatcher(None, raw, k_low).ratio()
            score = 0.70 * tok_overlap + 0.30 * seq + 0.25
        else:
            score = SequenceMatcher(None, raw, k_low).ratio() * 0.65
        if score > best_score:
            best_score, best_pg = score, pg
    if best_pg and best_score >= 0.60:
        return best_pg

    # 2) Discipline heuristic routing within the same school's program_groups
    pg_votes: dict[str, Counter] = defaultdict(Counter)
    for k_low, pg in candidates:
        for heur_name, pat in _SCHOOL_HEURISTICS:
            if re.search(pat, k_low):
                pg_votes[heur_name][pg] += 1
    for heur_name, pat in _SCHOOL_HEURISTICS:
        if re.search(pat, raw) and pg_votes.get(heur_name):
            return pg_votes[heur_name].most_common(1)[0][0]

    if best_pg and best_score >= 0.35:
        return best_pg

    # 3) Most frequent program_group under this school
    return Counter(pg for _, pg in candidates).most_common(1)[0][0]


def _normalize_lookup_frame(df: pd.DataFrame, lookup_key: str) -> pd.DataFrame:
    """Normalize a major-to-school lookup table while preserving optional `program_group`, `school_num`, `review_status`, and audit cols."""
    m = df.copy()
    m.columns = [str(c).strip() for c in m.columns]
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
            key_col, school_col = m.columns[0], m.columns[1]
        else:
            raise ValueError(f"Major lookup table must include {lookup_key!r} and 'school' columns (found: {list(m.columns)}).")

    pg_col = (
        col_low.get("program_group")
        or col_low.get("discipline")
        or col_low.get("discipline_group")
        or col_low.get("sub_school")
        or col_low.get("program_cluster")
    )
    snum_col = col_low.get("school_num")
    rev_col = col_low.get("review_status")
    notes_col = col_low.get("notes") or col_low.get("note")

    raw_school = m[school_col].map(_clean_text_cell)
    clean_school = raw_school.map(lambda v: pd.NA if _is_placeholder_school(v) else v)
    raw_pg = m[pg_col].map(_clean_text_cell) if pg_col else pd.Series([pd.NA] * len(m), index=m.index)
    clean_pg = raw_pg.map(lambda v: pd.NA if _is_placeholder_school(v) else v)

    out = pd.DataFrame({
        lookup_key: m[key_col].map(_clean_text_cell),
        "school": clean_school,
        "program_group": clean_pg,
        "school_num": pd.to_numeric(m[snum_col], errors="coerce") if snum_col else pd.NA,
        "review_status": m[rev_col].map(_clean_text_cell) if rev_col else pd.NA,
        "notes": m[notes_col].map(_clean_text_cell) if notes_col else pd.NA,
    })
    # Retain placeholder rows (with school=NA) so Needs Review alerts stay active while preventing fake school bars
    out = out.dropna(subset=[lookup_key]).reset_index(drop=True)
    return out


def _is_comprehensive_institutional_map(df: pd.DataFrame) -> bool:
    if df is None or df.empty:
        return False
    n_rows = len(df)
    n_schools = int(df["school"].dropna().astype(str).nunique())
    has_review = "review_status" in df.columns and df["review_status"].notna().any()
    return bool(n_rows >= 10 or n_schools >= 3 or has_review)


def load_merged_major_lookup(
    project_lookup_df: pd.DataFrame | None = None,
    project_lookup_label: str | None = None,
    lookup_key: str = "curriculum",
    use_builtin: bool = USE_BUILTIN_MAJOR_MAP,
    strict_institutional_schools=STRICT_INSTITUTIONAL_SCHOOLS,
) -> tuple[pd.DataFrame | None, pd.DataFrame]:
    """Merge 3-layer major-to-school lookup: Project LOOKUP_FILE > local_overrides/major_to_school > built-in CSV.

    In strict institutional mode (automatic when an institutional map is comprehensive, or when
    `STRICT_INSTITUTIONAL_SCHOOLS = True`), skips Layer 3 generic built-in CSV so external school
    names never leak into institutional reporting, and attaches `allowed_schools` to `combined.attrs`.
    """
    layers = []
    source_rows = []
    inst_frames = []
    writable_map_path = None

    if project_lookup_df is not None:
        norm_df = _normalize_lookup_frame(project_lookup_df, lookup_key)
        layers.append(("1_project", norm_df))
        inst_frames.append(norm_df)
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

    local_df, local_path = (load_local_major_to_school() if use_builtin else (None, None))
    if local_path is not None:
        writable_map_path = Path(local_path)
    if use_builtin:
        if local_df is not None and not local_df.empty:
            norm_local = _normalize_lookup_frame(local_df, lookup_key)
            layers.append(("2_local", norm_local))
            inst_frames.append(norm_local)
            source_rows.append({
                "priority": "2",
                "layer": "Institutional local_overrides/major_to_school",
                "location": str(local_path),
                "active": True,
                "mapping_count": len(norm_local),
                "notes": "Persistent institutional major-to-school map (gitignored; auto-loaded & append-only)",
            })
        else:
            source_rows.append({
                "priority": "2",
                "layer": "Institutional local_overrides/major_to_school",
                "location": "(not present — create local_overrides/major_to_school.xlsx to persist institutional majors)",
                "active": False,
                "mapping_count": 0,
                "notes": "Unmapped majors auto-append here when AUTO_APPEND_MAJOR_MAP = True",
            })

    inst_combined = pd.concat(inst_frames, ignore_index=True) if inst_frames else pd.DataFrame(columns=[lookup_key, "school"])
    if isinstance(strict_institutional_schools, str) and strict_institutional_schools.strip().lower() == "auto":
        strict_active = _is_comprehensive_institutional_map(inst_combined)
    else:
        strict_active = bool(strict_institutional_schools) and (not inst_combined.empty)

    if use_builtin:
        builtin_df, builtin_path = load_builtin_major_to_school()
        if strict_active:
            source_rows.append({
                "priority": "3 (Baseline)",
                "layer": "Package Built-In major_to_school.csv",
                "location": str(builtin_path or "(built-in)"),
                "active": False,
                "mapping_count": 0,
                "notes": "Skipped because strict institutional school vocabulary is active (prevents external school names)",
            })
        elif builtin_df is not None and not builtin_df.empty:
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

    allowed_schools = (
        sorted(inst_combined["school"].dropna().astype(str).str.strip().unique().tolist())
        if strict_active
        else []
    )
    combined.attrs["strict_institutional"] = strict_active
    combined.attrs["allowed_schools"] = allowed_schools
    combined.attrs["writable_map_path"] = str(writable_map_path) if writable_map_path else ""
    return combined, pd.DataFrame(source_rows)


def append_unmapped_majors_to_map(
    target_path: Path,
    unmapped_df: pd.DataFrame,
    *,
    lookup_key: str = "curriculum",
    project_name: str = "",
    today_str: str | None = None,
) -> tuple[int, str]:
    """Strictly append-only writer for institutional `local_overrides/major_to_school.xlsx` (or `.csv`).

    Best-practice guarantees:
    1. NEVER overwrites or modifies any existing `curriculum` row (deduplicated case-insensitively).
    2. Preserves all extra sheets (such as `School_Reference`) and user edits.
    3. Appends new rows with `school`, `program_group`, `school_num`, `review_status='Needs Review'`,
       `added_date`, `added_by_project`, and `notes` for transparent human sign-off.
    4. Writes atomically via temp file + `os.replace`, catching Excel file locks gracefully.
    """
    if unmapped_df is None or unmapped_df.empty or target_path is None:
        return 0, ""

    target_path = Path(target_path)
    today_s = today_str or date.today().strftime("%Y-%m-%d")
    proj_lbl = str(project_name or "survey_run").strip()

    extra_sheets: dict[str, pd.DataFrame] = {}
    main_sheet_name = "Major_To_School"
    existing_df = None

    if target_path.is_file():
        if target_path.suffix.lower() == ".csv":
            existing_df = pd.read_csv(target_path, dtype=str, keep_default_na=False)
        else:
            xl = pd.ExcelFile(target_path)
            main_sheet_name = xl.sheet_names[0]
            existing_df = pd.read_excel(target_path, sheet_name=main_sheet_name, dtype=object)
            for sh in xl.sheet_names[1:]:
                extra_sheets[sh] = pd.read_excel(target_path, sheet_name=sh, dtype=object)

    if existing_df is None or existing_df.empty:
        existing_df = pd.DataFrame(
            columns=[lookup_key, "school", "program_group", "school_num", "review_status", "added_date", "added_by_project", "notes"]
        )
    else:
        existing_df = existing_df.copy()
        existing_df.columns = [str(c).strip() for c in existing_df.columns]

    # Identify key column and school_num lookup from existing table
    col_low = {c.lower(): c for c in existing_df.columns}
    key_col = col_low.get(lookup_key.lower()) or col_low.get("curriculum") or existing_df.columns[0]
    school_col = col_low.get("school") or (existing_df.columns[1] if len(existing_df.columns) > 1 else "school")

    # Ensure standard audit columns exist without disturbing existing column order
    for audit_col in ("program_group", "school_num", "review_status", "added_date", "added_by_project", "notes"):
        if audit_col not in existing_df.columns and audit_col not in col_low:
            existing_df[audit_col] = pd.NA

    existing_keys = set(email_keys(existing_df[key_col], local_part=False).dropna().tolist())

    school_to_num = {}
    if "school_num" in existing_df.columns and school_col in existing_df.columns:
        for sc, sn in zip(existing_df[school_col], existing_df["school_num"]):
            if pd.notna(sc) and pd.notna(sn) and str(sc).strip():
                try:
                    school_to_num[str(sc).strip()] = int(float(sn))
                except (TypeError, ValueError):
                    pass

    new_records = []
    for _, row in unmapped_df.iterrows():
        curr_val = str(row.get(lookup_key, row.iloc[0])).strip()
        if not curr_val:
            continue
        norm_k = email_keys(pd.Series([curr_val]), local_part=False).iloc[0]
        if pd.isna(norm_k) or norm_k in existing_keys:
            continue
        existing_keys.add(norm_k)

        g_school = str(row.get("guessed_school", _UNKNOWN_SCHOOL)).strip() or _UNKNOWN_SCHOOL
        g_pg = str(row.get("guessed_program_group", "")).strip() if pd.notna(row.get("guessed_program_group", "")) else ""
        conf = str(row.get("confidence", "")).strip()
        basis = str(row.get("match_basis", "")).strip()
        cnt = row.get("student_count", "")
        cnt_txt = f"n={int(cnt)}" if pd.notna(cnt) and str(cnt).strip() != "" else ""
        detail_bits = ", ".join(x for x in (cnt_txt, f"confidence={conf}" if conf else "", basis) if x)
        note_str = f"Auto-added {today_s} from {proj_lbl}" + (f" ({detail_bits})" if detail_bits else "")

        rec = {col: pd.NA for col in existing_df.columns}
        rec[key_col] = curr_val
        rec[school_col] = g_school
        if "program_group" in rec:
            rec["program_group"] = g_pg or (g_school if g_school != _UNKNOWN_SCHOOL else "")
        if "school_num" in rec and g_school in school_to_num:
            rec["school_num"] = school_to_num[g_school]
        if "review_status" in rec:
            rec["review_status"] = "Needs Review"
        if "added_date" in rec:
            rec["added_date"] = today_s
        if "added_by_project" in rec:
            rec["added_by_project"] = proj_lbl
        if "notes" in rec:
            rec["notes"] = note_str
        new_records.append(rec)

    if not new_records:
        return 0, ""

    updated_df = pd.concat([existing_df, pd.DataFrame(new_records)], ignore_index=True)
    target_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        with NamedTemporaryFile(dir=target_path.parent, suffix=target_path.suffix or ".xlsx", delete=False) as f:
            temp = Path(f.name)
        try:
            if target_path.suffix.lower() == ".csv":
                updated_df.to_csv(temp, index=False, encoding="utf-8-sig")
            else:
                from openpyxl.styles import Alignment, Font, PatternFill
                from openpyxl.utils import get_column_letter

                with pd.ExcelWriter(temp, engine="openpyxl") as writer:
                    updated_df.to_excel(writer, sheet_name=main_sheet_name[:31], index=False)
                    for sh_name, sh_frame in extra_sheets.items():
                        sh_frame.to_excel(writer, sheet_name=sh_name[:31], index=False)

                    hdr_fill = PatternFill(start_color="13294B", end_color="13294B", fill_type="solid")
                    hdr_font = Font(color="FFFFFF", bold=True)
                    warn_fill = PatternFill(start_color="FFF3CD", end_color="FFF3CD", fill_type="solid")

                    ws = writer.sheets[main_sheet_name[:31]]
                    ws.freeze_panes = "A2"
                    ws.auto_filter.ref = ws.dimensions
                    for c_idx, col_name in enumerate(updated_df.columns, start=1):
                        cell = ws.cell(row=1, column=c_idx)
                        cell.fill = hdr_fill
                        cell.font = hdr_font
                        cell.alignment = Alignment(horizontal="center", vertical="center")
                        width = max([len(str(col_name))] + [len(str(v)) for v in updated_df[col_name].head(60).tolist()])
                        ws.column_dimensions[get_column_letter(c_idx)].width = min(max(width + 3, 14), 56)
                    if "review_status" in updated_df.columns:
                        rs_col = list(updated_df.columns).index("review_status") + 1
                        for r_idx in range(2, len(updated_df) + 2):
                            if str(ws.cell(row=r_idx, column=rs_col).value).strip().lower() == "needs review":
                                for c_idx in range(1, len(updated_df.columns) + 1):
                                    ws.cell(row=r_idx, column=c_idx).fill = warn_fill
            os.replace(temp, target_path)
        finally:
            temp.unlink(missing_ok=True)
    except PermissionError:
        return 0, f"Could not auto-append to {target_path.name} (file is open/locked in Excel; close it and re-run)."
    return len(new_records), ""


def _apply_program_group_small_n_rollup(df: pd.DataFrame, min_n: int | None) -> pd.DataFrame:
    """Roll up small sub-school `program_group` buckets (< min_n) into '{school} - Other' when a school has >=2 sub-groups."""
    if not min_n or int(min_n) <= 1 or "program_group" not in df.columns or "school" not in df.columns:
        return df
    out = df.copy()
    threshold = int(min_n)
    valid_mask = out["school"].notna() & out["program_group"].notna()
    for sch, grp in out.loc[valid_mask].groupby("school", sort=False):
        vc = grp["program_group"].value_counts()
        if len(vc) < 2:
            continue
        small_pgs = [pg for pg, cnt in vc.items() if int(cnt) < threshold]
        if small_pgs and len(small_pgs) < len(vc):
            idx_to_fold = grp.index[grp["program_group"].isin(small_pgs)]
            out.loc[idx_to_fold, "program_group"] = f"{sch} - Other"
    return out


def _detect_ppid_by_position(df: pd.DataFrame, pattern: str, skip_indices: set[int]) -> int | None:
    if not pattern:
        return None
    regex = re.compile(pattern)
    for idx in range(df.shape[1]):
        if idx in skip_indices:
            continue
        s = df.iloc[:, idx].dropna().astype(str).str.strip()
        s = s[s != ""]
        if len(s) >= 2 and s.map(lambda v: bool(regex.match(v))).mean() >= 0.80:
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
    has_program_group_lookup: bool = False,
    lookup_key: str = "curriculum",
) -> tuple[str, dict, list[str], pd.DataFrame]:
    df = roster.copy()
    raw_cols = [str(c).strip() for c in df.columns]
    df.columns = raw_cols

    explicit_rename = {str(k).strip(): str(v).strip() for k, v in (pop_rename or {}).items()}
    effective_rename = dict(explicit_rename)

    raw_pop_key = str(pop_key).strip() if pop_key is not None else ""
    target_key = "ppid" if (not raw_pop_key or raw_pop_key.lower() == "auto") else raw_pop_key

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

    auto_renamed_indices: dict[int, str] = {}
    semantic_skipped_reason: dict[int, str] = {}
    claimed_canonicals: dict[str, str] = {}

    for idx, col in enumerate(raw_cols):
        if idx == key_source_idx:
            claimed_canonicals[target_key.lower()] = col
        elif col in explicit_rename:
            claimed_canonicals[explicit_rename[col].lower()] = col

    if auto_detect:
        for idx, col in enumerate(raw_cols):
            if idx == key_source_idx or col in explicit_rename or _PII_BLOCKLIST_RE.search(col):
                continue
            c_low = col.lower()
            for canonical, _ in POP_AUTO_RENAME_PATTERNS:
                if c_low == canonical.lower():
                    if canonical.lower() in claimed_canonicals:
                        semantic_skipped_reason[idx] = f"Canonical name {canonical!r} already claimed by {claimed_canonicals[canonical.lower()]!r}; kept original header to avoid collision"
                    else:
                        if col != canonical:
                            effective_rename[col] = canonical
                        auto_renamed_indices[idx] = canonical
                        claimed_canonicals[canonical.lower()] = col
                    break

        occupied_final_names = {effective_rename.get(c, c).lower() for c in raw_cols} | set(claimed_canonicals.keys())
        for idx, col in enumerate(raw_cols):
            if idx == key_source_idx or col in explicit_rename or idx in auto_renamed_indices or _PII_BLOCKLIST_RE.search(col):
                continue
            for canonical, pat in POP_AUTO_RENAME_PATTERNS:
                if re.search(pat, col):
                    if canonical.lower() in occupied_final_names:
                        winner = claimed_canonicals.get(canonical.lower(), canonical)
                        semantic_skipped_reason[idx] = f"Also matches {canonical!r}, already claimed by {winner!r}; skipped auto-rename to avoid collision"
                    else:
                        if col != canonical:
                            effective_rename[col] = canonical
                        auto_renamed_indices[idx] = canonical
                        claimed_canonicals[canonical.lower()] = col
                        occupied_final_names.add(canonical.lower())
                    break

    final_names_by_idx = [effective_rename.get(col, col) for col in raw_cols]
    final_counts = Counter(final_names_by_idx)
    dup_final_names = {name for name, cnt in final_counts.items() if cnt > 1}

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
        if has_program_group_lookup and lookup_key in final_names_by_idx and "program_group" not in auto_picked:
            auto_picked.append("program_group")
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

    audit_rows = []
    for idx, col in enumerate(raw_cols):
        series = df.iloc[:, idx]
        final_name = final_names_by_idx[idx]
        is_pii = bool(_PII_BLOCKLIST_RE.search(col))
        uniq_n = int(series.dropna().astype("string").str.strip().replace("", pd.NA).dropna().nunique())
        sev = 2
        if final_name in dup_final_names:
            role, included, flag, sev = "duplicate_collision", final_name in effective_columns, f"ERROR: DUPLICATE_POP_COLUMN ({final_name})", 0
            suggestion = f"Step 1 [OPEN]: data/2.1_1_0pop_prep.xlsx ({final_counts[final_name]} columns collide on {final_name!r}). Step 2 [EDIT]: Remove duplicate raw headers or map only one column to {final_name!r} in POP_RENAME (src/0.setup/0_2population.py). Step 3 [RERUN]: survey run --through 2."
        elif idx == key_source_idx:
            role, included, flag, suggestion = "ppid_key", False, f"OK ({key_detect_reason})", ""
        elif is_pii and final_name not in effective_columns:
            role, included, flag, suggestion = "skipped_pii", False, "OK (PII skipped)", "Direct PII column auto-skipped; excluded from demographic breakouts."
        elif final_name in effective_columns:
            role = "auto_demo" if (auto_cols_mode or idx in auto_renamed_indices) else "explicit_pop_col"
            included, flag, suggestion = True, ("OK (auto-detected)" if (auto_cols_mode or idx in auto_renamed_indices) else "OK (explicit)"), ""
        elif final_name == lookup_key and has_major_lookup:
            role, included, flag = "lookup_key_for_school", False, "OK (mapped to school)"
            suggestion = "Used to map demo_school (and demo_program_group) via major_to_school. To also group directly by major: Step 1 [EDIT]: src/0.setup/0_2population.py -> add to POP_COLUMNS."
        elif final_name in _AUXILIARY_CANONICAL_COLS:
            role, included, flag, suggestion = "auxiliary_for_derived", False, "OK (auxiliary)", "Available for custom derived groupings via POP_DERIVED."
        elif idx in semantic_skipped_reason:
            role, included, flag, sev = "skipped_semantic_duplicate", False, "INFO: DUPLICATE_SEMANTIC_SKIPPED", 1
            suggestion = f"{semantic_skipped_reason[idx]}. To prefer {col!r} instead: Step 1 [EDIT]: src/0.setup/0_2population.py -> map explicitly in POP_RENAME. Step 2 [RERUN]: survey run --through 3."
        else:
            role, included, flag, sev = "ignored", False, "INFO: NOT_SELECTED", 1
            suggestion = f"Not auto-selected. To group by {col!r}: Step 1 [EDIT]: src/0.setup/0_2population.py -> add to POP_RENAME and POP_COLUMNS. Step 2 [RERUN]: survey run --through 3."

        audit_rows.append({
            "col_index": idx + 1, "raw_column": col, "detected_role": role, "renamed_to": final_name,
            "included_in_pop_columns": included, "unique_n": uniq_n, "sample_values": _sample_values(series),
            "flag": flag, "suggestion": suggestion, "_sev": sev,
        })

    from helperfunction import annotate_prep_impacts
    col_audit_df = annotate_prep_impacts(
        pd.DataFrame(audit_rows).sort_values(["_sev", "col_index"], kind="stable").drop(columns="_sev").reset_index(drop=True),
        "2.1_1_0pop_prep.xlsx",
    )
    return target_key, effective_rename, effective_columns, col_audit_df


def _build_diag_df(rows: list[dict]) -> pd.DataFrame:
    from helperfunction import annotate_prep_impacts
    cols = ["check_item", "target", "metric_value", "flag", "suggestion", "impact_if_ignored", "impact_if_fixed"]
    if not rows:
        return pd.DataFrame(columns=cols)
    return annotate_prep_impacts(
        pd.DataFrame(rows).sort_values(["_sev", "check_item", "target"], kind="stable").drop(columns="_sev").reset_index(drop=True),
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
    *,
    strict_institutional_schools=STRICT_INSTITUTIONAL_SCHOOLS,
    auto_append_major_map: bool = AUTO_APPEND_MAJOR_MAP,
    auto_append_use_guessed: bool = AUTO_APPEND_USE_GUESSED_IMMEDIATELY,
    include_program_group: bool = INCLUDE_PROGRAM_GROUP,
    program_group_min_n: int | None = PROGRAM_GROUP_MIN_N,
    project_name: str = "",
    writable_map_override: Path | None = None,
):
    """Dynamic roster detection + constrained institutional major_to_school + append-only auto-growth + two-tier program_group."""
    out = roster.copy()
    raw_cols = [str(c).strip() for c in out.columns]
    out.columns = raw_cols
    lookup_key = str(lookup_key or "curriculum").strip()
    diag_rows: list[dict] = []

    merged_lookup = None
    major_sources_df = pd.DataFrame(columns=["priority", "layer", "location", "active", "mapping_count", "notes"])
    try:
        merged_lookup, major_sources_df = load_merged_major_lookup(
            project_lookup_df=lookup,
            project_lookup_label=lookup_label,
            lookup_key=lookup_key,
            use_builtin=use_builtin_major_map,
            strict_institutional_schools=strict_institutional_schools,
        )
    except Exception as exc:
        diag_rows.append({
            "check_item": "lookup_table_check", "target": str(lookup_label or "LOOKUP_FILE"),
            "metric_value": str(exc), "flag": "ERROR: INVALID_LOOKUP_FILE",
            "suggestion": f"Step 1 [OPEN]: {lookup_label or 'LOOKUP_FILE'} (verify {lookup_key!r} and 'school' headers with no blank header rows). Step 2 [EDIT]: Fix lookup table headers. Step 3 [RERUN]: survey run --through 3.",
            "_sev": 0,
        })

    has_pg_in_lookup = bool(
        include_program_group
        and merged_lookup is not None
        and "program_group" in merged_lookup.columns
        and merged_lookup["program_group"].dropna().astype(str).str.strip().ne("").any()
    )

    eff_key, eff_rename, eff_columns, col_audit_df = auto_detect_population_schema(
        out, pop_key=key, pop_columns=columns, pop_rename=rename,
        ppid_pattern=ppid_pattern, auto_detect=auto_detect, derived=derived,
        has_major_lookup=(merged_lookup is not None and not merged_lookup.empty),
        has_program_group_lookup=has_pg_in_lookup,
        lookup_key=lookup_key,
    )

    out = out.rename(columns=eff_rename)
    col_counts = Counter(out.columns)
    dup_cols = sorted(name for name, cnt in col_counts.items() if cnt > 1)
    if dup_cols:
        for dc in dup_cols:
            sources = col_audit_df.loc[col_audit_df["renamed_to"] == dc, "raw_column"].tolist()
            diag_rows.append({
                "check_item": "duplicate_renamed_columns", "target": dc,
                "metric_value": f"{col_counts[dc]} columns mapped to {dc!r} (from {sources})",
                "flag": "ERROR: DUPLICATE_POP_COLUMN",
                "suggestion": f"Step 1 [OPEN]: data/2.1_1_0pop_prep.xlsx (sheet Column_Auto_Detect) to inspect columns colliding on {dc!r}. Step 2 [EDIT]: Deduplicate raw headers or keep only 1 column mapped to {dc!r} in POP_RENAME (src/0.setup/0_2population.py). Step 3 [RERUN]: survey run --through 2.",
                "_sev": 0,
            })
    else:
        diag_rows.append({"check_item": "duplicate_renamed_columns", "target": "(all roster columns)", "metric_value": f"{len(out.columns)} unique columns", "flag": "OK", "suggestion": "", "_sev": 2})

    if eff_key not in out.columns:
        near = get_close_matches(str(eff_key), list(out.columns), n=3, cutoff=0.35)
        diag_rows.append({
            "check_item": "pop_key_check", "target": str(eff_key), "metric_value": f"missing (available: {list(out.columns)[:8]})",
            "flag": "ERROR: MISSING_POP_KEY",
            "suggestion": f"Step 1 [OPEN]: data/2.1_1_0pop_prep.xlsx (sheet Column_Auto_Detect; closest: {near or list(out.columns)[:4]}). Step 2 [EDIT]: src/0.setup/0_2population.py -> map the roster ID column to {eff_key!r} in POP_RENAME (or update POP_KEY). Step 3 [RERUN]: survey run --through 2.",
            "_sev": 0,
        })
    else:
        diag_rows.append({"check_item": "pop_key_check", "target": str(eff_key), "metric_value": "found", "flag": "OK", "suggestion": "", "_sev": 2})

    cols = list(dict.fromkeys(eff_columns or []))
    if eff_key in cols:
        diag_rows.append({
            "check_item": "pop_columns_check", "target": str(eff_key), "metric_value": f"POP_KEY {eff_key!r} found inside POP_COLUMNS",
            "flag": "ERROR: POP_KEY_IN_POP_COLUMNS",
            "suggestion": f"Step 1 [OPEN]: src/0.setup/0_2population.py. Step 2 [EDIT]: Remove primary key {eff_key!r} from POP_COLUMNS (keys are for joining, not demo_{eff_key} grouping). Step 3 [RERUN]: survey run --through 2.",
            "_sev": 0,
        })

    unmapped_cols_schema = [lookup_key, "guessed_school", "guessed_program_group", "confidence", "match_basis", "student_count", "auto_appended", "action"]
    if any(r["flag"].startswith("ERROR:") for r in diag_rows):
        return None, eff_key, _build_diag_df(diag_rows), col_audit_df, pd.DataFrame(columns=unmapped_cols_schema), major_sources_df

    unmapped_rows: list[dict] = []
    auto_appended_n = 0
    auto_append_target_str = ""

    if merged_lookup is not None and not merged_lookup.empty and lookup_key in out.columns:
        lk = merged_lookup.copy()
        strict_inst = bool(merged_lookup.attrs.get("strict_institutional", False))
        allowed_schools = list(merged_lookup.attrs.get("allowed_schools") or [])

        out["_lookup_join_key"] = email_keys(out[lookup_key], local_part=False)
        lk["_lookup_join_key"] = email_keys(lk[lookup_key], local_part=False)
        known_map = {
            str(k).strip(): str(v).strip()
            for k, v in zip(lk[lookup_key], lk["school"])
            if pd.notna(k) and pd.notna(v) and str(k).strip() and str(v).strip()
        }
        known_pg_map = {
            str(k).strip(): (str(s).strip(), str(pg).strip())
            for k, s, pg in zip(lk[lookup_key], lk["school"], lk["program_group"])
            if pd.notna(k) and pd.notna(s) and pd.notna(pg) and str(pg).strip()
        } if has_pg_in_lookup else {}

        lk_valid = lk.dropna(subset=["_lookup_join_key"]).drop_duplicates(subset=["_lookup_join_key"], keep="first")

        # Map school
        mapped_school = out["_lookup_join_key"].map(lk_valid.set_index("_lookup_join_key")["school"])
        if "school" in out.columns:
            cur_school = out["school"].map(_clean_text_cell)
            out["school"] = cur_school.where(cur_school.notna(), mapped_school)
        else:
            out["school"] = mapped_school

        # Map optional program_group
        if has_pg_in_lookup:
            mapped_pg = out["_lookup_join_key"].map(lk_valid.set_index("_lookup_join_key")["program_group"])
            if "program_group" in out.columns:
                cur_pg = out["program_group"].map(_clean_text_cell)
                out["program_group"] = cur_pg.where(cur_pg.notna(), mapped_pg)
            else:
                out["program_group"] = mapped_pg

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
            guess_school_by_key = {}
            guess_pg_by_key = {}
            for curr_val, cnt in counts.items():
                guess, conf, basis = guess_school_for_major(
                    curr_val, known_map=known_map, preferred_schools=pref_schools,
                    allowed_schools=allowed_schools if strict_inst else None,
                )
                guess_pg = guess_program_group_for_major(curr_val, guess, known_pg_map) if has_pg_in_lookup else ""
                nk = email_keys(pd.Series([curr_val]), local_part=False).iloc[0]
                if guess and guess != _UNKNOWN_SCHOOL:
                    guess_school_by_key[nk] = guess
                    if guess_pg:
                        guess_pg_by_key[nk] = guess_pg
                unmapped_rows.append({
                    lookup_key: curr_val,
                    "guessed_school": guess,
                    "guessed_program_group": guess_pg,
                    "confidence": conf,
                    "match_basis": basis,
                    "student_count": int(cnt),
                    "auto_appended": False,
                    "action": "Step 1 [OPEN]: local_overrides/major_to_school.xlsx (filter review_status='Needs Review'). Step 2 [EDIT]: Confirm or edit school/program_group and set review_status='Approved'. Step 3 [RERUN]: survey run --through 3.",
                })

            # Strict append-only auto-add to institutional local_overrides/major_to_school.xlsx
            in_pytest_without_isolated_dir = bool(os.environ.get("PYTEST_CURRENT_TEST") and not os.environ.get("SURVEY_ASSESS_LOCAL_DIR"))
            if auto_append_major_map and not in_pytest_without_isolated_dir:
                target_map_path = writable_map_override
                if target_map_path is None:
                    existing_local = find_local_major_to_school_path()
                    if existing_local is not None:
                        target_map_path = existing_local
                    else:
                        lo_dir = get_local_overrides_dir()
                        if lo_dir is not None and (strict_inst or os.environ.get("SURVEY_ASSESS_LOCAL_DIR")):
                            target_map_path = lo_dir / "major_to_school.xlsx"
                if target_map_path is not None:
                    tmp_um_df = pd.DataFrame(unmapped_rows)
                    added_n, append_warn = append_unmapped_majors_to_map(
                        target_map_path, tmp_um_df, lookup_key=lookup_key, project_name=project_name,
                    )
                    if added_n > 0:
                        auto_appended_n = added_n
                        auto_append_target_str = str(target_map_path)
                        for ur in unmapped_rows:
                            ur["auto_appended"] = True
                        if auto_append_use_guessed and guess_school_by_key:
                            fill_sch = out.loc[unmapped_mask, "_lookup_join_key"].map(guess_school_by_key)
                            out.loc[unmapped_mask, "school"] = fill_sch
                            if has_pg_in_lookup and guess_pg_by_key:
                                fill_pg = out.loc[unmapped_mask, "_lookup_join_key"].map(guess_pg_by_key)
                                out.loc[unmapped_mask, "program_group"] = out.loc[unmapped_mask, "program_group"].where(
                                    out.loc[unmapped_mask, "program_group"].notna(), fill_pg
                                )
                    elif append_warn:
                        diag_rows.append({
                            "check_item": "major_map_auto_append", "target": str(target_map_path),
                            "metric_value": append_warn, "flag": "WARN: MAJOR_MAP_LOCKED",
                            "suggestion": f"Close {target_map_path.name} in Excel and re-run `survey run --through 3`.",
                            "_sev": 1,
                        })

        # Optional small-cell rollup for demo_program_group
        if has_pg_in_lookup and program_group_min_n:
            out = _apply_program_group_small_n_rollup(out, program_group_min_n)

        cov_rate = (mapped_curr_rows / total_curr_rows) if total_curr_rows else 1.0
        if unmapped_rows:
            appended_note = (
                f" Auto-appended {auto_appended_n} row(s) as 'Needs Review' to {Path(auto_append_target_str).name} (never overwrites existing rows)."
                if auto_appended_n else ""
            )
            diag_rows.append({
                "check_item": "major_school_coverage", "target": lookup_key,
                "metric_value": f"{mapped_curr_rows}/{total_curr_rows} students ({cov_rate:.1%}), {len(unmapped_rows)} new/unmapped majors" + (f" (auto-appended={auto_appended_n})" if auto_appended_n else ""),
                "flag": "WARN: UNMAPPED_MAJORS",
                "suggestion": (
                    f"Step 1 [OPEN]: {'local_overrides/major_to_school.xlsx (filter review_status=Needs Review)' if auto_appended_n else 'data/2.1_1_0pop_prep.xlsx (sheet Unmapped_Majors)'}.{appended_note} "
                    "Step 2 [EDIT]: Verify/edit school & program_group and set review_status='Approved'. Step 3 [RERUN]: survey run --through 3."
                ),
                "_sev": 1,
            })
        else:
            diag_rows.append({"check_item": "major_school_coverage", "target": lookup_key, "metric_value": f"{mapped_curr_rows}/{total_curr_rows} students (100.0%)", "flag": "OK", "suggestion": "", "_sev": 2})

        # Surface any existing rows in the institutional lookup still marked review_status == 'Needs Review'
        if "review_status" in lk_valid.columns:
            used_keys = set(out["_lookup_join_key"].dropna().tolist())
            pending_rows = lk_valid.loc[
                lk_valid["review_status"].astype("string").str.strip().str.casefold().eq("needs review")
                & lk_valid["_lookup_join_key"].isin(used_keys)
            ]
            if not pending_rows.empty:
                samples = pending_rows[lookup_key].astype(str).head(4).tolist()
                diag_rows.append({
                    "check_item": "major_map_review_queue", "target": "local_overrides/major_to_school.xlsx",
                    "metric_value": f"{len(pending_rows)} active major(s) marked 'Needs Review' (e.g., {samples})",
                    "flag": "INFO: MAJOR_MAP_NEEDS_REVIEW",
                    "suggestion": "Step 1 [OPEN]: local_overrides/major_to_school.xlsx (filter review_status='Needs Review'). Step 2 [EDIT]: Confirm school/program_group and change review_status to 'Approved'. Step 3 [RERUN]: survey run --through 3.",
                    "_sev": 2,
                })

        if not major_sources_df.empty:
            major_sources_df = pd.concat(
                [
                    major_sources_df,
                    pd.DataFrame([{
                        "priority": "Summary",
                        "layer": "Coverage Check",
                        "location": f"{mapped_curr_rows}/{total_curr_rows} students ({cov_rate:.1%}), unmapped_unique_majors={len(unmapped_rows)}, auto_appended={auto_appended_n}",
                        "active": True,
                        "mapping_count": len(known_map),
                        "notes": (
                            f"Strict institutional schools={allowed_schools}" if strict_inst else "General + local lookup"
                        ),
                    }]),
                ],
                ignore_index=True,
            )
        out = out.drop(columns=["_lookup_join_key"])
    elif lookup is not None and lookup_key not in out.columns:
        near = get_close_matches(lookup_key, list(out.columns), n=3, cutoff=0.35)
        diag_rows.append({
            "check_item": "lookup_table_check", "target": lookup_key, "metric_value": f"missing LOOKUP_KEY {lookup_key!r} in roster",
            "flag": "ERROR: MISSING_LOOKUP_KEY",
            "suggestion": f"Step 1 [OPEN]: data/2.1_1_0pop_prep.xlsx (sheet Column_Auto_Detect; closest: {near or list(out.columns)[:5]}). Step 2 [EDIT]: src/0.setup/0_2population.py -> rename major column to {lookup_key!r} in POP_RENAME (or update LOOKUP_KEY). Step 3 [RERUN]: survey run --through 2.",
            "_sev": 0,
        })

    unmapped_majors_df = pd.DataFrame(unmapped_rows, columns=unmapped_cols_schema)

    for name, transform in (derived or {}).items():
        try:
            out[name] = transform(out)
        except Exception as exc:
            diag_rows.append({
                "check_item": "pop_derived_check", "target": str(name), "metric_value": str(exc),
                "flag": "ERROR: POP_DERIVED_FAILED",
                "suggestion": f"Step 1 [OPEN]: data/2.1_1_0pop_prep.xlsx (sheet Column_Auto_Detect -> renamed_to). Step 2 [EDIT]: src/0.setup/0_2population.py -> fix column names referenced in POP_DERIVED[{name!r}]. Step 3 [RERUN]: survey run --through 2.",
                "_sev": 0,
            })

    missing_cols = [c for c in cols if c not in out.columns]
    if missing_cols:
        for mc in missing_cols:
            near = get_close_matches(str(mc), list(out.columns), n=3, cutoff=0.4)
            diag_rows.append({
                "check_item": "pop_columns_check", "target": str(mc), "metric_value": f"missing column (closest: {near})",
                "flag": "ERROR: MISSING_POP_COLUMN",
                "suggestion": f"Step 1 [OPEN]: data/2.1_1_0pop_prep.xlsx (sheet Column_Auto_Detect -> renamed_to; closest: {near or list(out.columns)[:6]}). Step 2 [EDIT]: src/0.setup/0_2population.py -> fix {mc!r} in POP_COLUMNS or update POP_RENAME / LOOKUP_FILE / POP_DERIVED. Step 3 [RERUN]: survey run --through 2.",
                "_sev": 0,
            })
    elif not cols:
        diag_rows.append({
            "check_item": "pop_columns_check", "target": "(POP_COLUMNS)", "metric_value": "0 analysis columns selected",
            "flag": "WARN: EMPTY_POP_COLUMNS",
            "suggestion": "Step 1 [OPEN]: data/2.1_1_0pop_prep.xlsx (sheet Column_Auto_Detect). Step 2 [EDIT]: src/0.setup/0_2population.py -> set POP_RENAME and POP_COLUMNS (or keep AUTO_DETECT_POP = True). Step 3 [RERUN]: survey run --through 3.",
            "_sev": 1,
        })
    else:
        diag_rows.append({"check_item": "pop_columns_check", "target": ", ".join(cols), "metric_value": f"{len(cols)} analysis columns ready", "flag": "OK", "suggestion": "", "_sev": 2})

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
    pop_df.attrs["auto_appended_majors_n"] = auto_appended_n
    pop_df.attrs["auto_appended_map_path"] = auto_append_target_str
    return pop_df, eff_key, diag_df, col_audit_df, unmapped_majors_df, major_sources_df


def prepare_population(
    roster, key, columns, rename, replacements,
    lookup=None, lookup_key=None, use_defaults=USE_POP_DEFAULTS,
    derived=None, auto_detect=AUTO_DETECT_POP, ppid_pattern=PPID_VALUE_PATTERN,
    use_builtin_major_map=USE_BUILTIN_MAJOR_MAP,
):
    pop_df, _, diag_df, _, _, _ = prepare_population_with_audit(
        roster=roster, key=key, columns=columns, rename=rename, replacements=replacements,
        lookup=lookup, lookup_key=lookup_key or "curriculum", use_defaults=use_defaults,
        derived=derived, auto_detect=auto_detect, ppid_pattern=ppid_pattern,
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


def discover_auto_pop_file(project_dir: Path, raw_file: str | None = None, exclude_files=()) -> str | None:
    data_dir = Path(project_dir) / "data"
    if not data_dir.is_dir():
        return None
    excluded = {Path(str(f)).name.lower() for f in (raw_file, *(exclude_files or ())) if f and str(f).strip().lower() != "auto"}
    candidates = []
    for item in sorted(data_dir.iterdir()):
        if not item.is_file() or item.suffix.lower() not in {".xlsx", ".xls", ".xlsm", ".csv"}:
            continue
        low = item.name.lower()
        if low in excluded or low.startswith(("~$", ".")) or re.match(r"^\d+\.\d+", low):
            continue
        if re.search(r"(?:^|[_\-\s])(?:hist(?:ory|orical)?|qa[_\-\s]?map|map[_\-\s]?qa|history[_\-\s]?map|question[_\-\s]?map|fullmap|recode|major[_\-\s]?to[_\-\s]?school|map[_\-\s]?curriculum)", low):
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
    prep_path = p.PROJECT / "data" / "2.1_1_0pop_prep.xlsx"
    pop_file = getattr(p, "POP_FILE", None)
    auto_discovered_pop = False
    if isinstance(pop_file, str) and pop_file.strip().lower() == "auto":
        try:
            pop_file = discover_auto_pop_file(
                p.PROJECT, raw_file=getattr(p, "RAW_FILE", None),
                exclude_files=(getattr(p, "HISTORY_FILE", None), getattr(p, "QA_MAP_FILE", None), getattr(p, "RECODE_MAP_FILE", None), getattr(p, "LOOKUP_FILE", None)),
            )
        except ValueError as exc:
            err_df = _build_diag_df([{
                "check_item": "pop_file_discovery", "target": "POP_FILE='auto'", "metric_value": str(exc),
                "flag": "ERROR: MULTIPLE_AUTO_POP_FILES",
                "suggestion": "Step 1 [OPEN]: Project data/ folder to identify the active roster file. Step 2 [EDIT]: src/0.setup/0_2population.py -> set POP_FILE = 'population_2026.xlsx' (or remove duplicate files). Step 3 [RERUN]: survey run --through 2.",
                "_sev": 0,
            }])
            _save_multi_sheet_excel(prep_path, {"Pop_Diagnostics": err_df})
            print(" [Roster auto-discovery conflict -> data/2.1_1_0pop_prep.xlsx]", end="", flush=True)
            raise
        p.POP_FILE = pop_file
        auto_discovered_pop = bool(pop_file)
    if not pop_file:
        if hasattr(p, "add_note") and isinstance(getattr(p, "POP_FILE", None), str) is False:
            p.add_note("2.1", "Roster Auto-Discovery", "POP_FILE='auto' found no population*/roster* file in data/; skipped roster merge", edit_where="Drop population_*.xlsx into data/ or set POP_FILE in src/0.setup/0_2population.py")
        return

    lookup_file = getattr(p, "LOOKUP_FILE", None)
    lookup = p.read(lookup_file) if lookup_file else None
    project_name = str(getattr(p, "SURVEY_NAME", "") or getattr(p.PROJECT, "name", ""))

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
        auto_detect=getattr(p, "AUTO_DETECT_POP", AUTO_DETECT_POP),
        ppid_pattern=getattr(p, "PPID_VALUE_PATTERN", PPID_VALUE_PATTERN),
        use_builtin_major_map=getattr(p, "USE_BUILTIN_MAJOR_MAP", USE_BUILTIN_MAJOR_MAP),
        lookup_label=lookup_file,
        strict_institutional_schools=getattr(p, "STRICT_INSTITUTIONAL_SCHOOLS", STRICT_INSTITUTIONAL_SCHOOLS),
        auto_append_major_map=bool(getattr(p, "AUTO_APPEND_MAJOR_MAP", AUTO_APPEND_MAJOR_MAP)),
        auto_append_use_guessed=bool(getattr(p, "AUTO_APPEND_USE_GUESSED_IMMEDIATELY", AUTO_APPEND_USE_GUESSED_IMMEDIATELY)),
        include_program_group=bool(getattr(p, "INCLUDE_PROGRAM_GROUP", INCLUDE_PROGRAM_GROUP)),
        program_group_min_n=getattr(p, "PROGRAM_GROUP_MIN_N", PROGRAM_GROUP_MIN_N),
        project_name=project_name,
    )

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
    auto_map_pairs = [f"{r['raw_column']}->{r['renamed_to']}" for _, r in col_audit_df.loc[col_audit_df["included_in_pop_columns"].eq(True)].iterrows()]
    pii_skipped = col_audit_df.loc[col_audit_df["detected_role"].eq("skipped_pii"), "raw_column"].tolist()
    sem_skipped = col_audit_df.loc[col_audit_df["detected_role"].eq("skipped_semantic_duplicate"), "raw_column"].tolist()
    auto_app_n = int(pop_df.attrs.get("auto_appended_majors_n", 0))

    notes = []
    if auto_discovered_pop:
        notes.append(f"Auto-detected roster: {pop_file}")
    if not getattr(p, "POP_COLUMNS", None) and demo_cols:
        notes.append(f"Key {key_raw}->{eff_key}; auto-detected groups: {', '.join(demo_cols)}")
    if auto_app_n:
        notes.append(f"Auto-appended {auto_app_n} new major(s) as 'Needs Review' -> local_overrides/major_to_school.xlsx")
    elif not unmapped_df.empty:
        notes.append(f"{len(unmapped_df)} unmapped major(s) (with guessed schools) -> data/2.1_1_0pop_prep.xlsx [Unmapped_Majors]")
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
        if auto_app_n:
            um_preview = ", ".join(unmapped_df.iloc[:, 0].astype(str).head(3).tolist())
            detail_parts.append(f"Auto-appended {auto_app_n} new major(s) as 'Needs Review' to local_overrides/major_to_school.xlsx (e.g., {um_preview})")
        elif not unmapped_df.empty:
            um_preview = ", ".join(unmapped_df.iloc[:, 0].astype(str).head(3).tolist())
            detail_parts.append(f"{len(unmapped_df)} unmapped major(s) (e.g., {um_preview}; see [Unmapped_Majors])")
        p.add_note(
            "2.1",
            "Roster Auto-Detection & Major Lookup",
            "; ".join(detail_parts),
            review_file="data/2.1_1_0pop_prep.xlsx & local_overrides/major_to_school.xlsx",
            edit_where="local_overrides/major_to_school.xlsx (review_status='Needs Review') or src/0.setup/0_2population.py",
            severity="warn" if not unmapped_df.empty else "info",
        )
