from pathlib import Path
import re
import pandas as pd

from helperfunction import (
    DEFAULT_GROUP_LABELS,
    ROSTER_OFFICIAL_DEMOS,
    SIGGROUP_ALPHA,
    SIGGROUP_BLOCK_DEMO_CROSS,
    SIGGROUP_DIR,
    SIGGROUP_MIN_SUBGROUP_N,
    SIGGROUP_RULE,
    SIGGROUP_SOURCE,
    SIGGROUP_USE_FDR,
    SIG_CHARTS_ONLY,
    collect_all_demo_keys,
    collect_official_roster_keys,
    is_demo_cross_question,
    load_roster_demo_metadata,
)

_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}


def clear_output_images(directory) -> int:
    target = Path(directory)
    if not target.is_dir():
        return 0
    removed = 0
    for item in target.iterdir():
        if item.is_file() and item.suffix.lower() in _IMAGE_SUFFIXES:
            item.unlink()
            removed += 1
    return removed


def _clear_tree_images(directory) -> int:
    target = Path(directory)
    if not target.is_dir():
        return 0
    removed = clear_output_images(target)
    for sub in target.iterdir():
        if sub.is_dir():
            removed += _clear_tree_images(sub)
    return removed


def _slugify_folder(name: str) -> str:
    slug = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "_", str(name).strip().lower()).strip("_")
    return slug or "group"


def _norm_group_key(name: str) -> str:
    s = str(name).strip()
    if s.casefold().startswith("demo_"):
        s = s[5:]
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", " ", s.casefold()).strip()


def select_chart_data(
    table, section, details=(), significant_only=False, min_count=None, min_points=10,
    exclude_question=None, sig_rule=SIGGROUP_RULE, *,
    alpha=SIGGROUP_ALPHA, use_fdr=SIGGROUP_USE_FDR, min_subgroup_n=None,
    block_demo_cross=False, demo_norm_keys=None,
):
    is_num = table.question_type.astype("string").str.strip().str.casefold().isin({"num sum", "num_sum"}).fillna(False)
    valid = table.loc[table.percent.notna() & (is_num | table.percent.gt(0))].copy()
    sec_mask = valid.group_sec.astype(str).eq(str(section))
    if not sec_mask.any():
        sec_mask = valid.group_sec.astype(str).str.casefold().eq(str(section).casefold())
    if not sec_mask.any():
        target_norm = _norm_group_key(section)
        sec_mask = valid.group_sec.map(lambda v: pd.notna(v) and _norm_group_key(v) == target_norm)
    out = valid.loc[sec_mask].copy()
    if out.empty:
        return out

    identity = ["question", "answer", "subanswer", "group_detail"]
    duplicate = out.duplicated(identity, keep=False)
    if duplicate.any():
        out.loc[duplicate, "answer"] = out.loc[duplicate, "original_answer"]
        if out.duplicated(identity).any():
            raise ValueError("Duplicate rows for the same (question, answer, subanswer, group_detail). Check label shortening in Stage 6 and mappings in Stage 4.")

    if details:
        out = out.loc[out.group_detail.astype(str).isin(map(str, details))]

    sec_norm = _norm_group_key(section)
    is_demo_sec = sec_norm not in {"", "overall", "year"}

    if block_demo_cross and is_demo_sec and not out.empty:
        keys = set(demo_norm_keys) if demo_norm_keys is not None else collect_all_demo_keys(table=table)
        orig_q_col = "ORIGIONAL_question" if "ORIGIONAL_question" in out.columns else "question"
        keep_non_mirror = [not is_demo_cross_question(q, oq, keys) for q, oq in zip(out["question"], out[orig_q_col])]
        out = out.loc[keep_non_mirror].copy()
        if out.empty:
            return out

    if min_subgroup_n is not None and is_demo_sec and not out.empty and "total_n" in out.columns:
        out = out.loc[out["total_n"].notna() & out["total_n"].ge(min_subgroup_n)].copy()
        if out.empty:
            return out
        sub_key = out["subanswer"].fillna("").astype(str) if "subanswer" in out.columns else pd.Series("", index=out.index)
        n_grp = out.assign(_sub_k=sub_key).groupby(["question", "answer", "_sub_k"])["group_detail"].transform("nunique")
        out = out.loc[n_grp.ge(2)].copy()
        if out.empty:
            return out

    if significant_only:
        if use_fdr and "q_value_fdr" in out.columns and out["q_value_fdr"].notna().any():
            sig_flag = out["q_value_fdr"].lt(alpha).fillna(False)
        elif "p_value" in out.columns and out["p_value"].notna().any():
            sig_flag = out["p_value"].lt(alpha).fillna(False)
        elif "sig" in out.columns:
            sig_flag = out["sig"].fillna("").astype(str).str.strip().ne("")
        else:
            sig_flag = pd.Series(False, index=out.index)

        pts_thresh = 10 if min_points is None else min_points
        pp_flag = out["range_pp"].ge(pts_thresh).fillna(False) if "range_pp" in out.columns else pd.Series(False, index=out.index)
        rule = str(sig_rule or "both").strip().lower()
        if rule == "both": keep_mask = sig_flag & pp_flag
        elif rule == "stat": keep_mask = sig_flag
        elif rule == "practical": keep_mask = pp_flag
        else: keep_mask = sig_flag | pp_flag
        out = out.loc[keep_mask]

    if min_count is not None:
        out = out.loc[out["count"].isna() | out["count"].ge(min_count)]
    if exclude_question:
        out = out.loc[~out.question.str.contains(exclude_question, case=False, regex=True, na=False)]
    return out.sort_values(["subsec_txt", "question", "ans_num", "group_detail_num"], kind="stable")


