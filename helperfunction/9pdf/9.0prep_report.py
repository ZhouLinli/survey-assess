"""Stage 8.7 / 9.0: Auto-generate Quarto-ready report draft (.ipynb) and Step 9/10 AI drop-in prompts."""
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
    stem = re.sub(r"^(?:regular|stacked|subanswer|numeric)_\d+_", "", re.sub(r"_part\d+$", "", img_path.stem))
    slug = _norm_question_slug(stem)
    if not slug:
        return None
    best_q, best_score = None, 0
    for q in questions:
        q_slug = _norm_question_slug(q)
        if not q_slug:
            continue
        if q_slug == slug:
            return q
        if q_slug.startswith(slug) or slug.startswith(q_slug):
            score = min(len(q_slug), len(slug))
            if score > best_score:
                best_score, best_q = score, q
    return best_q


def _discover_chart_images(output_dir: Path, p_images: dict | None = None) -> dict[str, list[Path]]:
    found: dict[str, list[Path]] = {}
    if p_images:
        for folder, paths in p_images.items():
            valid = sorted({Path(x) for x in paths if Path(x).is_file()}, key=_natural_sort_key)
            if valid:
                found[str(folder).replace("\\", "/").strip("/")] = valid
    if output_dir.is_dir():
        by_dir: dict[str, list[Path]] = {}
        for png in output_dir.rglob("*.png"):
            if not png.is_file() or png.name.startswith("._"):
                continue
            rel_parent = png.parent.relative_to(output_dir).as_posix()
            if rel_parent != ".":
                by_dir.setdefault(rel_parent, []).append(png)
        for rel_dir in sorted(by_dir):
            if rel_dir not in found:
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


def _summarize_group_effects_highlights(effects_df: pd.DataFrame | None, limit: int = 8) -> list[str]:
    if effects_df is None or effects_df.empty or "diff_pp" not in effects_df.columns:
        return []
    df = effects_df.copy()
    stable = df.loc[df["stability_flag"].astype(str).eq("Stable")] if "stability_flag" in df.columns else df
    qualifying = stable.loc[stable["meets_both_rule"].eq(True)] if "meets_both_rule" in stable.columns else stable
    if qualifying.empty:
        qualifying = stable.loc[stable["is_stat_sig"].eq(True)] if "is_stat_sig" in stable.columns else stable
    if qualifying.empty:
        return []

    use_adj = bool(qualifying["adjusted_enabled"].any() and qualifying["diff_pp_adj"].notna().any()) if "adjusted_enabled" in qualifying.columns else False
    d_col, lo_col, hi_col = ("diff_pp_adj", "ci_low_pp_adj", "ci_high_pp_adj") if use_adj else ("diff_pp", "ci_low_pp", "ci_high_pp")
    qualifying = qualifying.assign(_abs=pd.to_numeric(qualifying[d_col], errors="coerce").abs()).sort_values("_abs", ascending=False)

    lines = []
    for _, r in qualifying.head(limit).iterrows():
        est, lo, hi = float(r[d_col]), float(r[lo_col]), float(r[hi_col])
        tag = "Adjusted Δpp" if use_adj else "Δpp"
        or_val = r.get("or_adj" if use_adj else "or_unadj")
        or_txt = f", OR={float(or_val):.2f}" if pd.notna(or_val) and 0.01 <= float(or_val) <= 99 else ""
        lines.append(
            f"**{r['demo_var']}** — {r['question_label']}: "
            f"{r['target_group']} (n={int(r['target_n'])}) vs. {r['ref_group']} (n={int(r['ref_n'])}): "
            f"**{tag} = {est:+.1f}pp [95% CI: {lo:+.1f}, {hi:+.1f}]{or_txt}** (p={float(r['p_value']):.4g})"
        )
    return lines


