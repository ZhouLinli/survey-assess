"""Stage 8.5_1: Publication-Grade Multi-Item Subgroup Forest Plots (Δpp + 95% CI or OR)."""
import math
from pathlib import Path
import re
import textwrap

import numpy as np
import pandas as pd

from helperfunction import (
    FOREST_ADJUST_COVARIATES,
    FOREST_EFFECT_METRIC,
    FOREST_MAX_ITEMS_PER_PAGE,
    FOREST_PLOT,
    FOREST_SHOW_OR_NOTE,
    FOREST_SORT_BY,
    SIGGROUP_ALPHA,
    SIGGROUP_DIR,
    SIGGROUP_USE_FDR,
)

_COLOR_SIG = "#13294b"
_COLOR_NONSIG = "#9aa5b1"
_COLOR_UNSTABLE = "#b8c0c8"
_COLOR_ZERO = "#64748b"


def _slugify(text: str) -> str:
    slug = re.sub(r"[^0-9A-Za-z]+", "_", str(text).strip().lower()).strip("_")
    return slug[:45] or "group"


def _format_pp_annotation(diff_pp: float, lo_pp: float, hi_pp: float, or_val: float | None = None, show_or: bool = True) -> str:
    base = f"{diff_pp:+.0f}pp [{lo_pp:+.0f}, {hi_pp:+.0f}]"
    if show_or and or_val is not None and np.isfinite(or_val) and 0.01 <= or_val <= 99.0:
        return f"{base}  (OR={or_val:.2f})"
    return base


def _format_or_annotation(or_val: float, lo_or: float, hi_or: float, diff_pp: float | None = None) -> str:
    base = f"OR={or_val:.2f} [{lo_or:.2f}, {hi_or:.2f}]"
    if diff_pp is not None and np.isfinite(diff_pp):
        return f"{base}  ({diff_pp:+.0f}pp)"
    return base


