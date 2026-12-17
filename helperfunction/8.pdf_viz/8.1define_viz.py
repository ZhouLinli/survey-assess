import re
import pandas as pd

from helperfunction import (
    ANSWER_ORDER,
    GROUP_ORDER,
    SHOW_COUNT_ON_BAR,
    STACKED_FULL_SORT_MODE,
    STACKED_FULL_SUM_THRESHOLD,
    SUBANSWER_ORDER,
)

DEFAULT_PALETTE = [
    "#cfe6eb", "#85c5d6", "#4192a3", "#69b3e7", "#13294b",
    "#13502e", "#5b8844", "#128a54", "#e68d15", "#dfc17a",
    "#c4931a", "#aa8981", "#daa57c", "#a24a22",
]
ANSWER_PALETTE = list(reversed(DEFAULT_PALETTE))

_INHERENT_CLASS_ORDER = (
    "first-year", "first year", "freshman", "sophomore",
    "junior", "senior", "graduate", "non-matriculant",
)


def contrast_text_color(hex_color: str) -> str:
    h = str(hex_color).lstrip("#")
    if len(h) != 6:
        return "#151515"
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return "white" if (0.2126 * r + 0.7152 * g + 0.0722 * b) < 0.55 else "#151515"


def is_full_sample_scope(group_sec) -> bool:
    return str(group_sec or "").strip().casefold() in {"overall", "year"}


def sample_n_symbol(group_sec) -> str:
    return "N" if is_full_sample_scope(group_sec) else "n"


def format_sample_n_label(group_sec, total_n, count=None, show_count: bool = False, is_numeric: bool = False) -> str:
    if pd.isna(total_n):
        return ""
    n_int = int(round(float(total_n)))
    if show_count and (not is_numeric) and pd.notna(count):
        return f"({int(round(float(count)))}/{n_int})"
    return f"({sample_n_symbol(group_sec)}={n_int})"


def chart_kind(rows, short_scale):
    if rows.question_type.astype("string").str.strip().str.casefold().isin({"num sum", "num_sum"}).all():
        return "numeric"
    if rows.subanswer.notna().any():
        return "subanswer"
    short_norm = {str(v).strip().casefold() for v in short_scale}
    ans_vals = [str(v).strip() for v in rows.answer.dropna().unique() if str(v).strip()]
    is_multi = rows.question_type.astype("string").str.strip().str.casefold().eq("multiselect question").any()
    if (not is_multi) and len(ans_vals) >= 2 and all(v.casefold() in short_norm for v in ans_vals):
        return "stacked"
    return "regular"


def _year_sort_key(val: str):
    s = str(val).strip()
    return (0, int(float(s)), s) if re.fullmatch(r"\d+(\.0+)?", s) else (1, 0, s)


def _detect_numeric_bucket_order(values: list[str]) -> list[str] | None:
    from helperfunction import _module
    bucket_fn = getattr(_module("5.order/5.3ans_num.py"), "_numeric_bucket_sort_key", None)
    if bucket_fn is None or len(values) < 2:
        return None
    keys = {v: bucket_fn(v) for v in values}
    parsed = [v for v in values if keys[v] is not None]
    if any(keys[v][0] == 0 for v in parsed) and len(parsed) >= 2 and (len(parsed) / len(values)) >= 0.70:
        ordered = sorted(parsed, key=lambda v: keys[v])
        return [*ordered, *[v for v in values if v not in ordered]]
    return None


def _detect_inherent_answer_order(values: list[str], priority_order) -> list[str] | None:
    if len(values) <= 1:
        return list(values)
    nat = _detect_numeric_bucket_order(values)
    if nat is not None:
        return nat
    lows = [str(v).strip().casefold() for v in values]
    if all(l.startswith(("average", "mean", "median")) for l in lows):
        return sorted(values, key=lambda v: (0 if str(v).strip().casefold().startswith(("average", "mean")) else 1, str(v)))
    prio_rank = {}
    for idx, val in enumerate(priority_order or ()):
        k = str(val).strip().casefold()
        if k not in prio_rank:
            prio_rank[k] = idx
    matched = [v for v in values if str(v).strip().casefold() in prio_rank]
    if len(matched) >= 2 and (len(matched) / len(values)) >= 0.70:
        matched_sorted = sorted(matched, key=lambda v: prio_rank[str(v).strip().casefold()])
        return [*matched_sorted, *[v for v in values if v not in matched_sorted]]
    return None


