"""第 8.7 / 9.0 步：自动生成可即刻渲染的报告初稿（.ipynb）以及 Step 9/10 AI 一键出稿提示词。

在 `survey run --through 8` 末尾自动执行（100% 纯 Python，无需 Quarto）：
1. 导出 `output/9.0_report_draft.ipynb`：
   - 按章节排好精确的相对图片路径 `![](../../output/year/<png>)` / `![](../../output/overall/<png>)`；
   - 自动附带 `## Significant Group Differences` 章节，按分组嵌入 `![](../../output/siggroup/<group>/<png>)`
     及 `output/7.1tableau.xlsx` 核对数字（百分比、N=、p 值与百分点差）；
2. 若 `src/9pdf/9.1_2dynamic.ipynb` 仍为未编辑的模板占位稿，自动同步填入上述初稿（已手改过则绝不覆盖）；
3. 导出 `data/9.0_ai_report_prompt.txt` 与 `data/10.0_ai_ppt_prompt.txt`：上传给 AI 后直接生成可下载的
   `9.1_2dynamic.ipynb` / `10.1dynamic.ipynb`（含精确 `../../output/siggroup/<group>/<png>` 与 `siggroup/<group>/<png>` 路径）。
"""
import json
from pathlib import Path
import re
import pandas as pd

_TEMPLATE_PLACEHOLDER_MARKER = "[Summarize the target population (N), valid responses (n)"


def _natural_sort_key(path: Path):
    return [int(tok) if tok.isdigit() else tok.lower() for tok in re.split(r"(\d+)", path.name)]


def _norm_question_slug(text: str) -> str:
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", str(text).lower())


def _match_image_to_question(img_path: Path, questions: list[str]) -> str | None:
    """将 8.2–8.5 生成的图片文件名（如 regular_1_Advising_satisfaction.png）匹配回精确题干。"""
    stem = img_path.stem
    stem = re.sub(r"_part\d+$", "", stem)
    stem = re.sub(r"^(?:regular|stacked|subanswer|numeric)_\d+_", "", stem)
    slug = _norm_question_slug(stem)
    if not slug:
        return None
    best_q = None
    best_score = 0
    for q in questions:
        q_slug = _norm_question_slug(q)
        if not q_slug:
            continue
        if q_slug == slug:
            return q
        if q_slug.startswith(slug) or slug.startswith(q_slug):
            score = min(len(q_slug), len(slug))
            if score > best_score:
                best_score = score
                best_q = q
    return best_q


def _discover_chart_images(output_dir: Path, p_images: dict | None = None) -> dict[str, list[Path]]:
    """递归收集各分组目录下的 PNG 图表路径（兼容 output/year/*.png 与 output/siggroup/<group>/*.png）。"""
    found: dict[str, list[Path]] = {}
    if p_images:
        for folder, paths in p_images.items():
            valid = sorted({Path(x) for x in paths if Path(x).is_file()}, key=_natural_sort_key)
            if valid:
                key = str(folder).replace("\\", "/").strip("/")
                found[key] = valid
    if not found and output_dir.is_dir():
        # 递归发现所有包含 PNG 的子目录（如 overall, year, siggroup/class_level, siggroup/residency）
        by_dir: dict[str, list[Path]] = {}
        for png in output_dir.rglob("*.png"):
            if not png.is_file() or png.name.startswith("._"):
                continue
            rel_parent = png.parent.relative_to(output_dir).as_posix()
            if rel_parent == ".":
                continue
            by_dir.setdefault(rel_parent, []).append(png)
        for rel_dir in sorted(by_dir):
            found[rel_dir] = sorted(by_dir[rel_dir], key=_natural_sort_key)
    return found


def _folder_display_label(folder: str, table: pd.DataFrame | None = None) -> str:
    leaf = Path(folder).name
    if table is not None and not table.empty and "group_sec" in table.columns:
        leaf_norm = re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", leaf.lower())
        for gsec in table["group_sec"].dropna().astype(str).unique():
            if re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", gsec.lower()) == leaf_norm:
                return gsec
    return leaf.replace("_", " ").title()