def plot_group_forest(
    effects_subset: pd.DataFrame, output_path: Path, *,
    metric: str = FOREST_EFFECT_METRIC, sort_by: str = FOREST_SORT_BY,
    show_or_note: bool = FOREST_SHOW_OR_NOTE, alpha: float = SIGGROUP_ALPHA,
    use_fdr: bool = SIGGROUP_USE_FDR, page_num: int = 1, total_pages: int = 1,
) -> Path | None:
    if effects_subset is None or effects_subset.empty:
        return None

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise ImportError(
            'Exporting Stage 8 Forest Plots requires matplotlib. Install via: pip install "survey-assess[viz]"'
        ) from exc

    df = effects_subset.copy()
    metric_mode = str(metric or "diff_pp").strip().lower()
    use_adj = bool(df["adjusted_enabled"].any() and df["diff_pp_adj"].notna().any())

    if metric_mode == "or":
        est_col = "or_adj" if (use_adj and df["or_adj"].notna().any()) else "or_unadj"
        lo_col = "or_adj_ci_low" if est_col == "or_adj" else "or_unadj_ci_low"
        hi_col = "or_adj_ci_high" if est_col == "or_adj" else "or_unadj_ci_high"
        null_val = 1.0
    else:
        est_col = "diff_pp_adj" if use_adj else "diff_pp"
        lo_col = "ci_low_pp_adj" if use_adj else "ci_low_pp"
        hi_col = "ci_high_pp_adj" if use_adj else "ci_high_pp"
        null_val = 0.0

    demo_var = str(df["demo_var"].iloc[0])
    target_g, ref_g = str(df["target_group"].iloc[0]), str(df["ref_group"].iloc[0])
    target_n = int(df["target_n"].max()) if df["target_n"].notna().any() else 0
    ref_n = int(df["ref_n"].max()) if df["ref_n"].notna().any() else 0
    comp_mode = str(df["comparison_mode"].iloc[0]) if "comparison_mode" in df.columns else ""
    covs = ""
    if use_adj and "covariates_used" in df.columns:
        non_empty_covs = [str(v).strip() for v in df["covariates_used"].dropna() if str(v).strip()]
        if non_empty_covs:
            covs = non_empty_covs[0]

    plot_df = df.iloc[::-1].reset_index(drop=True)
    n_items = len(plot_df)
    fig, ax = plt.subplots(figsize=(9.6, max(3.6, min(14.5, 0.44 * n_items + 1.9))))
    y_pos = np.arange(n_items)

    stable_mask = plot_df["stability_flag"].astype(str).eq("Stable")
    est_vals = pd.to_numeric(plot_df[est_col], errors="coerce")
    lo_vals = pd.to_numeric(plot_df[lo_col], errors="coerce")
    hi_vals = pd.to_numeric(plot_df[hi_col], errors="coerce")
    valid_stable = stable_mask & est_vals.notna() & lo_vals.notna() & hi_vals.notna()

    if metric_mode == "or":
        ax.set_xscale("log")
        if valid_stable.any():
            min_x = max(0.05, float(lo_vals.loc[valid_stable].min()) * 0.78)
            max_x = min(50.0, float(hi_vals.loc[valid_stable].max()) * 1.28)
        else:
            min_x, max_x = 0.25, 4.0
        ax.set_xlim(min(min_x, 0.7), max(max_x, 1.5))
    else:
        if valid_stable.any():
            lo_min, hi_max = float(lo_vals.loc[valid_stable].min()), float(hi_vals.loc[valid_stable].max())
            pad = max(6.0, max(20.0, hi_max - lo_min) * 0.12)
            x_min, x_max = max(-100.0, min(-10.0, lo_min - pad)), min(100.0, max(10.0, hi_max + pad))
        else:
            x_min, x_max = -30.0, 30.0
        ax.set_xlim(x_min, x_max)

    ax.axvline(null_val, color=_COLOR_ZERO, linestyle="--", linewidth=1.2, zorder=1)
    ax.grid(axis="x", linestyle=":", alpha=0.35, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    stat_col = "q_value_fdr" if (use_fdr and "q_value_fdr" in plot_df.columns) else "p_value"
    y_labels, bold_flags = [], []

    for idx_r, row in plot_df.iterrows():
        y_labels.append(textwrap.fill(str(row["question_label"]), width=44))
        is_stable = str(row.get("stability_flag", "Stable")) == "Stable"
        est = float(est_vals.iloc[idx_r]) if pd.notna(est_vals.iloc[idx_r]) else np.nan
        lo = float(lo_vals.iloc[idx_r]) if pd.notna(lo_vals.iloc[idx_r]) else np.nan
        hi = float(hi_vals.iloc[idx_r]) if pd.notna(hi_vals.iloc[idx_r]) else np.nan
        stat_p = float(row[stat_col]) if pd.notna(row.get(stat_col)) else np.nan

        if (not is_stable) or not (np.isfinite(est) and np.isfinite(lo) and np.isfinite(hi)):
            ax.plot(null_val, idx_r, marker="x", color=_COLOR_UNSTABLE, markersize=5, zorder=2)
            ax.text(1.02, idx_r, "Unstable / Small n", transform=ax.get_yaxis_transform(), va="center", ha="left", fontsize=8.8, style="italic", color="#7f8c8d")
            bold_flags.append(False)
            continue

        if metric_mode == "or":
            ci_excludes_null = (lo > 1.0) or (hi < 1.0)
            est_plot = float(np.clip(est, 0.05, 50.0))
            lo_plot, hi_plot = float(np.clip(lo, 0.05, est_plot)), float(np.clip(hi, est_plot, 50.0))
            ann = _format_or_annotation(est, lo, hi, diff_pp=row.get("diff_pp_adj" if use_adj else "diff_pp"))
        else:
            ci_excludes_null = (lo > 0.0) or (hi < 0.0)
            est_plot, lo_plot, hi_plot = est, lo, hi
            ann = _format_pp_annotation(est, lo, hi, or_val=row.get("or_adj" if use_adj else "or_unadj"), show_or=show_or_note)

        is_sig = bool(np.isfinite(stat_p) and stat_p < alpha and ci_excludes_null)
        color = _COLOR_SIG if is_sig else _COLOR_NONSIG
        ax.errorbar(est_plot, idx_r, xerr=[[max(0.0, est_plot - lo_plot)], [max(0.0, hi_plot - est_plot)]], fmt="o", color=color, ecolor=color, elinewidth=2.0 if is_sig else 1.25, capsize=3.2, markersize=6.2 if is_sig else 4.8, zorder=3 if is_sig else 2)
        ax.text(1.02, idx_r, ann, transform=ax.get_yaxis_transform(), va="center", ha="left", fontsize=8.8, fontweight="bold" if is_sig else "normal", color=_COLOR_SIG if is_sig else "#555555")
        bold_flags.append(is_sig)

    ax.set_yticks(y_pos)
    ax.set_yticklabels(y_labels, fontsize=9.2)
    for tick_lbl, is_bold in zip(ax.get_yticklabels(), bold_flags):
        if is_bold:
            tick_lbl.set_fontweight("bold"); tick_lbl.set_color(_COLOR_SIG)
        else:
            tick_lbl.set_color("#334155")

    ax.set_xlabel("Odds Ratio (95% CI, log scale)" if metric_mode == "or" else "Percentage-Point Difference (Δpp, 95% CI)", fontsize=10, fontweight="bold", color="#1e293b")
    page_suffix = f"  [Page {page_num} of {total_pages}]" if total_pages > 1 else ""
    main_title = f"{demo_var}: {target_g} (n={target_n}) vs. {ref_g} (n={ref_n}){page_suffix}"
    if use_adj:
        method_sub = f"Covariate-Adjusted {'OR' if metric_mode == 'or' else 'Δpp'} via G-Computation (Controls: {covs or 'official demographics'})"
    else:
        method_sub = "Unadjusted Odds Ratio (95% CI, Haldane-Anscombe corrected for zero cells)" if metric_mode == "or" else "Unadjusted Percentage-Point Difference (Δpp, 95% Newcombe-Wilson CI)"
    if comp_mode == "one_vs_rest":
        method_sub += " | One-vs-Rest"

    stat_note = f"FDR q < {alpha:g}" if use_fdr else f"p < {alpha:g}"
    null_txt = "1.0" if metric_mode == "or" else "0pp"
    fig.suptitle(main_title, fontsize=11.5, fontweight="bold", color="#0f172a", x=0.02, ha="left", y=0.98)
    ax.set_title(method_sub, fontsize=9.0, color="#475569", loc="left", pad=8)
    fig.text(0.02, 0.01, f"Dark blue: statistically significant ({stat_note} & 95% CI excludes {null_txt}). Gray: non-significant. Dashed line: no difference ({null_txt}).", fontsize=8.0, color="#64748b")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(rect=[0.0, 0.035, 0.76, 0.94])
    fig.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return output_path


def generate_forest_plots(
    effects_df: pd.DataFrame, output_dir: Path, *,
    metric: str = FOREST_EFFECT_METRIC, sort_by: str = FOREST_SORT_BY,
    show_or_note: bool = FOREST_SHOW_OR_NOTE, alpha: float = SIGGROUP_ALPHA,
    use_fdr: bool = SIGGROUP_USE_FDR, max_items_per_page: int = FOREST_MAX_ITEMS_PER_PAGE,
) -> list[tuple[str, list[Path]]]:
    if effects_df is None or effects_df.empty:
        return []
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    use_adj = bool(effects_df["adjusted_enabled"].any() and effects_df["diff_pp_adj"].notna().any())
    sort_col = "diff_pp_adj" if use_adj else "diff_pp"

    grouped_paths: dict[str, list[Path]] = {}
    for (demo_var, target_g, ref_g), sub in effects_df.groupby(["demo_var", "target_group", "ref_group"], sort=False):
        part = sub.copy()
        part["_sort_val"] = pd.to_numeric(part[sort_col], errors="coerce").fillna(-999.0) if str(sort_by or "abs_diff_pp").strip().lower() == "diff_pp" else pd.to_numeric(part[sort_col], errors="coerce").abs().fillna(-1.0)
        part = part.sort_values(["_sort_val", "question_label"], ascending=[False, True], kind="stable").drop(columns="_sort_val").reset_index(drop=True)

        per_page = max(5, int(max_items_per_page))
        n_pages = max(1, math.ceil(len(part) / per_page))
        slug_demo, slug_tgt, slug_ref = _slugify(demo_var), _slugify(target_g), _slugify(ref_g)
        for pg in range(n_pages):
            chunk = part.iloc[pg * per_page : (pg + 1) * per_page].copy()
            suffix = f"_part{pg + 1}" if n_pages > 1 else ""
            saved = plot_group_forest(chunk, out_dir / f"forest_{slug_demo}_{slug_tgt}_vs_{slug_ref}{suffix}.png", metric=metric, sort_by=sort_by, show_or_note=show_or_note, alpha=alpha, use_fdr=use_fdr, page_num=pg + 1, total_pages=n_pages)
            if saved is not None:
                grouped_paths.setdefault(str(demo_var), []).append(saved)
    return list(grouped_paths.items())


def run_forest_plots(p):
    if not getattr(p, "FOREST_PLOT", FOREST_PLOT):
        p.forest_images = []
        return
    effects_df = getattr(p, "group_effects", None)
    if effects_df is None:
        eff_path = Path(p.output) / "7.2group_effects.xlsx"
        if eff_path.is_file():
            try:
                effects_df = pd.read_excel(eff_path, sheet_name="Group_Effects")
            except Exception:
                effects_df = None
    if effects_df is None or effects_df.empty:
        p.forest_images = []
        return

    sig_dir = getattr(p, "siggroup_dir_resolved", getattr(p, "SIGGROUP_DIR", SIGGROUP_DIR))
    sig_prefix = str(sig_dir).strip().strip("/\\") if sig_dir else "siggroup"
    grouped = generate_forest_plots(
        effects_df, Path(p.output) / sig_prefix / "_forest",
        metric=getattr(p, "FOREST_EFFECT_METRIC", FOREST_EFFECT_METRIC),
        sort_by=getattr(p, "FOREST_SORT_BY", FOREST_SORT_BY),
        show_or_note=bool(getattr(p, "FOREST_SHOW_OR_NOTE", FOREST_SHOW_OR_NOTE)),
        alpha=float(getattr(p, "SIGGROUP_ALPHA", SIGGROUP_ALPHA)),
        use_fdr=bool(getattr(p, "SIGGROUP_USE_FDR", SIGGROUP_USE_FDR)),
        max_items_per_page=int(getattr(p, "FOREST_MAX_ITEMS_PER_PAGE", FOREST_MAX_ITEMS_PER_PAGE)),
    )
    p.forest_images = grouped
    total_pngs = sum(len(paths) for _, paths in grouped)
    if total_pngs:
        print(f" [Forest plots: {total_pngs} PNG(s) across {len(grouped)} dimension(s) -> output/{sig_prefix}/_forest/]", end="", flush=True)
        if hasattr(p, "add_note"):
            p.add_note(
                "8.5_1", "Executive Subgroup Forest Plots",
                f"Generated {total_pngs} multi-item forest plot(s) (metric={getattr(p, 'FOREST_EFFECT_METRIC', FOREST_EFFECT_METRIC)}, adjusted={bool(getattr(p, 'FOREST_ADJUST_COVARIATES', FOREST_ADJUST_COVARIATES))}) under output/{sig_prefix}/_forest/",
                review_file=f"output/{sig_prefix}/report_for_{sig_prefix}.docx",
                edit_where="src/0.setup/0_8viz.py (FOREST_EFFECT_METRIC / FOREST_SORT_BY / FOREST_SHOW_OR_NOTE) or 0_7tableau.py (FOREST_ADJUST_COVARIATES)",
            )
