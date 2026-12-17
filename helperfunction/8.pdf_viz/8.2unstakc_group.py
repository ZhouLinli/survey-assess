import altair as alt
import textwrap
import pandas as pd

from helperfunction import (
    DEFAULT_PALETTE as _CUSTOM_PALETTE,
    SHOW_COUNT_ON_BAR,
    format_sample_n_label,
    sort_chart_rows,
)


def create_regular_bar_column(q_data, width, sorted_answers=None, sorted_groups=None):
    if sorted_answers is None:
        sorted_answers = q_data.attrs.get("wrapped_sorted_answers") or q_data["answer"].unique().tolist()
    legend = q_data[["group_detail", "group_with_n", "group_sort_order"]].drop_duplicates().sort_values("group_sort_order")
    domain = legend["group_with_n"].tolist()

    if q_data.attrs.get("year_colors"):
        year_palette = q_data.attrs["year_colors"]
        def _year_key(val):
            try:
                f = float(val)
                return str(int(f)) if f.is_integer() else str(val)
            except (TypeError, ValueError):
                return str(val)
        colors = [year_palette.get(_year_key(g), _CUSTOM_PALETTE[i % len(_CUSTOM_PALETTE)]) for i, g in enumerate(legend["group_detail"])]
    else:
        colors = [_CUSTOM_PALETTE[i % len(_CUSTOM_PALETTE)] for i in range(len(domain))]

    base = alt.Chart(q_data).encode(
        x=alt.X("percent:Q", axis=None, scale=alt.Scale(domain=(0, 1.25))),
        y=alt.Y("answer:N", sort=sorted_answers, title=None, axis=alt.Axis(labelFontSize=12, labelFont="Times New Roman", labelLimit=0, orient="left", labelExpr="split(datum.label, '\\n')")),
        color=alt.Color("group_with_n:N", title=None, scale=alt.Scale(domain=domain, range=colors), legend=alt.Legend(title="", orient="bottom", labelLimit=0, padding=10)),
    )
    if "group_detail" in q_data.columns and q_data["group_detail"].nunique() > 1 and hasattr(alt, "YOffset"):
        base = base.encode(yOffset=alt.YOffset("group_detail:N", sort=alt.EncodingSortField(field="group_sort_order")))
    bars = base.mark_bar(cornerRadius=3)
    text = (
        base.mark_text(align="left", baseline="middle", dx=3, fontSize=12, font="Times New Roman", fontWeight="bold")
        .encode(x=alt.X("percent:Q", axis=None), text=alt.Text("percent_display:N"), color=alt.value("black"))
        .transform_filter(alt.datum.percent > 0)
    )
    chart = (bars + text).properties(width=width)
    max_lines = int(q_data.answer.astype(str).str.count("\n").max()) if not q_data.empty else 0
    rows_per_item = max(22 * q_data.group_detail.nunique(), 14 * (1 + max_lines) + 8)
    return chart.properties(height=int(rows_per_item * max(1, len(sorted_answers))))


def regular_chart(rows, show_count_on_bar=None):
    data = rows if rows.attrs.get("globally_sorted") else sort_chart_rows(rows, "regular")
    data = data.copy()
    attrs = dict(data.attrs)

    gsec = str(data["group_sec"].dropna().iloc[0]) if "group_sec" in data.columns and data["group_sec"].notna().any() else "Overall"
    sorted_answers = list(attrs.get("sorted_answers") or data["answer"].astype(str).unique().tolist())
    sorted_groups = list(attrs.get("sorted_groups") or data["group_detail"].astype(str).unique().tolist())
    grp_rank = {g: i for i, g in enumerate(sorted_groups)}
    data["group_detail"] = data["group_detail"].astype(str)
    data["group_sort_order"] = data["group_detail"].map(grp_rank).fillna(len(sorted_groups))

    show_cnt = bool(attrs.get("show_count_on_bar", SHOW_COUNT_ON_BAR)) if show_count_on_bar is None else bool(show_count_on_bar)
    same_n = data.groupby("group_detail").total_n.nunique(dropna=False).le(1).all()

    data["group_with_n"] = [
        f"{g} {format_sample_n_label(gsec, n, show_count=False)}".strip() if same_n and pd.notna(n) else str(g)
        for g, n in zip(data["group_detail"], data["total_n"])
    ]
    counts_col = data["count"] if "count" in data.columns else pd.Series([pd.NA] * len(data), index=data.index)
    data["percent_display"] = [
        f"{v} {format_sample_n_label(gsec, n, count=c, show_count=show_cnt, is_numeric=False)}".strip()
        if (not same_n and pd.notna(n)) else str(v)
        for v, n, c in zip(data["percent_txt"], data["total_n"], counts_col)
    ]

    labels = [a for a in sorted_answers if a in set(data["answer"].astype(str))]
    panels = [labels] if len(labels) <= 5 else [labels[: (len(labels) + 1) // 2], labels[(len(labels) + 1) // 2 :]]
    charts = []
    for panel in panels:
        part = data.loc[data["answer"].astype(str).isin(panel)].copy()
        part.attrs = dict(attrs)
        wrap_w = 40 if len(panels) == 1 else 20
        wrap_map = {a: textwrap.fill(str(a), wrap_w) for a in panel}
        part["answer"] = part["answer"].astype(str).map(wrap_map)
        wrapped_order = [wrap_map[a] for a in panel]
        part.attrs["wrapped_sorted_answers"] = wrapped_order
        charts.append(create_regular_bar_column(part, 400 if len(panels) == 1 else 200, sorted_answers=wrapped_order))
    return charts[0] if len(charts) == 1 else alt.hconcat(*charts, spacing=20)


def run_regular_chart(p):
    p.draw("regular", regular_chart)
