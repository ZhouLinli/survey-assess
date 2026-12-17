from pathlib import Path
import re
import pandas as pd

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


def _slugify_folder(name: str) -> str:
    slug = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "_", str(name).strip().lower()).strip("_")
    return slug or "group"


def _norm_group_key(name: str) -> str:
    """统一标准化分组名/文件夹名（忽略大小写、demo_ 前缀及下划线/空格/连字符差异）。"""
    s = str(name).strip()
    if s.casefold().startswith("demo_"):
        s = s[5:]
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", " ", s.casefold()).strip()


def select_chart_data(table, section, details=(), significant_only=False, min_count=None, min_points=10, exclude_question=None):
    """
    取一个 group_sec，如 Overall、Year 或 Class。details 是要比较的组别，空列表或 None 取全部。
    支持 group_sec 大小写及下划线/空格容错匹配；忽略 masked 行与比例题中的真实 0%（percent <= 0）；图中缺项没有观测值。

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
            raise ValueError("同一题、答案及分组出现多条记录；请检查 6.format 的题目/答案缩写及 4.add_pct 的映射")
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
        out = out.loc[sig_flag | pp_flag]
    if min_count is not None:
        out = out.loc[out["count"].isna() | out["count"].ge(min_count)]
    if exclude_question:
        out = out.loc[~out.question.str.contains(exclude_question, case=False, regex=True, na=False)]
    return out.sort_values(["subsec_txt", "question", "ans_num", "group_detail_num"], kind="stable")


def resolve_chart_groups(table, chart_groups, auto_demo_groups=True):
    """合并显式 CHART_GROUPS 与自动发现的 Overall / 人口分组，返回 {folder: (group_sec, details)}。"""
    resolved = dict(chart_groups or {})
    existing_sections = {_norm_group_key(sec) for sec, _ in resolved.values()}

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
            folder = _slugify_folder(sec)
            while folder in resolved:
                folder = f"{folder}_grp"
            resolved[folder] = (sec, [])
            existing_sections.add(sec_norm)
    return resolved


def run_select_chart_data(p, min_count, min_points, exclude_question):
    """由项目 src/8.pdf_viz/8.0pct_group.py 调用。p 为本次项目状态。"""
    auto_demo = getattr(p, "AUTO_CHART_DEMO_GROUPS", True)
    clear_imgs = getattr(p, "CLEAR_OLD_CHART_IMAGES", True)
    active_groups = resolve_chart_groups(p.table, p.CHART_GROUPS, auto_demo_groups=auto_demo)
    p.active_chart_groups = active_groups

    if clear_imgs:
        clear_output_images(p.output)

    sig_only_norms = {
        _norm_group_key(x)
        for x in (getattr(p, "SIG_CHARTS_ONLY", ()) or ())
        if x is not None and str(x).strip()
    }

    p.chart_sets = {}
    p.images = {}
    for folder, (section, details) in active_groups.items():
        is_sig_only = (
            _norm_group_key(folder) in sig_only_norms
            or _norm_group_key(section) in sig_only_norms
        )
        # details=None 默认保留该分组中的全部年份/类别（不再硬编码截断为 3 年；年份筛选统一在 0_4history.py 配置）
        data = select_chart_data(
            p.table,
            section,
            details or (),
            is_sig_only,
            min_count if is_sig_only else None,
            min_points,
            exclude_question,
        )
        if data.empty:
            continue
        if clear_imgs:
            clear_output_images(p.output / folder)
        filename = {"year": "8.1group_pct.xlsx", "overall": "8.1overall_pct.xlsx"}.get(folder, f"8.0pct_{folder}.xlsx")
        p.chart_sets[folder] = p.record(filename, data)
        p.images[folder] = []
    if hasattr(p, "add_note") and p.chart_sets:
        folders_txt = ", ".join(f"output/{f}/" for f in p.chart_sets.keys())
        sig_note = f"；SIG_CHARTS_ONLY={list(getattr(p, 'SIG_CHARTS_ONLY', ()) or ())}" if sig_only_norms else ""
        p.add_note(
            "8.0",
            "分组图册自动发现与筛选",
            f"本次导出 {len(p.chart_sets)} 套分组图册 ({folders_txt}){sig_note}",
            edit_where="src/0.setup/0_8viz.py (CHART_GROUPS / AUTO_CHART_DEMO_GROUPS / SIG_CHARTS_ONLY / CHART_DOC)",
        )