def _summarize_question_facts(table: pd.DataFrame, question: str, focus_group: str | None = None) -> list[str]:
    if table is None or table.empty or not question:
        return []
    sub = table.loc[table["question"].astype(str).eq(str(question))].copy()
    if sub.empty:
        return []
    lines: list[str] = []

    if focus_group:
        fg_norm = re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", str(focus_group).lower())
        demo = sub.loc[sub["group_sec"].astype(str).map(lambda s: re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", s.lower()) == fg_norm) & sub["percent"].notna()]
        if not demo.empty:
            sig_parts = []
            for ans, g in demo.groupby("answer", sort=False):
                if len(g) < 2:
                    continue
                hi, lo = g.loc[g["percent"].idxmax()], g.loc[g["percent"].idxmin()]
                star = str(g["sig"].dropna().iloc[0]).strip() if "sig" in g.columns and g["sig"].notna().any() else ""
                pp_val = g["range_pp"].dropna().iloc[0] if "range_pp" in g.columns and g["range_pp"].notna().any() else None
                tags = [t for t in (star, f"{pp_val:g}pp gap" if pd.notna(pp_val) else "") if t]
                tag_str = f" ({', '.join(tags)})" if tags else ""
                hi_n = f", n={int(hi['total_n'])}" if pd.notna(hi.get("total_n")) else ""
                lo_n = f", n={int(lo['total_n'])}" if pd.notna(lo.get("total_n")) else ""
                sig_parts.append(f"{ans}{tag_str}: highest **{hi['group_detail']} {hi['percent_txt']}**{hi_n} vs. lowest **{lo['group_detail']} {lo['percent_txt']}**{lo_n}")
                if len(sig_parts) >= 4:
                    break
            if sig_parts:
                lines.append(f"- **{focus_group} comparison:** " + "; ".join(sig_parts))
        return lines

    ov = sub.loc[sub["group_sec"].astype(str).str.casefold().eq("overall") & sub["percent"].notna()]
    if not ov.empty:
        items = []
        for _, r in ov.head(6).iterrows():
            sub_a = str(r["subanswer"]) if "subanswer" in r and pd.notna(r["subanswer"]) and str(r["subanswer"]).strip() else ""
            label = f"{sub_a} ({r['answer']})" if sub_a else str(r["answer"])
            n_txt = f", N={int(r['total_n'])}" if pd.notna(r.get("total_n")) else ""
            items.append(f"{label}: **{r['percent_txt']}**{n_txt}")
        lines.append("- **Overall:** " + "; ".join(items))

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
            yr_parts.append(f"{ans} ({' → '.join(pts)}, {'+' if delta_pp > 0 else ''}{delta_pp}pp)")
            if len(yr_parts) >= 4:
                break
        if yr_parts:
            lines.append("- **Trend across years:** " + "; ".join(yr_parts))

    demo = sub.loc[~sub["group_sec"].astype(str).str.casefold().isin({"overall", "year"}) & sub["percent"].notna()]
    if not demo.empty:
        if "p_value" in demo.columns and demo["p_value"].notna().any():
            sig_col = demo["p_value"].lt(0.05).fillna(False)
        elif "sig" in demo.columns:
            sig_col = demo["sig"].fillna("").astype(str).str.strip().ne("")
        else:
            sig_col = pd.Series(False, index=demo.index)
        pp_col = demo["range_pp"].ge(10).fillna(False) if "range_pp" in demo.columns else pd.Series(False, index=demo.index)
        sig_rows = demo.loc[sig_col & pp_col]
        if sig_rows.empty:
            sig_rows = demo.loc[sig_col | pp_col]
        if not sig_rows.empty:
            sig_parts = []
            for (gsec, ans), g in sig_rows.groupby(["group_sec", "answer"], sort=False):
                if len(g) < 2:
                    continue
                pp_v = g["range_pp"].dropna().iloc[0] if "range_pp" in g.columns and g["range_pp"].notna().any() else None
                hi, lo = g.loc[g["percent"].idxmax()], g.loc[g["percent"].idxmin()]
                hi_n = f" (n={int(hi['total_n'])})" if pd.notna(hi.get("total_n")) else ""
                lo_n = f" (n={int(lo['total_n'])})" if pd.notna(lo.get("total_n")) else ""
                tag = f", {pp_v:g}pp gap" if pd.notna(pp_v) else ""
                sig_parts.append(f"{gsec} ({ans}{tag}): highest {hi['group_detail']} {hi['percent_txt']}{hi_n} vs. lowest {lo['group_detail']} {lo['percent_txt']}{lo_n}")
                if len(sig_parts) >= 3:
                    break
            if sig_parts:
                lines.append("- **Notable subgroup differences:** " + "; ".join(sig_parts))
    return lines


def _collect_project_overview(table: pd.DataFrame, survey_name: str, year, mask_n: int, effects_df: pd.DataFrame | None = None) -> dict:
    if table is None or table.empty:
        return {"survey_name": survey_name, "year": year, "mask_n": mask_n, "n_questions": 0, "n_range": "N/A", "years": [], "sig_highlights": [], "effect_highlights": []}
    ov = table.loc[table["group_sec"].astype(str).str.casefold().eq("overall") & table["percent"].notna()]
    ns = ov["total_n"].dropna().astype(int) if "total_n" in ov.columns else pd.Series(dtype=int)
    n_range = f"{int(ns.min())}–{int(ns.max())}" if not ns.empty and ns.min() != ns.max() else (str(int(ns.iloc[0])) if not ns.empty else "N/A")
    yr_rows = table.loc[table["group_sec"].astype(str).str.casefold().eq("year") & table["percent"].notna()]
    years = sorted(yr_rows["group_detail"].dropna().astype(str).unique().tolist())

    effect_highlights = _summarize_group_effects_highlights(effects_df, limit=6)
    sig_highlights = []
    if "sig" in table.columns:
        sig_df = table.loc[table["sig"].fillna("").astype(str).str.strip().ne("") & table["percent"].notna()]
        for (q, ans, gsec), g in sig_df.groupby(["question", "answer", "group_sec"], sort=False):
            if len(g) < 2:
                continue
            hi, lo = g.loc[g["percent"].idxmax()], g.loc[g["percent"].idxmin()]
            sig_highlights.append(f"{q} [{ans}] by {gsec} ({g['sig'].iloc[0]}): {hi['group_detail']} {hi['percent_txt']} vs. {lo['group_detail']} {lo['percent_txt']}")
            if len(sig_highlights) >= 8:
                break

    return {"survey_name": survey_name, "year": year, "mask_n": mask_n, "n_questions": int(table["question"].dropna().nunique()), "n_range": n_range, "years": years, "sig_highlights": sig_highlights, "effect_highlights": effect_highlights}


def _select_primary_chart_folder(chart_images: dict[str, list[Path]]) -> str | None:
    if not chart_images:
        return None
    for pref in ("year", "overall"):
        if pref in chart_images:
            return pref
    return next(iter(chart_images))


def _partition_subgroup_folders(chart_images: dict[str, list[Path]], primary_folder: str | None) -> tuple[list[str], list[str], list[str]]:
    forest_folders, sig_folders, other_folders = [], [], []
    for fld in chart_images:
        if fld == primary_folder:
            continue
        if fld.endswith("/_forest") or fld == "_forest":
            forest_folders.append(fld)
        elif "/" in fld or fld.lower() not in {"overall", "year"}:
            sig_folders.append(fld)
        else:
            other_folders.append(fld)
    return forest_folders, sig_folders, other_folders


def build_report_draft_notebook(table: pd.DataFrame, chart_images: dict[str, list[Path]], survey_name: str, year, mask_n: int = 5, effects_df: pd.DataFrame | None = None) -> dict:
    overview = _collect_project_overview(table, survey_name, year, mask_n, effects_df=effects_df)
    questions = table["question"].dropna().astype(str).unique().tolist() if table is not None and not table.empty else []

    q_to_sec = {}
    if table is not None and not table.empty and "subsec_txt" in table.columns:
        for q, sub in table.groupby("question", sort=False):
            sec_raw = str(sub["subsec_txt"].dropna().iloc[0]) if sub["subsec_txt"].notna().any() else "Findings"
            q_to_sec[str(q)] = (sec_raw.split(".", 1)[0].strip() if "." in sec_raw else sec_raw) or "Findings"

    cells = []
    yr_str = ", ".join(overview["years"]) if overview["years"] else str(year)
    exec_lines = [
        f"# Executive Summary — {survey_name} ({year})\n", "\n",
        f"- **Survey Year(s) Covered:** {yr_str}\n",
        f"- **Valid Respondents per Item (`N`):** {overview['n_range']} across {overview['n_questions']} analyzed question(s)\n",
        f"- **Privacy & Precision Rules:** Subgroups with `n < {mask_n}` are masked in `output/7.1tableau.xlsx`; subgroup equity charts require `n >= 10`, `p < 0.05`, and `>= 10pp` difference.\n", "\n",
    ]
    if overview["effect_highlights"]:
        exec_lines.append("### Subgroup Equity Highlights (Δpp, 95% CI — `output/7.2group_effects.xlsx`)\n\n")
        exec_lines.extend(f"- {h}\n" for h in overview["effect_highlights"][:5])
        exec_lines.append("\n")
    elif overview["sig_highlights"]:
        exec_lines.append("### Notable Statistically Significant Group Differences\n\n")
        exec_lines.extend(f"- {h}\n" for h in overview["sig_highlights"][:5])
        exec_lines.append("\n")
    exec_lines.append("> *Auto-generated draft from `output/7.1tableau.xlsx`, `output/7.2group_effects.xlsx`, and Stage 8 charts. Edit directly or upload `data/9.0_ai_report_prompt.txt` to an AI assistant for polished executive prose.*\n")
    cells.append({"cell_type": "markdown", "id": "report-exec", "metadata": {}, "source": exec_lines})

    primary_folder = _select_primary_chart_folder(chart_images)
    sec_buckets: dict[str, list[tuple[Path, str | None]]] = {}
    if primary_folder:
        for img in chart_images[primary_folder]:
            q = _match_image_to_question(img, questions)
            sec_buckets.setdefault(q_to_sec.get(q, "Key Findings") if q else "Key Findings", []).append((img, q))

    if sec_buckets:
        for s_idx, (sec_name, items) in enumerate(sec_buckets.items(), 1):
            src_lines = [f"## {sec_name}\n\n"]
            for img, q in items:
                if q:
                    src_lines.append(f"### {q}\n\n")
                src_lines.append(f"![](../../output/{primary_folder}/{img.name})\n\n")
                facts = _summarize_question_facts(table, q) if q else []
                if facts:
                    src_lines.extend(f_line + "\n" for f_line in facts)
                    src_lines.append("\n")
            cells.append({"cell_type": "markdown", "id": f"report-sec-{s_idx}", "metadata": {}, "source": src_lines})
    else:
        cells.append({"cell_type": "markdown", "id": "report-findings", "metadata": {}, "source": ["## Key Findings\n\n", "*(No Stage 8 PNG charts detected yet; run `survey run --through 8` to populate figures automatically.)*\n"]})

    forest_folders, sig_folders, other_folders = _partition_subgroup_folders(chart_images, primary_folder)
    if forest_folders or sig_folders or overview["effect_highlights"]:
        sig_lines = ["## Significant Group Differences\n\n", "> *Two-part consolidated Word chart book available at `output/siggroup/report_for_siggroup.docx`; full effect-size table at `output/7.2group_effects.xlsx`.*\n\n"]
        if forest_folders:
            sig_lines.append("### Executive Forest Plot Overview (Δpp + 95% CI)\n\n")
            for ffld in forest_folders:
                for img in chart_images[ffld]:
                    sig_lines.append(f"![](../../output/{ffld}/{img.name})\n\n")
        if overview["effect_highlights"]:
            sig_lines.extend(f"- {h}\n" for h in overview["effect_highlights"])
            sig_lines.append("\n")
        for fld in sig_folders:
            grp_label = _folder_display_label(fld, table)
            sig_lines.append(f"### By {grp_label}\n\n")
            for img in chart_images[fld]:
                q = _match_image_to_question(img, questions)
                sig_lines.append(f"![](../../output/{fld}/{img.name})\n\n")
                facts = _summarize_question_facts(table, q, focus_group=grp_label) if q else []
                if facts:
                    sig_lines.extend(f_line + "\n" for f_line in facts)
                    sig_lines.append("\n")
        cells.append({"cell_type": "markdown", "id": "report-siggroups", "metadata": {}, "source": sig_lines})

    if other_folders:
        extra_lines = ["## Additional Chart Books Available\n\n"] + [f"- **`output/{fld}/`**: {len(chart_images[fld])} chart(s) + `report_for_{Path(fld).name}.docx`\n" for fld in other_folders]
        cells.append({"cell_type": "markdown", "id": "report-extra", "metadata": {}, "source": extra_lines})

    cells.append({"cell_type": "markdown", "id": "report-qual", "metadata": {}, "source": ["## Open-Ended Feedback\n\n", "*Optional (Step 11): Add verified, de-identified qualitative themes and illustrative quotes from `src/11qual/11.1_1rawtx.txt`.*\n"]})
    cells.append({"cell_type": "markdown", "id": "report-conclusion", "metadata": {}, "source": ["## Conclusion and Recommendations\n\n", "- Prioritize action items directly tied to the lowest-scoring or declining indicators above.\n", "- Partner with campus units to address statistically and practically significant subgroup gaps (reporting Δpp and 95% CI, not unstable small-n fluctuations).\n"]})
    return {"nbformat": 4, "nbformat_minor": 5, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}}, "cells": cells}


