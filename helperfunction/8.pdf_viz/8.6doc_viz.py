from datetime import date
from pathlib import Path
import re


def _natural_sort_key(path):
    name = Path(path).name
    return [int(tok) if tok.isdigit() else tok.lower() for tok in re.split(r"(\d+)", name)]


def chart_book(images, output, title, page_break=False):
    """
    输入本次生成的 PNG 路径列表、目标 docx 路径及报告标题。
    按文件名自然顺序（regular_2 排在 regular_10 之前）插入 Word 图册并返回保存路径。空图集跳过。

    调用位置：template_alchemer/src/8.pdf_viz/8.6doc_viz.py。
    """
    valid_images = [Path(img) for img in images if Path(img).is_file()]
    if not valid_images:
        return None
    try:
        from docx import Document
        from docx.shared import Inches
    except ImportError as exc:
        raise ImportError(
            'Exporting Word chartbooks (.docx) requires python-docx. Install via: pip install "survey-assess[viz]"'
        ) from exc

    ordered = sorted(valid_images, key=_natural_sort_key)
    out_path = Path(output)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()
    doc.add_heading(title, 0)
    for idx, image in enumerate(ordered):
        if idx and page_break:
            doc.add_page_break()
        doc.add_picture(str(image), width=Inches(6))
    doc.save(out_path)
    return out_path


def siggroup_chart_book(grouped_images, output, title, intro_text=None, page_break=False):
    """
    汇总所有显著群体差异分组图表为单份 Word 图册（output/siggroup/report_for_siggroup.docx）。
    grouped_images 为 [(group_display_label, [Path, ...]), ...]；每个分组带一级标题与图数，便于一览全部分组显著结果。
    """
    sections = []
    for label, imgs in grouped_images:
        valid = sorted([Path(img) for img in imgs if Path(img).is_file()], key=_natural_sort_key)
        if valid:
            sections.append((str(label), valid))
    if not sections:
        return None
    try:
        from docx import Document
        from docx.shared import Inches
    except ImportError as exc:
        raise ImportError(
            'Exporting Word chartbooks (.docx) requires python-docx. Install via: pip install "survey-assess[viz]"'
        ) from exc

    out_path = Path(output)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()
    doc.add_heading(title, 0)
    total_charts = sum(len(imgs) for _, imgs in sections)
    summary_line = intro_text or (
        f"Consolidated overview of {total_charts} significant group-comparison chart(s) across {len(sections)} subgroup dimension(s)."
    )
    doc.add_paragraph(summary_line)

    for s_idx, (label, ordered) in enumerate(sections):
        if s_idx > 0 and page_break:
            doc.add_page_break()
        doc.add_heading(f"{label} ({len(ordered)} chart{'s' if len(ordered) != 1 else ''})", level=1)
        for img_idx, image in enumerate(ordered):
            if img_idx and page_break:
                doc.add_page_break()
            doc.add_picture(str(image), width=Inches(6))
    doc.save(out_path)
    return out_path


def run_chart_book(p):
    """由项目 src/8.pdf_viz/8.6doc_viz.py 调用。p 为本次项目状态。"""
    if not getattr(p, "CHART_DOC", True) and not getattr(p, "SIGGROUP_DOC", True):
        return
    today = date.today().strftime("%Y-%m-%d")
    page_break = getattr(p, "CHART_DOC_PAGE_BREAK", False)
    siggroup_prefix = getattr(p, "siggroup_dir_resolved", getattr(p, "SIGGROUP_DIR", "siggroup"))
    siggroup_prefix = str(siggroup_prefix).strip().strip("/\\") if siggroup_prefix else ""
    active_map = getattr(p, "active_chart_groups", getattr(p, "CHART_GROUPS", {})) or {}

    created = []
    siggroup_sections = []

    for folder, images in p.images.items():
        leaf = Path(folder).name
        sec_label = active_map[folder][0] if folder in active_map else leaf
        if getattr(p, "CHART_DOC", True):
            target = p.output / folder / f"report_for_{leaf}.docx"
            heading = f"Draft Survey Report: {p.SURVEY_NAME} — {sec_label} ({today})"
            saved = chart_book(images, target, heading, page_break=page_break)
            if saved is not None:
                created.append(f"output/{folder}/{saved.name} ({len(images)} chart(s))")

        is_sig_sub = bool(siggroup_prefix and str(folder).startswith(f"{siggroup_prefix}/"))
        if is_sig_sub and images:
            siggroup_sections.append((sec_label, images))

    # 生成一览全部分组显著差异的汇总 Word 图册 output/siggroup/report_for_siggroup.docx
    if siggroup_prefix and getattr(p, "SIGGROUP_DOC", True) and siggroup_sections:
        pts = getattr(p, "siggroup_min_points", 10)
        rule = getattr(p, "siggroup_rule_resolved", getattr(p, "SIGGROUP_RULE", "either"))
        rule_desc = {
            "either": f"statistically significant (p < 0.01) OR practical difference >= {pts} percentage points",
            "both": f"statistically significant (p < 0.01) AND practical difference >= {pts} percentage points",
            "stat": "statistically significant (p < 0.01)",
            "practical": f"practical difference >= {pts} percentage points",
        }.get(str(rule).lower(), f"p < 0.01 or >= {pts}pp")
        total_sig = sum(len(imgs) for _, imgs in siggroup_sections)
        intro = (
            f"Summary of all {total_sig} significant subgroup comparison chart(s) across "
            f"{len(siggroup_sections)} demographic/crosstab dimension(s) ({rule_desc}). "
            f"Individual group PNGs are saved under output/{siggroup_prefix}/<group>/."
        )
        master_target = p.output / siggroup_prefix / f"report_for_{siggroup_prefix}.docx"
        master_heading = f"Significant Group Differences: {p.SURVEY_NAME} ({today})"
        saved_master = siggroup_chart_book(
            siggroup_sections,
            master_target,
            master_heading,
            intro_text=intro,
            page_break=page_break,
        )
        if saved_master is not None:
            p.siggroup_doc = saved_master
            created.insert(0, f"output/{siggroup_prefix}/{saved_master.name} (consolidated {len(siggroup_sections)} group(s) / {total_sig} chart(s))")

    if created:
        print(f" [Word chartbooks: {', '.join(created)}]", end="", flush=True)