def _detect_inherent_group_order(group_sec: str, details: list[str], group_order=None) -> list[str] | None:
    if len(details) <= 1:
        return list(details)
    sec_low = str(group_sec or "").strip().casefold()
    if sec_low == "year":
        return sorted(details, key=_year_sort_key)

    class_rank = {lvl: i for i, lvl in enumerate(_INHERENT_CLASS_ORDER)}
    if "class" in sec_low or sum(1 for d in details if str(d).strip().casefold() in class_rank) >= 2:
        matched = [d for d in details if str(d).strip().casefold() in class_rank]
        if matched and (len(matched) / len(details)) >= 0.50:
            matched_sorted = sorted(matched, key=lambda d: class_rank[str(d).strip().casefold()])
            return [*matched_sorted, *sorted([d for d in details if d not in matched_sorted], key=lambda x: str(x).casefold())]

    g_rank = {}
    for idx, val in enumerate(list(group_order or GROUP_ORDER)):
        k = str(val).strip().casefold()
        if k not in g_rank:
            g_rank[k] = idx
    matched_g = [d for d in details if str(d).strip().casefold() in g_rank]
    if len(matched_g) >= 2 and (len(matched_g) / len(details)) >= 0.70:
        matched_sorted = sorted(matched_g, key=lambda d: g_rank[str(d).strip().casefold()])
        return [*matched_sorted, *[d for d in details if d not in matched_sorted]]
    return None


def _pick_reference_group(data: pd.DataFrame, group_sec: str) -> str | None:
    details = data["group_detail"].dropna().astype(str).unique().tolist()
    if not details:
        return None
    if len(details) == 1:
        return details[0]
    if str(group_sec or "").strip().casefold() == "year":
        return max(details, key=_year_sort_key)
    if "total_n" in data.columns and data["total_n"].notna().any():
        n_by_g = data.groupby(data["group_detail"].astype(str), sort=False)["total_n"].max().fillna(-1.0)
        return max(details, key=lambda g: (float(n_by_g.get(g, -1.0)), -details.index(g)))
    return details[0]