def _build_verified_catalog_lines(table: pd.DataFrame, chart_images: dict[str, list[Path]], effects_df: pd.DataFrame | None = None) -> tuple[str, str]:
    questions = table["question"].dropna().astype(str).unique().tolist() if table is not None and not table.empty else []
    primary = _select_primary_chart_folder(chart_images)

    report_items, ppt_items = [], []
    if primary:
        for img in chart_images[primary]:
            q = _match_image_to_question(img, questions)
            facts = _summarize_question_facts(table, q) if q else []
            fact_block = "\n".join(f"  {line}" for line in facts) if facts else "  (See chart image / 7.1tableau.xlsx)"
            report_items.append(f"- Image path: `../../output/{primary}/{img.name}`\n  Question: {q or img.stem}\n{fact_block}")
            ppt_items.append(f"- Image path (relative to output/): `{primary}/{img.name}`\n  Question: {q or img.stem}\n{fact_block}")

    forest_folders, sig_folders, other_folders = _partition_subgroup_folders(chart_images, primary)
    forest_rep = [f"- Forest Plot image path: `../../output/{ffld}/{img.name}`" for ffld in forest_folders for img in chart_images[ffld]]
    forest_ppt = [f"- Forest Plot image path (relative to output/): `{ffld}/{img.name}`" for ffld in forest_folders for img in chart_images[ffld]]
    eff_highlights = _summarize_group_effects_highlights(effects_df, limit=12)

    sig_rep_items, sig_ppt_items = [], []
    for fld in sig_folders:
        grp_label = _folder_display_label(fld, table)
        for img in chart_images[fld][:20]:
            q = _match_image_to_question(img, questions)
            facts = _summarize_question_facts(table, q, focus_group=grp_label) if q else []
            fact_block = "\n".join(f"  {line}" for line in facts) if facts else f"  (Subgroup: {grp_label}; see 7.1tableau.xlsx)"
            sig_rep_items.append(f"- Group: {grp_label} | Image path: `../../output/{fld}/{img.name}`\n  Question: {q or img.stem}\n{fact_block}")
            sig_ppt_items.append(f"- Group: {grp_label} | Image path (relative to output/): `{fld}/{img.name}`\n  Question: {q or img.stem}\n{fact_block}")

    extra_imgs = [f"- `{fld}/{img.name}` (report path: `../../output/{fld}/{img.name}`)" for fld in other_folders for img in chart_images[fld][:15]]

    rep_txt = "\n".join(report_items) if report_items else "(No primary PNG charts found)"
    ppt_txt = "\n".join(ppt_items) if ppt_items else "(No primary PNG charts found)"
    if forest_rep or eff_highlights:
        eff_block = "\n".join(f"- {h}" for h in eff_highlights)
        rep_txt += "\n\n=== Executive Forest Plots & Verified Subgroup Effect Sizes (Δpp, 95% CI — output/7.2group_effects.xlsx) ===\n" + "\n".join(forest_rep) + ("\n" + eff_block if eff_block else "")
        ppt_txt += "\n\n=== Executive Forest Plots & Verified Subgroup Effect Sizes (Δpp, 95% CI — output/7.2group_effects.xlsx) ===\n" + "\n".join(forest_ppt) + ("\n" + eff_block if eff_block else "")
    if sig_rep_items:
        rep_txt += "\n\n=== Selected Subgroup Breakdown Charts (output/siggroup/<group>/) ===\n" + "\n".join(sig_rep_items)
        ppt_txt += "\n\n=== Selected Subgroup Breakdown Charts (relative to output/: siggroup/<group>/) ===\n" + "\n".join(sig_ppt_items)
    if extra_imgs:
        extra_block = "\n\n=== Additional chart images (optional) ===\n" + "\n".join(extra_imgs)
        rep_txt += extra_block; ppt_txt += extra_block
    return rep_txt, ppt_txt