def _summarize_question_facts(table: pd.DataFrame, question: str, focus_group: str | None = None) -> list[str]:
    """从 7.1tableau 表提取单道题的已核对事实要点（Overall、历年变化、显著亚组差异）。"""
    if table is None or table.empty or not question:
        return []
    sub = table.loc[table["question"].astype(str).eq(str(question))].copy()
    if sub.empty:
        return []
    lines: list[str] = []

    if focus_group:
        fg_norm = re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", str(focus_group).lower())
        demo = sub.loc[
            sub["group_sec"].astype(str).map(lambda s: re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", s.lower()) == fg_norm)
            & sub["percent"].notna()
        ]
        if not demo.empty:
            sig_parts = []
            for ans, g in demo.groupby("answer", sort=False):
                if len(g) < 2:
                    continue
                hi = g.loc[g["percent"].idxmax()]
                lo = g.loc[g["percent"].idxmin()]
                star = str(g["sig"].dropna().iloc[0]).strip() if "sig" in g.columns and g["sig"].notna().any() else ""
                pp_val = g["range_pp"].dropna().iloc[0] if "range_pp" in g.columns and g["range_pp"].notna().any() else None
                tags = [t for t in (star, f"{pp_val:g}pp gap" if pd.notna(pp_val) else "") if t]
                tag_str = f" ({', '.join(tags)})" if tags else ""
                hi_n = f", N={int(hi['total_n'])}" if pd.notna(hi.get("total_n")) else ""
                lo_n = f", N={int(lo['total_n'])}" if pd.notna(lo.get("total_n")) else ""
                sig_parts.append(
                    f"{ans}{tag_str}: highest **{hi['group_detail']} {hi['percent_txt']}**{hi_n} "
                    f"vs. lowest **{lo['group_detail']} {lo['percent_txt']}**{lo_n}"
                )
                if len(sig_parts) >= 4:
                    break
            if sig_parts:
                lines.append(f"- **{focus_group} comparison:** " + "; ".join(sig_parts))
        return lines

    # 1) Overall
    ov = sub.loc[sub["group_sec"].astype(str).str.casefold().eq("overall") & sub["percent"].notna()]
    if not ov.empty:
        items = []
        for _, r in ov.head(6).iterrows():
            ans = str(r["answer"])
            sub_a = str(r["subanswer"]) if "subanswer" in r and pd.notna(r["subanswer"]) and str(r["subanswer"]).strip() else ""
            label = f"{sub_a} ({ans})" if sub_a else ans
            n_txt = f", N={int(r['total_n'])}" if pd.notna(r.get("total_n")) else ""
            items.append(f"{label}: **{r['percent_txt']}**{n_txt}")
        lines.append("- **Overall:** " + "; ".join(items))

    # 2) Multi-year trend
    yr = sub.loc[sub["group_sec"].astype(str).str.casefold().eq("year") & sub["percent"].notna()].copy()
    if not yr.empty and yr["group_detail"].nunique() >= 2:
        yr["_yr_num"] = pd.to_numeric(yr["group_detail"], errors="coerce")
        yr = yr.sort_values(["answer", "_yr_num", "group_detail"], kind="stable")
        yr_parts = []
        for ans, g in yr.groupby("answer", sort=False):
            if len(g) < 2:
                continue
            pts = [f"{r['group_detail']}={r['percent_txt']}" for _, r in g.iterrows()]
            delta_pp = round((float(g["percent"].iloc[-1]) - float(g["percent"].iloc[0])) * 100.0)
            sign = "+" if delta_pp > 0 else ""
            yr_parts.append(f"{ans} ({' → '.join(pts)}, {sign}{delta_pp}pp)")
            if len(yr_parts) >= 4:
                break
        if yr_parts:
            lines.append("- **Trend across years:** " + "; ".join(yr_parts))

    # 3) Statistically or practically notable subgroup differences
    demo = sub.loc[
        ~sub["group_sec"].astype(str).str.casefold().isin({"overall", "year"})
        & sub["percent"].notna()
    ]
    if not demo.empty:
        sig_col = demo["sig"].fillna("").astype(str).str.strip() if "sig" in demo.columns else pd.Series("", index=demo.index)
        pp_col = demo["range_pp"].ge(10).fillna(False) if "range_pp" in demo.columns else pd.Series(False, index=demo.index)
        sig_rows = demo.loc[sig_col.ne("") | pp_col]
        if not sig_rows.empty:
            sig_parts = []
            for (gsec, ans), g in sig_rows.groupby(["group_sec", "answer"], sort=False):
                if len(g) < 2:
                    continue
                star = str(g["sig"].dropna().iloc[0]).strip() if "sig" in g.columns and g["sig"].notna().any() else ""
                pp_v = g["range_pp"].dropna().iloc[0] if "range_pp" in g.columns and g["range_pp"].notna().any() else None
                tag = star or (f"{pp_v:g}pp" if pd.notna(pp_v) else "")
                hi = g.loc[g["percent"].idxmax()]
                lo = g.loc[g["percent"].idxmin()]
                sig_parts.append(
                    f"{gsec} ({ans}" + (f", {tag}" if tag else "") + f"): highest {hi['group_detail']} {hi['percent_txt']} vs. lowest {lo['group_detail']} {lo['percent_txt']}"
                )
                if len(sig_parts) >= 3:
                    break
            if sig_parts:
                lines.append("- **Notable subgroup differences:** " + "; ".join(sig_parts))

    return lines


def _collect_project_overview(table: pd.DataFrame, survey_name: str, year, mask_n: int) -> dict:
    """提取全项目概览指标供报告初稿与 AI 提示词共用。"""
    if table is None or table.empty:
        return {"survey_name": survey_name, "year": year, "mask_n": mask_n, "n_questions": 0, "n_range": "N/A", "years": [], "sig_highlights": []}
    ov = table.loc[table["group_sec"].astype(str).str.casefold().eq("overall") & table["percent"].notna()]
    ns = ov["total_n"].dropna().astype(int) if "total_n" in ov.columns else pd.Series(dtype=int)
    n_range = f"{int(ns.min())}–{int(ns.max())}" if not ns.empty and ns.min() != ns.max() else (str(int(ns.iloc[0])) if not ns.empty else "N/A")

    yr_rows = table.loc[table["group_sec"].astype(str).str.casefold().eq("year") & table["percent"].notna()]
    years = sorted(yr_rows["group_detail"].dropna().astype(str).unique().tolist())

    sig_highlights = []
    if "sig" in table.columns:
        sig_df = table.loc[table["sig"].fillna("").astype(str).str.strip().ne("") & table["percent"].notna()]
        for (q, ans, gsec), g in sig_df.groupby(["question", "answer", "group_sec"], sort=False):
            if len(g) < 2:
                continue
            hi = g.loc[g["percent"].idxmax()]
            lo = g.loc[g["percent"].idxmin()]
            star = str(g["sig"].iloc[0])
            sig_highlights.append(
                f"{q} [{ans}] by {gsec} ({star}): {hi['group_detail']} {hi['percent_txt']} vs. {lo['group_detail']} {lo['percent_txt']}"
            )
            if len(sig_highlights) >= 8:
                break

    return {
        "survey_name": survey_name,
        "year": year,
        "mask_n": mask_n,
        "n_questions": int(table["question"].dropna().nunique()),
        "n_range": n_range,
        "years": years,
        "sig_highlights": sig_highlights,
    }


def _select_primary_chart_folder(chart_images: dict[str, list[Path]]) -> str | None:
    if not chart_images:
        return None
    for pref in ("year", "overall"):
        if pref in chart_images:
            return pref
    return next(iter(chart_images))


def _partition_subgroup_folders(chart_images: dict[str, list[Path]], primary_folder: str | None) -> tuple[list[str], list[str]]:
    """区分 siggroup/* 显著差异分组子目录与其他附加目录（如 overall）。"""
    sig_folders = []
    other_folders = []
    for fld in chart_images:
        if fld == primary_folder:
            continue
        if "/" in fld or fld.lower() not in {"overall", "year"}:
            sig_folders.append(fld)
        else:
            other_folders.append(fld)
    return sig_folders, other_folders


def build_report_draft_notebook(
    table: pd.DataFrame,
    chart_images: dict[str, list[Path]],
    survey_name: str,
    year,
    mask_n: int = 5,
) -> dict:
    """生成可直接由 Quarto 渲染的标准 nbformat-4 Jupyter 报告初稿字典（含总体/年度趋势 + siggroup 显著差异图）。"""
    overview = _collect_project_overview(table, survey_name, year, mask_n)
    questions = table["question"].dropna().astype(str).unique().tolist() if table is not None and not table.empty else []

    q_to_sec = {}
    if table is not None and not table.empty and "subsec_txt" in table.columns:
        for q, sub in table.groupby("question", sort=False):
            sec_raw = str(sub["subsec_txt"].dropna().iloc[0]) if sub["subsec_txt"].notna().any() else "Findings"
            sec_label = sec_raw.split(".", 1)[0].strip() if "." in sec_raw else sec_raw
            q_to_sec[str(q)] = sec_label or "Findings"

    cells = []
    # Cell 0: Executive Summary
    yr_str = ", ".join(overview["years"]) if overview["years"] else str(year)
    exec_lines = [
        f"# Executive Summary — {survey_name} ({year})\n",
        "\n",
        f"- **Survey Year(s) Covered:** {yr_str}\n",
        f"- **Valid Respondents per Item (`N`):** {overview['n_range']} across {overview['n_questions']} analyzed question(s)\n",
        f"- **Privacy Masking Rule:** Subgroups with effective sample size `N < {mask_n}` are suppressed (`masked`) to protect respondent confidentiality.\n",
        "\n",
    ]
    if overview["sig_highlights"]:
        exec_lines.append("### Notable Statistically Significant Group Differences\n\n")
        for h in overview["sig_highlights"][:5]:
            exec_lines.append(f"- {h}\n")
        exec_lines.append("\n")
    exec_lines.append(
        "> *Auto-generated draft from `output/7.1tableau.xlsx` and Stage 8 charts (including `output/siggroup/`). "
        "Edit directly or upload `data/9.0_ai_report_prompt.txt` to an AI assistant for polished executive prose.*\n"
    )
    cells.append({"cell_type": "markdown", "id": "report-exec", "metadata": {}, "source": exec_lines})

    # Main Findings cells grouped by section from primary chart folder
    primary_folder = _select_primary_chart_folder(chart_images)
    sec_buckets: dict[str, list[tuple[Path, str | None]]] = {}
    if primary_folder:
        for img in chart_images[primary_folder]:
            q = _match_image_to_question(img, questions)
            sec = q_to_sec.get(q, "Key Findings") if q else "Key Findings"
            sec_buckets.setdefault(sec, []).append((img, q))

    if sec_buckets:
        for s_idx, (sec_name, items) in enumerate(sec_buckets.items(), 1):
            src_lines = [f"## {sec_name}\n\n"]
            for img, q in items:
                rel_img = f"../../output/{primary_folder}/{img.name}"
                if q:
                    src_lines.append(f"### {q}\n\n")
                src_lines.append(f"![]({rel_img})\n\n")
                facts = _summarize_question_facts(table, q) if q else []
                if facts:
                    for f_line in facts:
                        src_lines.append(f_line + "\n")
                    src_lines.append("\n")
            cells.append({"cell_type": "markdown", "id": f"report-sec-{s_idx}", "metadata": {}, "source": src_lines})
    else:
        cells.append({
            "cell_type": "markdown",
            "id": "report-findings",
            "metadata": {},
            "source": [
                "## Key Findings\n\n",
                "*(No Stage 8 PNG charts detected yet; run `survey run --through 8` to populate figures automatically.)*\n",
            ],
        })

    # Significant Group Comparison section embedding output/siggroup/<group>/*.png directly!
    sig_folders, other_folders = _partition_subgroup_folders(chart_images, primary_folder)
    if sig_folders:
        sig_lines = [
            "## Significant Group Differences\n\n",
            "> *Consolidated Word chart book available at `output/siggroup/report_for_siggroup.docx`.*\n\n",
        ]
        for fld in sig_folders:
            grp_label = _folder_display_label(fld, table)
            sig_lines.append(f"### By {grp_label}\n\n")
            for img in chart_images[fld]:
                q = _match_image_to_question(img, questions)
                rel_img = f"../../output/{fld}/{img.name}"
                sig_lines.append(f"![]({rel_img})\n\n")
                facts = _summarize_question_facts(table, q, focus_group=grp_label) if q else []
                if facts:
                    for f_line in facts:
                        sig_lines.append(f_line + "\n")
                    sig_lines.append("\n")
        cells.append({"cell_type": "markdown", "id": "report-siggroups", "metadata": {}, "source": sig_lines})

    if other_folders:
        extra_lines = ["## Additional Chart Books Available\n\n"]
        for fld in other_folders:
            leaf = Path(fld).name
            extra_lines.append(f"- **`output/{fld}/`**: {len(chart_images[fld])} chart(s) + `report_for_{leaf}.docx`\n")
        cells.append({"cell_type": "markdown", "id": "report-extra", "metadata": {}, "source": extra_lines})

    # Qualitative + Conclusion placeholders
    cells.append({
        "cell_type": "markdown",
        "id": "report-qual",
        "metadata": {},
        "source": [
            "## Open-Ended Feedback\n\n",
            "*Optional (Step 11): Add verified, de-identified qualitative themes and illustrative quotes from `src/11qual/11.1_1rawtx.txt`.*\n",
        ],
    })
    cells.append({
        "cell_type": "markdown",
        "id": "report-conclusion",
        "metadata": {},
        "source": [
            "## Conclusion and Recommendations\n\n",
            "- Prioritize action items directly tied to the lowest-scoring or declining indicators above.\n",
            "- Follow up with relevant campus units on statistically significant subgroup gaps.\n",
        ],
    })

    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        },
        "cells": cells,
    }


