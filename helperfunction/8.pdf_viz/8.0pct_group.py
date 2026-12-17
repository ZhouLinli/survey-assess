from pathlib import Path
import re
import pandas as pd

from helperfunction import SIGGROUP_DIR, SIGGROUP_RULE, SIG_CHARTS_ONLY

_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}


def clear_output_images(directory) -> int:
    """仅删除目录内上一次生成的图片文件（.png / .jpg / .jpeg），严格保留 .docx / .xlsx / .pdf 等文件。"""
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
    """递归清理目录及其子目录内的旧图片文件，严格保留非图片文件。"""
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
    """统一标准化分组名/文件夹名（忽略大小写、demo_ 前缀及下划线/空格/连字符差异）。"""
    s = str(name).strip()
    if s.casefold().startswith("demo_"):
        s = s[5:]
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", " ", s.casefold()).strip()


def select_chart_data(
    table,
    section,
    details=(),
    significant_only=False,
    min_count=None,
    min_points=10,
    exclude_question=None,
    sig_rule="either",
):
    """
    取一个 group_sec，如 Overall、Year 或 Class。details 是要比较的组别，空列表或 None 取全部。
    支持 group_sec 大小写及下划线/空格容错匹配；忽略 masked 行与比例题中的真实 0%（percent <= 0）；图中缺项没有观测值。
    significant_only=True 时按 sig_rule 筛选显著差异题：
    - "either"（默认）：统计显著 (sig != "") 或 实际差异 (range_pp >= min_points)
    - "both"：同时满足统计显著与实际差异
    - "stat"：仅统计显著
    - "practical"：仅实际差异

    调用位置：template_alchemer/src/8.pdf_viz/8.0pct_group.py。
    """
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
    if significant_only:
        sig_flag = (
            out["sig"].fillna("").astype(str).str.strip().ne("")
            if "sig" in out.columns
            else pd.Series(False, index=out.index)
        )
        pts_thresh = 10 if min_points is None else min_points
        pp_flag = (
            out["range_pp"].ge(pts_thresh).fillna(False)
            if "range_pp" in out.columns
            else pd.Series(False, index=out.index)
        )
        rule = str(sig_rule or "either").strip().lower()
        if rule == "both":
            keep_mask = sig_flag & pp_flag
        elif rule == "stat":
            keep_mask = sig_flag
        elif rule == "practical":
            keep_mask = pp_flag
        else:
            keep_mask = sig_flag | pp_flag
        out = out.loc[keep_mask]
    if min_count is not None:
        out = out.loc[out["count"].isna() | out["count"].ge(min_count)]
    if exclude_question:
        out = out.loc[~out.question.str.contains(exclude_question, case=False, regex=True, na=False)]
    return out.sort_values(["subsec_txt", "question", "ans_num", "group_detail_num"], kind="stable")


def resolve_chart_groups(table, chart_groups, auto_demo_groups=True, siggroup_dir=None):
    """合并显式 CHART_GROUPS 与自动发现的 Overall / 人口分组，返回 {folder: (group_sec, details)}。
    当提供 siggroup_dir（如 "siggroup"）时，自动发现的人口/交叉分组统一归入 "{siggroup_dir}/{slug}" 子目录。
    """
    resolved = dict(chart_groups or {})
    existing_sections = {_norm_group_key(sec) for sec, _ in resolved.values()}
    prefix = str(siggroup_dir).strip().strip("/\\") if siggroup_dir else ""

    if auto_demo_groups and "group_sec" in table.columns:
        is_num = table.question_type.astype("string").str.strip().str.casefold().isin({"num sum", "num_sum"}).fillna(False) if "question_type" in table.columns else False
        valid = table.loc[table.percent.notna() & (is_num | table.percent.gt(0))]
        # 若老项目仅配置了 {"year": ("Year", None)}，自动补齐 overall 以便同步输出总体图册
        if "overall" not in existing_sections and valid.group_sec.astype(str).str.casefold().eq("overall").any():
            resolved = {"overall": ("Overall", []), **resolved}
            existing_sections.add("overall")

        for sec in valid["group_sec"].dropna().astype(str).unique().tolist():
            sec_norm = _norm_group_key(sec)
            if sec_norm in {"overall", "year"} or sec_norm in existing_sections:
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
    """由项目 src/8.pdf_viz/8.0pct_group.py 调用。p 为本次项目状态。"""
    auto_demo = getattr(p, "AUTO_CHART_DEMO_GROUPS", True)
    clear_imgs = getattr(p, "CLEAR_OLD_CHART_IMAGES", True)
    siggroup_dir = getattr(p, "SIGGROUP_DIR", SIGGROUP_DIR)
    sig_rule = getattr(p, "SIGGROUP_RULE", SIGGROUP_RULE)
    siggroup_prefix = str(siggroup_dir).strip().strip("/\\") if siggroup_dir else ""

    active_groups = resolve_chart_groups(
        p.table,
        p.CHART_GROUPS,
        auto_demo_groups=auto_demo,
        siggroup_dir=siggroup_prefix or None,
    )
    p.active_chart_groups = active_groups
    p.siggroup_dir_resolved = siggroup_prefix
    p.siggroup_min_points = 10 if min_points is None else min_points
    p.siggroup_rule_resolved = sig_rule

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
        sig_only_norms = {
            _norm_group_key(x)
            for x in (raw_sig_cfg or ())
            if x is not None and str(x).strip()
        }

    p.chart_sets = {}
    p.images = {}
    p.siggroup_skipped = []

    for folder, (section, details) in active_groups.items():
        sec_norm = _norm_group_key(section)
        leaf = Path(folder).name
        is_demo_group = sec_norm not in {"overall", "year"}
        if sig_auto_mode:
            is_sig_only = is_demo_group
        else:
            is_sig_only = (
                _norm_group_key(folder) in sig_only_norms
                or _norm_group_key(leaf) in sig_only_norms
                or sec_norm in sig_only_norms
            )

        data = select_chart_data(
            p.table,
            section,
            details or (),
            is_sig_only,
            min_count if is_sig_only else None,
            min_points,
            exclude_question,
            sig_rule=sig_rule,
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
        parts = []
        if base_folders:
            parts.append(f"Base chart folders: {', '.join(base_folders)}")
        if sig_folders:
            parts.append(
                f"Significant group folders ({len(sig_folders)}, rule={sig_rule}: p<0.01 / >={pts}pp): {', '.join(sig_folders)}"
            )
            if getattr(p, "SIGGROUP_DOC", True) and siggroup_prefix:
                parts.append(f"Master Word chartbook: output/{siggroup_prefix}/report_for_{siggroup_prefix}.docx")
        elif siggroup_prefix and p.siggroup_skipped:
            parts.append(f"No demographic group met significance threshold (skipped: {', '.join(p.siggroup_skipped)})")
        if p.siggroup_skipped and sig_folders:
            parts.append(f"Skipped (no significant gaps): {', '.join(p.siggroup_skipped)}")
        if parts:
            p.add_note(
                "8.0",
                "Grouped Chartbooks & Siggroup Screening",
                "; ".join(parts),
                review_file=f"output/{siggroup_prefix}/report_for_{siggroup_prefix}.docx" if (sig_folders and siggroup_prefix) else None,
                edit_where="src/0.setup/0_8viz.py (SIG_CHARTS_ONLY / SIGGROUP_DIR / SIGGROUP_RULE / SIGGROUP_DOC) or step_options.py (CHART_MIN_POINTS / CHART_MIN_COUNT)",
            )