def resolve_chart_groups(
    table, chart_groups, auto_demo_groups=True, siggroup_dir=None, *,
    siggroup_source=SIGGROUP_SOURCE, roster_demos=None,
    official_demos=ROSTER_OFFICIAL_DEMOS, group_labels=None,
):
    resolved = dict(chart_groups or {})
    existing_sections = {_norm_group_key(sec) for sec, _ in resolved.values()}
    prefix = str(siggroup_dir).strip().strip("/\\") if siggroup_dir else ""
    source_mode = str(siggroup_source or "roster_only").strip().lower()
    official_keys = collect_official_roster_keys(roster_demos=roster_demos, official_demos=official_demos, group_labels=group_labels)

    if auto_demo_groups and "group_sec" in table.columns:
        is_num = table.question_type.astype("string").str.strip().str.casefold().isin({"num sum", "num_sum"}).fillna(False) if "question_type" in table.columns else False
        valid = table.loc[table.percent.notna() & (is_num | table.percent.gt(0))]
        if "overall" not in existing_sections and valid.group_sec.astype(str).str.casefold().eq("overall").any():
            resolved = {"overall": ("Overall", []), **resolved}
            existing_sections.add("overall")

        for sec in valid["group_sec"].dropna().astype(str).unique().tolist():
            sec_norm = _norm_group_key(sec)
            if sec_norm in {"overall", "year"} or sec_norm in existing_sections:
                continue
            if source_mode == "roster_only" and sec_norm not in official_keys:
                continue
            sub = valid.loc[valid.group_sec.astype(str).eq(sec)]
            if sub["group_detail"].dropna().nunique() < 2:
                continue
            slug = _slugify_folder(sec)
            folder = f"{prefix}/{slug}" if prefix else slug
            while folder in resolved:
                folder = f"{folder}_grp"
            resolved[folder] = (sec, [])
            existing_sections.add(sec_norm)
    return resolved