def _build_verified_catalog_lines(table: pd.DataFrame, chart_images: dict[str, list[Path]]) -> tuple[str, str]:
    """为 Step 9 / Step 10 AI 提示词整理精确图片路径（含 siggroup/<group>/）与已核对统计事实清单。"""
    questions = table["question"].dropna().astype(str).unique().tolist() if table is not None and not table.empty else []
    primary = _select_primary_chart_folder(chart_images)

    report_items = []
    ppt_items = []
    if primary:
        for img in chart_images[primary]:
            q = _match_image_to_question(img, questions)
            facts = _summarize_question_facts(table, q) if q else []
            fact_block = "\n".join(f"  {line}" for line in facts) if facts else "  (See chart image / 7.1tableau.xlsx)"
            report_items.append(f"- Image path: `../../output/{primary}/{img.name}`\n  Question: {q or img.stem}\n{fact_block}")
            ppt_items.append(f"- Image path (relative to output/): `{primary}/{img.name}`\n  Question: {q or img.stem}\n{fact_block}")

    sig_folders, other_folders = _partition_subgroup_folders(chart_images, primary)
    sig_rep_items = []
    sig_ppt_items = []
    for fld in sig_folders:
        grp_label = _folder_display_label(fld, table)
        for img in chart_images[fld][:20]:
            q = _match_image_to_question(img, questions)
            facts = _summarize_question_facts(table, q, focus_group=grp_label) if q else []
            fact_block = "\n".join(f"  {line}" for line in facts) if facts else f"  (Subgroup: {grp_label}; see 7.1tableau.xlsx)"
            sig_rep_items.append(
                f"- Group: {grp_label} | Image path: `../../output/{fld}/{img.name}`\n  Question: {q or img.stem}\n{fact_block}"
            )
            sig_ppt_items.append(
                f"- Group: {grp_label} | Image path (relative to output/): `{fld}/{img.name}`\n  Question: {q or img.stem}\n{fact_block}"
            )

    extra_imgs = []
    for fld in other_folders:
        for img in chart_images[fld][:15]:
            extra_imgs.append(f"- `{fld}/{img.name}` (report path: `../../output/{fld}/{img.name}`)")

    rep_txt = "\n".join(report_items) if report_items else "(No primary PNG charts found)"
    ppt_txt = "\n".join(ppt_items) if ppt_items else "(No primary PNG charts found)"
    if sig_rep_items:
        rep_txt += "\n\n=== Significant Group Comparison Charts (output/siggroup/<group>/) ===\n" + "\n".join(sig_rep_items)
        ppt_txt += "\n\n=== Significant Group Comparison Charts (relative to output/: siggroup/<group>/) ===\n" + "\n".join(sig_ppt_items)
    if extra_imgs:
        extra_block = "\n\n=== Additional chart images (optional) ===\n" + "\n".join(extra_imgs)
        rep_txt += extra_block
        ppt_txt += extra_block
    return rep_txt, ppt_txt


