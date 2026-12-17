import inspect
import re
import numpy as np
import pandas as pd
from helperfunction import USE_FISHER_FALLBACK


def _norm_group_sec(value):
    """Normalize group_sec label (case-, underscore-, space-insensitive; strips optional demo_ prefix)."""
    s = str(value).strip()
    if s.casefold().startswith("demo_"):
        s = s[5:]
    return re.sub(r"[\s_]+", " ", s).casefold()


def _bh_fdr(p_values):
    """Benjamini-Hochberg FDR adjustment returning q-values in [0, 1] (preserving NaN positions)."""
    arr = np.asarray(p_values, dtype=float)
    q = np.full(arr.shape, np.nan, dtype=float)
    valid = np.isfinite(arr)
    m = int(valid.sum())
    if m == 0:
        return q
    pv = arr[valid]
    order = np.argsort(pv, kind="mergesort")
    ranked = pv[order]
    ranks = np.arange(1, m + 1, dtype=float)
    adj = ranked * (m / ranks)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    adj = np.clip(adj, 0.0, 1.0)
    out_valid = np.empty(m, dtype=float)
    out_valid[order] = adj
    q[valid] = out_valid
    return q


def _fisher_rx2_pvalue(observed, n_resamples=20000, seed=2026):
    """Exact Fisher test for 2x2 tables; fixed-margin Freeman-Halton Monte Carlo exact test for Rx2 (R>2)."""
    from scipy.special import gammaln
    from scipy.stats import fisher_exact

    obs = np.asarray(observed, dtype=int)
    if obs.shape == (2, 2):
        return float(fisher_exact(obs, alternative="two-sided").pvalue), "fisher_exact"

    try:
        from scipy.stats import MonteCarloMethod
        if "method" in inspect.signature(fisher_exact).parameters:
            mc_params = inspect.signature(MonteCarloMethod).parameters
            rng = np.random.default_rng(seed)
            mc = (
                MonteCarloMethod(n_resamples=n_resamples, rng=rng)
                if "rng" in mc_params
                else MonteCarloMethod(n_resamples=n_resamples)
            )
            return float(fisher_exact(obs, method=mc).pvalue), "fisher_mc"
    except Exception:
        pass

    row_totals = obs.sum(axis=1)
    col_totals = obs.sum(axis=0)
    total_n = int(row_totals.sum())
    total_k = int(col_totals[0])
    if total_k <= 0 or total_k >= total_n:
        return 1.0, "fisher_mc"

    obs_lp = -float(np.sum(gammaln(obs[:, 0] + 1) + gammaln(row_totals - obs[:, 0] + 1)))
    rng = np.random.default_rng(seed)
    draws = rng.multivariate_hypergeometric(row_totals, total_k, size=n_resamples)
    draw_lps = -np.sum(gammaln(draws + 1) + gammaln(row_totals[None, :] - draws + 1), axis=1)
    p_value = float((np.sum(draw_lps <= obs_lp + 1e-12) + 1.0) / (n_resamples + 1.0))
    return p_value, "fisher_mc"


def test_groups(table, group_sections, use_fisher_fallback=USE_FISHER_FALLBACK):
    """Test proportion differences across unmasked mutually exclusive subgroups per question & answer."""
    out = table.copy()
    out["p_value"] = float("nan")
    out["q_value_fdr"] = float("nan")
    out["sig"] = ""
    out["test_method"] = "not_tested"
    if isinstance(group_sections, str):
        if group_sections.strip().lower() == "auto":
            target_norms = {
                _norm_group_sec(v)
                for v in out.group_sec.dropna().unique().tolist()
                if _norm_group_sec(v) not in {"", "overall", "year"}
            }
        else:
            target_norms = {_norm_group_sec(group_sections)} if group_sections.strip() else set()
    else:
        target_norms = {_norm_group_sec(g) for g in (group_sections or ()) if g is not None and str(g).strip()}
    if not target_norms:
        return out
    from scipy.stats import chi2_contingency

    unmasked = out.percent_txt.astype("string").ne("masked").fillna(True)
    sec_match = out.group_sec.map(lambda v: pd.notna(v) and _norm_group_sec(v) in target_norms)
    not_num = ~out.question_type.astype("string").str.strip().str.casefold().isin({"num sum", "num_sum"}).fillna(False)
    eligible = out.loc[unmasked & sec_match & not_num]

    tests_by_sec = {}
    for (orig_q, orig_a, gsec), rows in eligible.groupby(["ORIGIONAL_question", "original_answer", "group_sec"], sort=False):
        if len(rows) < 2 or rows.group_detail.duplicated().any() or rows[["percent", "count", "total_n"]].isna().any().any():
            continue
        all_details = eligible.loc[
            eligible.ORIGIONAL_question.eq(orig_q)
            & eligible.group_sec.eq(gsec),
            "group_detail",
        ].unique()
        if len(rows) != len(all_details):
            continue
        observed = np.column_stack([rows["count"], rows.total_n - rows["count"]]).astype(float)
        if (observed < 0).any() or not np.equal(observed, np.floor(observed)).all():
            continue
        if (observed.sum(axis=0) == 0).any() or (observed.sum(axis=1) == 0).any():
            continue

        method_used = None
        p_value = float("nan")
        if not (observed < 5).any():
            _, chi_p, _, expected = chi2_contingency(observed)
            if not (expected < 5).any():
                p_value = float(chi_p)
                method_used = "chi2"

        if method_used is None:
            if not use_fisher_fallback:
                continue
            p_value, method_used = _fisher_rx2_pvalue(observed)

        out.loc[rows.index, "p_value"] = p_value
        out.loc[rows.index, "sig"] = "***" if p_value < 0.001 else "**" if p_value < 0.01 else ""
        out.loc[rows.index, "test_method"] = method_used
        tests_by_sec.setdefault(gsec, []).append((rows.index, p_value))

    for gsec, entries in tests_by_sec.items():
        pvals = [pv for _, pv in entries]
        qvals = _bh_fdr(pvals)
        for (idxs, _), qv in zip(entries, qvals):
            out.loc[idxs, "q_value_fdr"] = float(qv)

    return out