def build_ai_report_prompt(table: pd.DataFrame, chart_images: dict[str, list[Path]], survey_name: str, year, mask_n: int = 5, effects_df: pd.DataFrame | None = None) -> str:
    ov = _collect_project_overview(table, survey_name, year, mask_n, effects_df=effects_df)
    rep_catalog, _ = _build_verified_catalog_lines(table, chart_images, effects_df=effects_df)
    return (
        f"Task: Write a polished, action-oriented Institutional Research (IR) report for **{survey_name} ({year})** "
        "and generate a ready-to-download Jupyter notebook named **`9.1_2dynamic.ipynb`** so I can drop it directly into "
        "`src/9pdf/` and render PDF/DOCX via `survey run --through 9`.\n\n"
        "Output format (REQUIRED):\n"
        "- Generate and provide a downloadable valid nbformat-4 Jupyter notebook file named `9.1_2dynamic.ipynb` (Markdown cells only; no code cells needed).\n"
        "- Required top-level sections: `# Executive Summary`, thematic `## <Section>` findings chapters, `## Significant Group Differences` (opening with any Executive Forest Plots and Δpp [95% CI] highlights, followed by selected subgroup breakdown charts), `## Open-Ended Feedback`, and `## Conclusion and Recommendations`.\n"
        "- Embed every chart using the EXACT relative Markdown path listed below: `![](../../output/<folder>/<exact_filename>.png)` followed by a blank line and 1 cohesive analytical narrative paragraph.\n\n"
        "Strict accuracy & IR/APA style rules:\n"
        "1. Use ONLY the verified numbers below (NEVER invent percentages, sample sizes, CIs, or p-values).\n"
        "2. Copy every image path STRICTLY verbatim in the exact order listed.\n"
        "3. Follow APA/IR sample-size notation strictly: uppercase `N=` for full-sample Overall/Year denominators, lowercase `n=` for subgroup denominators.\n"
        "4. For subgroup comparisons, prioritize percentage-point differences (`Δpp`) with 95% confidence intervals (e.g., `+16pp [95% CI: +6, +26]`) and never over-interpret items flagged `Unstable / Small n`.\n"
        f"5. Note in the Executive Summary that subgroups with `n < {mask_n}` are masked for respondent privacy (overall valid `N` per item: {ov['n_range']}).\n\n"
        f"=== Verified Charts & Facts for {survey_name} ({year}) ===\n{rep_catalog}\n"
    )