def build_ai_report_prompt(
    table: pd.DataFrame,
    chart_images: dict[str, list[Path]],
    survey_name: str,
    year,
    mask_n: int = 5,
) -> str:
    """生成可直接传给 AI 输出可下载 `9.1_2dynamic.ipynb` 的 Step 9 报告提示词。"""
    ov = _collect_project_overview(table, survey_name, year, mask_n)
    rep_catalog, _ = _build_verified_catalog_lines(table, chart_images)
    return (
        f"Task: Write a polished, action-oriented Institutional Research (IR) report for **{survey_name} ({year})** "
        "and generate a ready-to-download Jupyter notebook named **`9.1_2dynamic.ipynb`** so I can drop it directly into "
        "`src/9pdf/` and render PDF/DOCX via `survey run --through 9`.\n\n"
        "Output format (REQUIRED):\n"
        "- Generate and provide a downloadable valid nbformat-4 Jupyter notebook file named `9.1_2dynamic.ipynb` (Markdown cells only; no code cells needed).\n"
        "- Required top-level sections: `# Executive Summary`, thematic `## <Section>` findings chapters, `## Significant Group Differences` (when `output/siggroup/<group>/` charts are listed below), `## Open-Ended Feedback` (short placeholder if qualitative data not yet added), and `## Conclusion and Recommendations`.\n"
        "- Embed every chart using the EXACT relative Markdown path listed below: `![](../../output/<folder>/<exact_filename>.png)` (e.g., `![](../../output/year/<file>.png)` for main trends and `![](../../output/siggroup/<group>/<file>.png)` for subgroup differences) followed by a blank line and 1 cohesive analytical narrative paragraph (no bullet lists inside chart narratives).\n\n"
        "Strict accuracy & IR style rules:\n"
        "1. Use ONLY the verified numbers below (NEVER invent percentages, sample sizes, or p-values).\n"
        "2. Copy every image path STRICTLY verbatim in the exact order listed.\n"
        f"3. Note in the Executive Summary that subgroups with `N < {mask_n}` are masked for respondent privacy (overall valid `N` per item: {ov['n_range']}).\n"
        "4. Write in concise, objective, action-oriented higher-education IR prose suitable for senior leadership and campus units.\n\n"
        f"=== Verified Charts & Facts for {survey_name} ({year}) ===\n{rep_catalog}\n"
    )