def diagnose_group_comparison(
    table,
    test_groups=(),
    practical_groups=(),
    include_groups=(),
    group_labels=None,
    use_default_labels=True,
):
    """Pre-flight diagnostic workbook (`data/7.1_0group_compare_prep.xlsx`)."""
    from difflib import get_close_matches
    from helperfunction import DEFAULT_GROUP_LABELS

    rows = []
    available_secs = [str(v) for v in table.group_sec.dropna().unique().tolist()]
    avail_by_norm = {_norm_group_sec(v): v for v in available_secs}
    non_base_norms = {k for k in avail_by_norm if k not in {"", "overall", "year"}}

    def _resolve_targets(cfg, label_name):
        if isinstance(cfg, str):
            if cfg.strip().lower() == "auto":
                return set(non_base_norms), []
            items = [cfg] if cfg.strip() else []
        else:
            items = [str(x) for x in (cfg or ()) if x is not None and str(x).strip()]
        norms = set()
        unmatched = []
        for item in items:
            nk = _norm_group_sec(item)
            if nk in avail_by_norm:
                norms.add(nk)
            else:
                unmatched.append((label_name, item))
        return norms, unmatched

    test_norms, bad_test = _resolve_targets(test_groups, "TEST_GROUPS")
    prac_norms, bad_prac = _resolve_targets(practical_groups, "PRACTICAL_GROUPS")
    inc_norms, bad_inc = _resolve_targets(include_groups, "INCLUDE_GROUPS")

    base_labels = dict(DEFAULT_GROUP_LABELS) if use_default_labels else {}
    merged_labels = {**base_labels, **(group_labels or {})}
    label_norm_map = {_norm_group_sec(k): v for k, v in merged_labels.items()}

    for cfg_name, bad_val in [*bad_test, *bad_prac, *bad_inc]:
        near = get_close_matches(str(bad_val), available_secs, n=3, cutoff=0.35)
        rows.append({
            "group_sec": str(bad_val),
            "display_label": "",
            "total_subgroups": 0,
            "unmasked_subgroups": 0,
            "masked_subgroups": 0,
            "in_test_groups": cfg_name == "TEST_GROUPS",
            "in_practical_groups": cfg_name == "PRACTICAL_GROUPS",
            "flag": f"WARN: UNMATCHED_{cfg_name}",
            "suggestion": (
                f"Step 1 [OPEN]: data/7.1_0group_compare_prep.xlsx (closest available group_sec: {near or available_secs}). "
                f"Step 2 [EDIT]: src/0.setup/0_7tableau.py -> fix {bad_val!r} in {cfg_name} (or set 'auto'). Step 3 [RERUN]: survey run --through 7."
            ),
            "_sev": 0,
        })

    unmasked_col = (
        table.percent_txt.astype("string").ne("masked").fillna(True)
        if "percent_txt" in table.columns
        else pd.Series(True, index=table.index)
    )
    for sec in available_secs:
        nk = _norm_group_sec(sec)
        sub = table.loc[table.group_sec.astype(str).eq(sec)]
        total_g = int(sub["group_detail"].dropna().nunique())
        unmasked_g = int(sub.loc[unmasked_col.loc[sub.index], "group_detail"].dropna().nunique())
        masked_g = max(0, total_g - unmasked_g)
        disp = merged_labels.get(sec, label_norm_map.get(nk, sec))
        in_test = nk in test_norms
        in_prac = nk in prac_norms

        if nk in {"overall", "year"}:
            flag = "OK (base group)"
            suggestion = ""
            sev = 3
        elif (in_test or in_prac) and unmasked_g < 2:
            flag = "INFO: INSUFFICIENT_UNMASKED_SUBGROUPS"
            suggestion = (
                f"Only {unmasked_g} unmasked subgroup(s) remain ({masked_g} masked by MASK_N); >=2 unmasked subgroups are required, so 7.1tableau.xlsx shows Not tested / Not compared."
            )
            sev = 1
        elif not in_test and not in_prac:
            flag = "INFO: NOT_IN_TEST_OR_PRACTICAL"
            suggestion = (
                f"Not configured for testing. Optional: Step 1 [EDIT]: src/0.setup/0_7tableau.py -> add {sec!r} to TEST_GROUPS / PRACTICAL_GROUPS (or set 'auto'). Step 2 [RERUN]: survey run --through 7."
            )
            sev = 2
        else:
            flag = "OK (ready)"
            suggestion = ""
            sev = 3

        rows.append({
            "group_sec": sec,
            "display_label": disp,
            "total_subgroups": total_g,
            "unmasked_subgroups": unmasked_g,
            "masked_subgroups": masked_g,
            "in_test_groups": in_test,
            "in_practical_groups": in_prac,
            "flag": flag,
            "suggestion": suggestion,
            "_sev": sev,
        })

    cols = [
        "group_sec", "display_label", "total_subgroups", "unmasked_subgroups",
        "masked_subgroups", "in_test_groups", "in_practical_groups", "flag", "suggestion",
    ]
    from helperfunction import annotate_prep_impacts
    if not rows:
        return pd.DataFrame(columns=[*cols, "impact_if_ignored", "impact_if_fixed"])
    return annotate_prep_impacts(
        pd.DataFrame(rows)
        .sort_values(["_sev", "group_sec"], kind="stable")
        .drop(columns="_sev")
        .reset_index(drop=True),
        "7.1_0group_compare_prep.xlsx",
    )


