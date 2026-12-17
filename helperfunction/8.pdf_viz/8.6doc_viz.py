from datetime import date
from pathlib import Path
import re
import pandas as pd


def _natural_sort_key(path):
    name = Path(path).name
    return [int(tok) if tok.isdigit() else tok.lower() for tok in re.split(r"(\d+)", name)]


def chart_book(images, output, title, page_break=False):
    valid_images = [Path(img) for img in images if Path(img).is_file()]
    if not valid_images:
        return None
    try:
        from docx import Document
        from docx.shared import Inches
    except ImportError as exc:
        raise ImportError('Exporting Word chartbooks (.docx) requires python-docx. Install via: pip install "survey-assess[viz]"') from exc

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


def siggroup_chart_book(
    grouped_images, output, title, intro_text=None, page_break=False, *,
    forest_images=None, effects_summary=None, skipped_dimensions=None,
):
    breakdown_sections = [(str(label), sorted([Path(img) for img in imgs if Path(img).is_file()], key=_natural_sort_key)) for label, imgs in (grouped_images or ())]
    breakdown_sections = [(l, v) for l, v in breakdown_sections if v]
    forest_sections = [(str(label), sorted([Path(img) for img in imgs if Path(img).is_file()], key=_natural_sort_key)) for label, imgs in (forest_images or ())]
    forest_sections = [(l, v) for l, v in forest_sections if v]
    if not breakdown_sections and not forest_sections:
        return None

    try:
        from docx import Document
        from docx.shared import Inches
    except ImportError as exc:
        raise ImportError('Exporting Word chartbooks (.docx) requires python-docx. Install via: pip install "survey-assess[viz]"') from exc

    out_path = Path(output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    doc.add_heading(title, 0)
    total_breakdowns = sum(len(imgs) for _, imgs in breakdown_sections)
    total_forests = sum(len(imgs) for _, imgs in forest_sections)
    doc.add_paragraph(intro_text or f"Consolidated subgroup report: {total_forests} executive forest plot(s) and {total_breakdowns} selected subgroup breakdown chart(s).")

    if forest_sections:
        doc.add_heading("Part 1: Executive Forest Plot Overview", level=1)
        doc.add_paragraph(
            "Multi-item percentage-point difference (Δpp, 95% Newcombe-Wilson CI) forest plots across official "
            "demographic dimensions. Full statistics (Δpp, 95% CI, p-value, BH-FDR q-value, and OR) are exported in output/7.2group_effects.xlsx."
        )
        if effects_summary is not None and isinstance(effects_summary, pd.DataFrame) and not effects_summary.empty:
            cols = [c for c in ("demo_var", "comparison_mode", "n_items_evaluated", "n_meets_both", "n_unstable_small_n") if c in effects_summary.columns]
            if cols:
                tbl = doc.add_table(rows=1, cols=len(cols))
                hdr_labels = {"demo_var": "Demographic Dimension", "comparison_mode": "Comparison Rule", "n_items_evaluated": "Items Evaluated", "n_meets_both": "Passing Both Rules", "n_unstable_small_n": "Unstable / Small n"}
                for j, col in enumerate(cols):
                    tbl.rows[0].cells[j].text = hdr_labels.get(col, col)
                for _, r in effects_summary.iterrows():
                    row_cells = tbl.add_row().cells
                    for j, col in enumerate(cols):
                        row_cells[j].text = str(r[col])
                doc.add_paragraph("")
        for f_idx, (label, ordered) in enumerate(forest_sections):
            if f_idx > 0 and page_break:
                doc.add_page_break()
            doc.add_heading(f"{label} — Forest Plot Overview", level=2)
            for img_idx, image in enumerate(ordered):
                if img_idx and page_break:
                    doc.add_page_break()
                doc.add_picture(str(image), width=Inches(6.3))

    if forest_sections:
        doc.add_page_break()
        doc.add_heading("Part 2: Selected Subgroup Breakdowns", level=1)
        sub_level = 2
    else:
        sub_level = 1

    if breakdown_sections:
        for s_idx, (label, ordered) in enumerate(breakdown_sections):
            if s_idx > 0 and page_break:
                doc.add_page_break()
            doc.add_heading(f"{label} ({len(ordered)} chart{'s' if len(ordered) != 1 else ''})", level=sub_level)
            for img_idx, image in enumerate(ordered):
                if img_idx and page_break:
                    doc.add_page_break()
                doc.add_picture(str(image), width=Inches(6))
    else:
        doc.add_paragraph("No individual subgroup breakdown charts met the configured screening threshold for this survey.")

    if skipped_dimensions:
        skipped_clean = [str(s) for s in skipped_dimensions if str(s) not in {lbl for lbl, _ in breakdown_sections}]
        if skipped_clean:
            doc.add_paragraph("Dimensions with no individual items meeting both statistical and practical thresholds: " + ", ".join(skipped_clean) + ".")

    doc.save(out_path)
    return out_path


def run_chart_book(p):
    if not getattr(p, "CHART_DOC", True) and not getattr(p, "SIGGROUP_DOC", True):
        return
    today = date.today().strftime("%Y-%m-%d")
    page_break = getattr(p, "CHART_DOC_PAGE_BREAK", False)
    siggroup_prefix = getattr(p, "siggroup_dir_resolved", getattr(p, "SIGGROUP_DIR", "siggroup"))
    siggroup_prefix = str(siggroup_prefix).strip().strip("/\\") if siggroup_prefix else ""
    active_map = getattr(p, "active_chart_groups", getattr(p, "CHART_GROUPS", {})) or {}

    created, siggroup_sections = [], []
    for folder, images in p.images.items():
        leaf = Path(folder).name
        sec_label = active_map[folder][0] if folder in active_map else leaf
        if getattr(p, "CHART_DOC", True):
            saved = chart_book(images, p.output / folder / f"report_for_{leaf}.docx", f"Draft Survey Report: {p.SURVEY_NAME} — {sec_label} ({today})", page_break=page_break)
            if saved is not None:
                created.append(f"output/{folder}/{saved.name} ({len(images)} chart(s))")
        if siggroup_prefix and str(folder).startswith(f"{siggroup_prefix}/") and images:
            siggroup_sections.append((sec_label, images))

    forest_sections = list(getattr(p, "forest_images", None) or [])
    effects_summary = getattr(p, "group_effects_summary", None)
    skipped_dims = list(getattr(p, "siggroup_skipped", None) or [])

    if siggroup_prefix and getattr(p, "SIGGROUP_DOC", True) and (siggroup_sections or forest_sections):
        pts = getattr(p, "siggroup_min_points", 10)
        rule = getattr(p, "siggroup_rule_resolved", getattr(p, "SIGGROUP_RULE", "both"))
        alpha = getattr(p, "siggroup_alpha_resolved", getattr(p, "SIGGROUP_ALPHA", 0.05))
        use_fdr = getattr(p, "siggroup_use_fdr_resolved", getattr(p, "SIGGROUP_USE_FDR", False))
        min_sub_n = getattr(p, "siggroup_min_subgroup_n_resolved", getattr(p, "SIGGROUP_MIN_SUBGROUP_N", 10))
        stat_str = f"BH-FDR q < {alpha:g}" if use_fdr else f"p < {alpha:g}"
        rule_desc = {
            "both": f"statistically significant ({stat_str}) AND practical difference >= {pts:g}pp (subgroup n >= {min_sub_n})",
            "either": f"statistically significant ({stat_str}) OR practical difference >= {pts:g}pp (subgroup n >= {min_sub_n})",
            "stat": f"statistically significant ({stat_str}, subgroup n >= {min_sub_n})",
            "practical": f"practical difference >= {pts:g}pp (subgroup n >= {min_sub_n})",
        }.get(str(rule).lower(), f"{stat_str} and >= {pts:g}pp")
        total_sig = sum(len(imgs) for _, imgs in siggroup_sections)
        total_forest = sum(len(imgs) for _, imgs in forest_sections)
        intro = (
            f"Two-part subgroup comparison report: Part 1 presents {total_forest} executive multi-item forest plot(s) "
            f"(Δpp + 95% CI, backed by output/7.2group_effects.xlsx); Part 2 presents {total_sig} selected subgroup "
            f"breakdown chart(s) across {len(siggroup_sections)} demographic dimension(s) meeting {rule_desc}."
        )
        saved_master = siggroup_chart_book(
            siggroup_sections, p.output / siggroup_prefix / f"report_for_{siggroup_prefix}.docx",
            f"Significant Group Differences: {p.SURVEY_NAME} ({today})",
            intro_text=intro, page_break=page_break,
            forest_images=forest_sections, effects_summary=effects_summary, skipped_dimensions=skipped_dims,
        )
        if saved_master is not None:
            p.siggroup_doc = saved_master
            created.insert(0, f"output/{siggroup_prefix}/{saved_master.name} (Part 1: {total_forest} forest plot(s), Part 2: {total_sig} breakdown chart(s))")

    if created:
        print(f" [Word chartbooks: {', '.join(created)}]", end="", flush=True)