def build_ai_ppt_prompt(
    table: pd.DataFrame,
    chart_images: dict[str, list[Path]],
    survey_name: str,
    year,
    mask_n: int = 5,
) -> str:
    """生成可直接传给 AI 输出可下载 `10.1dynamic.ipynb` 的 Step 10 PPT 提示词。"""
    _, ppt_catalog = _build_verified_catalog_lines(table, chart_images)
    return (
        f"Task: Create an executive PowerPoint deck definition for **{survey_name} ({year})** "
        "and generate a ready-to-download Jupyter notebook named **`10.1dynamic.ipynb`** so I can drop it directly into "
        "`src/10ppt/` and render PPTX via `survey run --through 10`.\n\n"
        "Output format (REQUIRED):\n"
        "- Generate and provide a downloadable valid nbformat-4 Jupyter notebook file named `10.1dynamic.ipynb` containing ONE Python code cell that defines ONLY literal values (no imports, no functions, no expressions) for:\n"
        "  - `survey_title = \"...\"`\n"
        "  - `author = \"Office of Institutional Research\"`\n"
        "  - `author_email = \"\"`\n"
        "  - `slides = [{\"title\": \"...\", \"points\": [\"...\", ...], \"image\": \"<folder>/<exact_filename>.png\"}, ...]`\n\n"
        "Strict rules (CRITICAL — `10.2render_ppttemplate.py` parses this cell via `ast.literal_eval`):\n"
        "1. Every variable MUST be a pure Python literal (strings, lists, dicts). Do NOT use f-strings or variables inside `slides`.\n"
        "2. Every non-empty `image` value MUST be copied STRICTLY verbatim from `Image path (relative to output/)` below (e.g., `\"year/regular_1_Advising.png\"` or `\"siggroup/class_level/regular_1_Advising.png\"`; use `\"\"` for text-only overview/recommendation slides).\n"
        "3. Keep each slide crisp: 1 short takeaway title (3–7 words) + 3–4 single-line bullets covering Growth/Strength, Opportunity/Gap (citing exact `%` and `N=`), and 1 concrete Action item.\n"
        f"4. Never fabricate numbers; note privacy masking (`N < {mask_n}`) on the overview slide.\n\n"
        f"=== Verified Charts & Facts for {survey_name} ({year}) ===\n{ppt_catalog}\n"
    )