def build_ai_ppt_prompt(table: pd.DataFrame, chart_images: dict[str, list[Path]], survey_name: str, year, mask_n: int = 5, effects_df: pd.DataFrame | None = None) -> str:
    _, ppt_catalog = _build_verified_catalog_lines(table, chart_images, effects_df=effects_df)
    return (
        f"Task: Create an executive PowerPoint deck definition for **{survey_name} ({year})** "
        "and generate a ready-to-download Jupyter notebook named **`10.1dynamic.ipynb`** so I can drop it directly into "
        "`src/10ppt/` and render PPTX via `survey run --through 10`.\n\n"
        "Output format (REQUIRED):\n"
        "- Generate and provide a downloadable valid nbformat-4 Jupyter notebook file named `10.1dynamic.ipynb` containing ONE Python code cell that defines ONLY literal values (no imports, no functions, no expressions) for:\n"
        '  - `survey_title = "..."`\n'
        '  - `author = "Office of Institutional Research"`\n'
        '  - `author_email = ""`\n'
        '  - `slides = [{"title": "...", "points": ["...", ...], "image": "<folder>/<exact_filename>.png"}, ...]`\n\n'
        "Strict rules (CRITICAL — `10.2render_ppttemplate.py` parses this cell via `ast.literal_eval`):\n"
        "1. Every variable MUST be a pure Python literal (strings, lists, dicts). Do NOT use f-strings or variables inside `slides`.\n"
        '2. Every non-empty `image` value MUST be copied STRICTLY verbatim from `Image path (relative to output/)` below (e.g., `"year/regular_1_Advising.png"`, `"siggroup/_forest/forest_residency_commuter_vs_resident.png"`, or `"siggroup/class_level/regular_1_Advising.png"`; use `""` for text-only slides).\n'
        "3. Follow APA/IR notation: uppercase `N=` for full-sample Overall/Year, lowercase `n=` for subgroups; report `Δpp [95% CI]` for subgroup forest plots and ignore `Unstable / Small n` items.\n"
        f"4. Never fabricate numbers; note privacy masking (`n < {mask_n}`) on the overview slide.\n\n"
        f"=== Verified Charts & Facts for {survey_name} ({year}) ===\n{ppt_catalog}\n"
    )