def sort_chart_rows(
    rows: pd.DataFrame, kind: str, *, answer_order=None, group_order=None,
    stacked_full_threshold: float = STACKED_FULL_SUM_THRESHOLD,
    stacked_full_sort_mode: str = STACKED_FULL_SORT_MODE,
) -> pd.DataFrame:
    data = rows.copy()
    attrs = dict(getattr(rows, "attrs", {}))
    if data.empty:
        data.attrs = attrs
        return data

    gsec = str(data["group_sec"].dropna().iloc[0]) if "group_sec" in data.columns and data["group_sec"].notna().any() else "Overall"
    data["_gd_str"] = data["group_detail"].astype(str)
    present_answers = data["answer"].dropna().astype(str).unique().tolist()
    present_groups = data["_gd_str"].dropna().unique().tolist()

    prio_ans = list(answer_order) if answer_order else list(attrs.get("priority_answer_order") or ANSWER_ORDER)
    prio_grp = list(group_order) if group_order else list(attrs.get("priority_group_order") or GROUP_ORDER)
    full_thresh = float(attrs.get("stacked_full_threshold", stacked_full_threshold)) / 100.0
    full_mode = str(attrs.get("stacked_full_sort_mode", stacked_full_sort_mode) or "tail_anchor_asc").strip().lower()
    ref_group = _pick_reference_group(data, gsec)

    inherent_ans = _detect_inherent_answer_order(present_answers, prio_ans)
    if inherent_ans is not None:
        sorted_answers = inherent_ans
    elif kind in {"stacked", "subanswer"}:
        base_ord = list(attrs.get("answer_order") or [])
        sorted_answers = [a for a in base_ord if a in present_answers] + [a for a in present_answers if a not in base_ord]
    else:
        ref_sub = data.loc[data["_gd_str"].eq(ref_group)] if ref_group is not None else data
        ref_pct = ref_sub.groupby("answer")["percent"].max().to_dict()
        mean_pct = data.groupby("answer")["percent"].mean().to_dict()
        sorted_answers = sorted(present_answers, key=lambda a: (-float(ref_pct.get(a, -1.0)), -float(mean_pct.get(a, -1.0)), str(a).casefold()))

    inherent_grp = _detect_inherent_group_order(gsec, present_groups, prio_grp)
    if inherent_grp is not None:
        sorted_groups = inherent_grp
    elif kind == "stacked":
        bar_sums = data.groupby("_gd_str")["percent"].sum().to_dict()
        if (max(bar_sums.values()) if bar_sums else 0.0) < full_thresh:
            sorted_groups = sorted(present_groups, key=lambda g: (-float(bar_sums.get(g, -1.0)), str(g).casefold()))
        else:
            anchor_ans = sorted_answers[0] if full_mode == "top_anchor_desc" else sorted_answers[-1]
            anchor_map = data.loc[data["answer"].astype(str).eq(anchor_ans)].groupby("_gd_str")["percent"].max().to_dict()
            sign = -1.0 if full_mode == "top_anchor_desc" else 1.0
            sorted_groups = sorted(present_groups, key=lambda g: (sign * float(anchor_map.get(g, 0.0)), str(g).casefold()))
    else:
        dom_ans = sorted_answers[0] if sorted_answers else None
        dom_sub = data.loc[data["answer"].astype(str).eq(dom_ans)] if dom_ans is not None else data
        dom_pct = dom_sub.groupby("_gd_str")["percent"].mean().to_dict()
        all_pct = data.groupby("_gd_str")["percent"].mean().to_dict()
        sorted_groups = sorted(present_groups, key=lambda g: (-float(dom_pct.get(g, all_pct.get(g, -1.0))), -float(all_pct.get(g, -1.0)), str(g).casefold()))

    sorted_subanswers = []
    if kind == "subanswer":
        sub_series = data["subanswer"].fillna(data["answer"]).astype(str)
        present_subs = sub_series.unique().tolist()
        inherent_sub = _detect_inherent_answer_order(present_subs, [*SUBANSWER_ORDER, *prio_ans])
        if inherent_sub is not None:
            sorted_subanswers = inherent_sub
        else:
            tmp = data.assign(_sub_str=sub_series)
            ref_sub = tmp.loc[tmp["_gd_str"].eq(ref_group)] if ref_group is not None else tmp
            if ref_sub.empty:
                ref_sub = tmp
            sub_sums = ref_sub.groupby("_sub_str")["percent"].sum().to_dict()
            if (max(sub_sums.values()) if sub_sums else 0.0) < full_thresh:
                sorted_subanswers = sorted(present_subs, key=lambda s: (-float(sub_sums.get(s, -1.0)), str(s).casefold()))
            else:
                anchor_ans = sorted_answers[0] if full_mode == "top_anchor_desc" else sorted_answers[-1]
                anchor_map = ref_sub.loc[ref_sub["answer"].astype(str).eq(anchor_ans)].groupby("_sub_str")["percent"].max().to_dict()
                sign = -1.0 if full_mode == "top_anchor_desc" else 1.0
                sorted_subanswers = sorted(present_subs, key=lambda s: (sign * float(anchor_map.get(s, 0.0)), str(s).casefold()))

    ans_rank = {a: i for i, a in enumerate(sorted_answers)}
    grp_rank = {g: i for i, g in enumerate(sorted_groups)}
    data["_sort_ans"] = data["answer"].astype(str).map(ans_rank).fillna(len(sorted_answers))
    data["_sort_grp"] = data["_gd_str"].map(grp_rank).fillna(len(sorted_groups))
    if kind == "subanswer" and sorted_subanswers:
        sub_rank = {s: i for i, s in enumerate(sorted_subanswers)}
        data["_sort_sub"] = data["subanswer"].fillna(data["answer"]).astype(str).map(sub_rank).fillna(len(sorted_subanswers))
        data = data.sort_values(["_sort_sub", "_sort_grp", "_sort_ans"], kind="stable").drop(columns=["_sort_sub", "_sort_grp", "_sort_ans", "_gd_str"])
    elif kind == "stacked":
        data = data.sort_values(["_sort_grp", "_sort_ans"], kind="stable").drop(columns=["_sort_grp", "_sort_ans", "_gd_str"])
    else:
        data = data.sort_values(["_sort_ans", "_sort_grp"], kind="stable").drop(columns=["_sort_grp", "_sort_ans", "_gd_str"])

    attrs.update({"sorted_answers": sorted_answers, "sorted_groups": sorted_groups, "sorted_subanswers": sorted_subanswers, "reference_group": ref_group, "globally_sorted": True})
    if kind in {"stacked", "subanswer"} and sorted_answers:
        attrs["answer_order"] = sorted_answers
    data.attrs = attrs
    return data