def _is_untouched_template_notebook(nb_path: Path) -> bool:
    if not nb_path.is_file():
        return True
    try:
        text = nb_path.read_text(encoding="utf-8")
        return _TEMPLATE_PLACEHOLDER_MARKER in text
    except Exception:
        return False


def run_prep_report_draft(p):
    """由 pipeline 8.pdf_viz/8.7prep_report.py 在 --through 8 末尾自动调用。"""
    out_dir = Path(p.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    chart_images = _discover_chart_images(out_dir, getattr(p, "images", None))
    table = getattr(p, "table", None)
    if table is None:
        tab_path = out_dir / "7.1tableau.xlsx"
        if tab_path.is_file():
            table = pd.read_excel(tab_path)
    survey_name = getattr(p, "SURVEY_NAME", p.PROJECT.name)
    year = getattr(p, "YEAR", "")
    mask_n = int(getattr(p, "MASK_N", 5))

    nb_dict = build_report_draft_notebook(table, chart_images, survey_name, year, mask_n)
    draft_path = out_dir / "9.0_report_draft.ipynb"
    draft_path.write_text(json.dumps(nb_dict, ensure_ascii=False, indent=1), encoding="utf-8")

    # 若 src/9pdf/9.1_2dynamic.ipynb 还是未编辑的初始模板，自动同步预填，开箱即渲染
    target_nb = p.PROJECT / "src" / "9pdf" / "9.1_2dynamic.ipynb"
    synced_src = False
    if _is_untouched_template_notebook(target_nb):
        target_nb.parent.mkdir(parents=True, exist_ok=True)
        target_nb.write_text(json.dumps(nb_dict, ensure_ascii=False, indent=1), encoding="utf-8")
        synced_src = True

    data_dir = p.PROJECT / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "9.0_ai_report_prompt.txt").write_text(
        build_ai_report_prompt(table, chart_images, survey_name, year, mask_n), encoding="utf-8"
    )
    (data_dir / "10.0_ai_ppt_prompt.txt").write_text(
        build_ai_ppt_prompt(table, chart_images, survey_name, year, mask_n), encoding="utf-8"
    )

    extra = " + pre-populated src/9pdf/9.1_2dynamic.ipynb" if synced_src else " (kept user-edited src/9pdf/9.1_2dynamic.ipynb)"
    print(
        f" [Generated output/9.0_report_draft.ipynb, data/9.0_ai_report_prompt.txt, data/10.0_ai_ppt_prompt.txt{extra}]",
        end="",
        flush=True,
    )