def run_select_chart_data(p, min_count, min_points, exclude_question):
    auto_demo = getattr(p, "AUTO_CHART_DEMO_GROUPS", True)
    clear_imgs = getattr(p, "CLEAR_OLD_CHART_IMAGES", True)
    siggroup_dir = getattr(p, "SIGGROUP_DIR", SIGGROUP_DIR)
    sig_rule = getattr(p, "SIGGROUP_RULE", SIGGROUP_RULE)
    siggroup_source = getattr(p, "SIGGROUP_SOURCE", SIGGROUP_SOURCE)
    block_demo_cross = bool(getattr(p, "SIGGROUP_BLOCK_DEMO_CROSS", SIGGROUP_BLOCK_DEMO_CROSS))
    min_sub_n = int(getattr(p, "SIGGROUP_MIN_SUBGROUP_N", SIGGROUP_MIN_SUBGROUP_N))
    alpha = float(getattr(p, "SIGGROUP_ALPHA", SIGGROUP_ALPHA))
    use_fdr = bool(getattr(p, "SIGGROUP_USE_FDR", SIGGROUP_USE_FDR))
    official_demos = getattr(p, "ROSTER_OFFICIAL_DEMOS", ROSTER_OFFICIAL_DEMOS)
    merged_labels = {**DEFAULT_GROUP_LABELS, **(getattr(p, "GROUP_LABELS", None) or {})}
    siggroup_prefix = str(siggroup_dir).strip().strip("/\\") if siggroup_dir else ""

    roster_demos = getattr(p, "roster_demo_cols", None)
    if roster_demos is None:
        roster_demos = load_roster_demo_metadata(getattr(p, "PROJECT", None))

    active_groups = resolve_chart_groups(
        p.table, p.CHART_GROUPS, auto_demo_groups=auto_demo, siggroup_dir=siggroup_prefix or None,
        siggroup_source=siggroup_source, roster_demos=roster_demos,
        official_demos=official_demos, group_labels=merged_labels,
    )
    p.active_chart_groups = active_groups
    p.siggroup_dir_resolved = siggroup_prefix
    p.siggroup_min_points = 10 if min_points is None else min_points
    p.siggroup_rule_resolved = sig_rule
    p.siggroup_alpha_resolved = alpha
    p.siggroup_use_fdr_resolved = use_fdr
    p.siggroup_min_subgroup_n_resolved = min_sub_n

    if clear_imgs:
        clear_output_images(p.output)
        if siggroup_prefix:
            _clear_tree_images(p.output / siggroup_prefix)

    raw_sig_cfg = getattr(p, "SIG_CHARTS_ONLY", SIG_CHARTS_ONLY)
    sig_auto_mode = isinstance(raw_sig_cfg, str) and raw_sig_cfg.strip().lower() == "auto"
    if sig_auto_mode:
        sig_only_norms = set()
    elif isinstance(raw_sig_cfg, str):
        sig_only_norms = {_norm_group_key(raw_sig_cfg)} if raw_sig_cfg.strip() else set()
    else:
        sig_only_norms = {_norm_group_key(x) for x in (raw_sig_cfg or ()) if x is not None and str(x).strip()}

    all_demo_keys = collect_all_demo_keys(table=p.table, roster_demos=roster_demos, official_demos=official_demos, group_labels=merged_labels)

    p.chart_sets, p.images, p.siggroup_skipped = {}, {}, []
    for folder, (section, details) in active_groups.items():
        sec_norm = _norm_group_key(section)
        leaf = Path(folder).name
        is_demo_group = sec_norm not in {"overall", "year"}
        is_sig_only = is_demo_group if sig_auto_mode else (_norm_group_key(folder) in sig_only_norms or _norm_group_key(leaf) in sig_only_norms or sec_norm in sig_only_norms)

        data = select_chart_data(
            p.table, section, details or (), is_sig_only,
            min_count if is_sig_only else None, min_points, exclude_question,
            sig_rule=sig_rule, alpha=alpha, use_fdr=use_fdr,
            min_subgroup_n=min_sub_n if is_demo_group else None,
            block_demo_cross=block_demo_cross if is_demo_group else False,
            demo_norm_keys=all_demo_keys,
        )
        if data.empty:
            if is_demo_group and is_sig_only:
                p.siggroup_skipped.append(str(section))
            continue
        if clear_imgs:
            clear_output_images(p.output / folder)
        safe_name = folder.replace("/", "_").replace("\\", "_")
        filename = {"year": "8.1group_pct.xlsx", "overall": "8.1overall_pct.xlsx"}.get(folder, f"8.0pct_{safe_name}.xlsx")
        p.chart_sets[folder] = p.record(filename, data)
        p.images[folder] = []

    if hasattr(p, "add_note"):
        base_folders = [f"output/{f}/" for f in p.chart_sets if not (siggroup_prefix and f.startswith(f"{siggroup_prefix}/"))]
        sig_folders = [f"output/{f}/" for f in p.chart_sets if siggroup_prefix and f.startswith(f"{siggroup_prefix}/")]
        pts = 10 if min_points is None else min_points
        stat_lbl = f"FDR q<{alpha:g}" if use_fdr else f"p<{alpha:g}"
        parts = []
        if base_folders:
            parts.append(f"Base chart folders: {', '.join(base_folders)}")
        if sig_folders:
            parts.append(f"Significant subgroup folders ({len(sig_folders)}, source={siggroup_source}, rule={sig_rule}: {stat_lbl} & >={pts}pp, min_n={min_sub_n}): {', '.join(sig_folders)}")
            if getattr(p, "SIGGROUP_DOC", True) and siggroup_prefix:
                parts.append(f"Two-part master Word chartbook: output/{siggroup_prefix}/report_for_{siggroup_prefix}.docx")
        elif siggroup_prefix and p.siggroup_skipped:
            parts.append(f"No individual subgroup breakdown met rule={sig_rule} ({stat_lbl} & >={pts}pp, min_n={min_sub_n}; skipped: {', '.join(p.siggroup_skipped)})")
        if p.siggroup_skipped and sig_folders:
            parts.append(f"Skipped breakdowns (no qualifying gaps): {', '.join(p.siggroup_skipped)}")
        if parts:
            p.add_note(
                "8.0", "Grouped Chartbooks & Siggroup Screening", "; ".join(parts),
                review_file=f"output/{siggroup_prefix}/report_for_{siggroup_prefix}.docx" if siggroup_prefix else None,
                edit_where="src/0.setup/0_8viz.py (SIG_CHARTS_ONLY / SIGGROUP_RULE / SIGGROUP_DIR / SHOW_COUNT_ON_BAR) or 0_7tableau.py (SIGGROUP_SOURCE / SIGGROUP_MIN_SUBGROUP_N / SIGGROUP_USE_FDR)",
            )