def _is_untouched_template_notebook(nb_path: Path) -> bool:
    if not nb_path.is_file():
        return True
    try:
        return _TEMPLATE_PLACEHOLDER_MARKER in nb_path.read_text(encoding="utf-8")
    except Exception:
        return False


def run_prep_report_draft(p):
    out_dir = Path(p.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    chart_images = _discover_chart_images(out_dir, getattr(p, "images", None))
    table = getattr(p, "table", None)
    if table is None and (out_dir / "7.1tableau.xlsx").is_file():
        table = pd.read_excel(out_dir / "7.1tableau.xlsx")

    effects_df = getattr(p, "group_effects", None)
    if effects_df is None and (out_dir / "7.2group_effects.xlsx").is_file():
        try:
            effects_df = pd.read_excel(out_dir / "7.2group_effects.xlsx", sheet_name="Group_Effects")
        except Exception:
            effects_df = None

    survey_name = getattr(p, "SURVEY_NAME", p.PROJECT.name)
    year, mask_n = getattr(p, "YEAR", ""), int(getattr(p, "MASK_N", 5))

    nb_dict = build_report_draft_notebook(table, chart_images, survey_name, year, mask_n, effects_df=effects_df)
    (out_dir / "9.0_report_draft.ipynb").write_text(json.dumps(nb_dict, ensure_ascii=False, indent=1), encoding="utf-8")

    target_nb = p.PROJECT / "src" / "9pdf" / "9.1_2dynamic.ipynb"
    synced_src = False
    if _is_untouched_template_notebook(target_nb):
        target_nb.parent.mkdir(parents=True, exist_ok=True)
        target_nb.write_text(json.dumps(nb_dict, ensure_ascii=False, indent=1), encoding="utf-8")
        synced_src = True

    data_dir = p.PROJECT / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "9.0_ai_report_prompt.txt").write_text(build_ai_report_prompt(table, chart_images, survey_name, year, mask_n, effects_df=effects_df), encoding="utf-8")
    (data_dir / "10.0_ai_ppt_prompt.txt").write_text(build_ai_ppt_prompt(table, chart_images, survey_name, year, mask_n, effects_df=effects_df), encoding="utf-8")

    extra = " + pre-populated src/9pdf/9.1_2dynamic.ipynb" if synced_src else " (kept user-edited src/9pdf/9.1_2dynamic.ipynb)"
    print(f" [Generated output/9.0_report_draft.ipynb, data/9.0_ai_report_prompt.txt, data/10.0_ai_ppt_prompt.txt{extra}]", end="", flush=True)