def run_test_groups(p):
    """Pipeline runner for Step 7.1_1: writes diagnostic workbook and runs chi-square/Fisher tests + BH-FDR."""
    from helperfunction import USE_DEFAULT_GROUP_LABELS

    diag = diagnose_group_comparison(
        p.table,
        test_groups=getattr(p, "TEST_GROUPS", ()),
        practical_groups=getattr(p, "PRACTICAL_GROUPS", ()),
        include_groups=getattr(p, "INCLUDE_GROUPS", ()),
        group_labels=getattr(p, "GROUP_LABELS", None),
        use_default_labels=getattr(p, "USE_DEFAULT_GROUP_LABELS", USE_DEFAULT_GROUP_LABELS),
    )
    p.group_compare_prep = p.record("7.1_0group_compare_prep.xlsx", diag)
    n_warn = int(diag["flag"].str.startswith("WARN:").sum()) if not diag.empty else 0
    if n_warn:
        print(f" [Found {n_warn} unmatched group config(s) -> data/7.1_0group_compare_prep.xlsx]", end="", flush=True)

    use_fisher = getattr(p, "USE_FISHER_FALLBACK", USE_FISHER_FALLBACK)
    p.table = p.record("7.1_1sigtest.xlsx", test_groups(p.table, p.TEST_GROUPS, use_fisher))

    if hasattr(p, "add_note") and not diag.empty:
        tested_secs = diag.loc[diag["in_test_groups"].eq(True) & diag["total_subgroups"].gt(0), "display_label"].tolist()
        unmatched_n = int(diag["flag"].str.startswith("WARN: UNMATCHED_").sum())
        chi_n = int(p.table["test_method"].eq("chi2").sum()) if "test_method" in p.table.columns else 0
        fisher_n = int(p.table["test_method"].isin(["fisher_exact", "fisher_mc"]).sum()) if "test_method" in p.table.columns else 0
        masked_n = int(p.table["percent_txt"].astype(str).eq("masked").sum()) if "percent_txt" in p.table.columns else 0
        mode_tag = "auto" if isinstance(getattr(p, "TEST_GROUPS", None), str) else "explicit"
        detail = (
            f"TEST_GROUPS ({mode_tag}) active=[{', '.join(tested_secs) or 'none'}]; "
            f"chi2={chi_n} rows, Fisher fallback={fisher_n} rows, masked={masked_n} rows (BH-FDR q_value_fdr computed)"
        )
        if unmatched_n:
            detail += f"; WARN: {unmatched_n} unmatched group name(s)"
        p.add_note(
            "7.1",
            "Subgroup Significance Tests & Display Labels",
            detail,
            review_file="data/7.1_0group_compare_prep.xlsx & output/7.1tableau.xlsx",
            edit_where="src/0.setup/0_7tableau.py (TEST_GROUPS / PRACTICAL_GROUPS / GROUP_LABELS / MASK_N)",
            severity="warn" if unmatched_n else "info",
        )
