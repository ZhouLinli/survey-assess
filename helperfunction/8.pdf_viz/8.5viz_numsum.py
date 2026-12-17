import altair as alt
import pandas as pd

from helperfunction import DEFAULT_PALETTE as _CUSTOM_PALETTE, format_sample_n_label, sort_chart_rows


def numeric_chart(rows):
    data = rows if rows.attrs.get("globally_sorted") else sort_chart_rows(rows, "numeric")
    data = data.copy()
    attrs = dict(data.attrs)

    gsec = str(data["group_sec"].dropna().iloc[0]) if "group_sec" in data.columns and data["group_sec"].notna().any() else "Overall"
    sorted_answers = list(attrs.get("sorted_answers") or data["answer"].astype(str).unique().tolist())
    sorted_groups = list(attrs.get("sorted_groups") or data["group_detail"].astype(str).unique().tolist())
    grp_rank = {g: i for i, g in enumerate(sorted_groups)}

    data["group_detail"] = data["group_detail"].astype(str)
    data["group_sort_order"] = data["group_detail"].map(grp_rank).fillna(len(sorted_groups))

    same_n = data.groupby("group_detail")["total_n"].nunique(dropna=False).le(1).all()
    data["group_with_n"] = [
        f"{g} {format_sample_n_label(gsec, n, show_count=False, is_numeric=True)}".strip() if same_n and pd.notna(n) else str(g)
        for g, n in zip(data["group_detail"], data["total_n"])
    ]
    data["val_display"] = [
        f"{v} {format_sample_n_label(gsec, n, show_count=False, is_numeric=True)}".strip() if not same_n and pd.notna(n) else str(v)
        for v, n in zip(data["percent_txt"], data["total_n"])
    ]

    legend = data[["group_detail", "group_with_n", "group_sort_order"]].drop_duplicates().sort_values("group_sort_order")
    domain = legend["group_with_n"].tolist()
    if attrs.get("year_colors"):
        yp = attrs["year_colors"]
        colors = [yp.get(g, _CUSTOM_PALETTE[i % len(_CUSTOM_PALETTE)]) for i, g in enumerate(legend["group_detail"])]
    else:
        colors = [_CUSTOM_PALETTE[i % len(_CUSTOM_PALETTE)] for i in range(len(domain))]
    scale = alt.Scale(domain=domain, range=colors)

    max_val = float(data["percent"].max()) if not data.empty and data["percent"].notna().any() else 1.0
    min_val = float(data["percent"].min()) if not data.empty and data["percent"].notna().any() else 0.0
    x_lo = min(0.0, min_val * 1.15)
    x_hi = max(1.0, max_val * 1.25) if max_val > 0 else 1.0

    base = alt.Chart(data).encode(
        x=alt.X("percent:Q", axis=None, scale=alt.Scale(domain=[x_lo, x_hi])),
        y=alt.Y("answer:N", sort=sorted_answers, title=None, axis=alt.Axis(labelFont="Times New Roman", labelFontSize=12, labelLimit=0)),
        color=alt.Color("group_with_n:N", title=None, scale=scale, legend=alt.Legend(orient="bottom", labelLimit=0, padding=10)),
        tooltip=["answer", "group_detail", "percent:Q", "total_n"],
    )
    if data["group_detail"].nunique() > 1 and hasattr(alt, "YOffset"):
        base = base.encode(yOffset=alt.YOffset("group_detail:N", sort=alt.EncodingSortField(field="group_sort_order")))

    bars = base.mark_bar(cornerRadius=3)
    text = base.mark_text(align="left", baseline="middle", dx=4, font="Times New Roman", fontSize=12, fontWeight="bold").encode(x=alt.X("percent:Q", axis=None), text="val_display:N", color=alt.value("black"))
    rows_per_item = max(24 * data["group_detail"].nunique(), 32)
    return (bars + text).properties(width=400, height=int(rows_per_item * max(1, data["answer"].nunique())))


def run_numeric_chart(p):
    p.draw("numeric", numeric_chart)