def run_chart_kind(p):
    from helperfunction import order_ans

    p.chart_jobs = {}
    priority = order_ans(getattr(p, "ANSWER_ORDER", ANSWER_ORDER))
    group_prio = getattr(p, "GROUP_ORDER", GROUP_ORDER)
    show_cnt_bar = bool(getattr(p, "SHOW_COUNT_ON_BAR", SHOW_COUNT_ON_BAR))
    full_thresh = float(getattr(p, "STACKED_FULL_SUM_THRESHOLD", STACKED_FULL_SUM_THRESHOLD))
    full_mode = str(getattr(p, "STACKED_FULL_SORT_MODE", STACKED_FULL_SORT_MODE))

    prio_rank = {}
    for idx, val in enumerate(priority):
        k = str(val).strip().casefold()
        if k not in prio_rank:
            prio_rank[k] = idx

    for folder, data in p.chart_sets.items():
        jobs = []
        section, years = getattr(p, "active_chart_groups", p.CHART_GROUPS)[folder]
        year_colors = {}
        if str(section).casefold() == "year":
            raw_years = [str(y) for y in years] if years else data.group_detail.dropna().astype(str).unique().tolist()
            sorted_years = sorted(dict.fromkeys(raw_years), key=_year_sort_key)
            year_colors = {year: DEFAULT_PALETTE[i % len(DEFAULT_PALETTE)] for i, year in enumerate(sorted_years)}

        for question, rows in data.groupby("question", sort=False):
            rows = rows.copy()
            rows.attrs.update({
                "year_colors": year_colors, "answer_palette": ANSWER_PALETTE,
                "show_count_on_bar": show_cnt_bar, "stacked_full_threshold": full_thresh,
                "stacked_full_sort_mode": full_mode, "priority_answer_order": priority,
                "priority_group_order": group_prio,
            })
            present = rows.answer.dropna().unique().tolist()
            matched = sorted([a for a in present if str(a).strip().casefold() in prio_rank], key=lambda a: prio_rank[str(a).strip().casefold()])
            unmatched = [a for a in present if str(a).strip().casefold() not in prio_rank]
            rows.attrs["answer_order"] = list(dict.fromkeys([*matched, *unmatched]))

            kind = chart_kind(rows, p.short_order)
            rows = sort_chart_rows(rows, kind, answer_order=priority, group_order=group_prio, stacked_full_threshold=full_thresh, stacked_full_sort_mode=full_mode)
            jobs.append((question, kind, rows))
        p.chart_jobs[folder] = jobs


def chart_pages(rows, kind, max_answers=12):
    if not rows.attrs.get("globally_sorted"):
        rows = sort_chart_rows(rows, kind)

    if kind == "subanswer":
        items = rows.subanswer.fillna(rows.answer).astype(str)
        max_answers = max(1, max_answers // max(1, rows.group_detail.nunique()))
        labels = rows.attrs.get("sorted_subanswers") or items.unique().tolist()
    elif kind == "regular":
        items = rows.answer.astype(str)
        labels = rows.attrs.get("sorted_answers") or items.unique().tolist()
    else:
        return [rows]

    if kind == "regular" and rows.group_sec.eq("Year").all():
        return [rows]

    pages = []
    for i in range(0, len(labels), max_answers):
        chunk_labels = labels[i : i + max_answers]
        part = rows.loc[items.isin(chunk_labels)].copy()
        part.attrs = dict(rows.attrs)
        if kind == "regular": part.attrs["sorted_answers"] = list(chunk_labels)
        elif kind == "subanswer": part.attrs["sorted_subanswers"] = list(chunk_labels)
        pages.append(part)
    return pages
