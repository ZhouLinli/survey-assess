import altair as alt
import pandas as pd

from helperfunction import ANSWER_PALETTE as _ANSWER_PALETTE, format_sample_n_label, sort_chart_rows


def _is_dark_color(hex_color: str) -> bool:
    h = str(hex_color).lstrip("#")
    if len(h) != 6:
        return False
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) < 0.55


def stacked_chart(rows):
    data = rows if rows.attrs.get("globally_sorted") else sort_chart_rows(rows, "stacked")
    data = data.copy()
    attrs = dict(data.attrs)

    gsec = str(data["group_sec"].dropna().iloc[0]) if "group_sec" in data.columns and data["group_sec"].notna().any() else "Overall"
    order = list(attrs.get("answer_order") or attrs.get("sorted_answers") or data.sort_values("ans_num")["answer"].unique().tolist())
    sorted_groups = list(attrs.get("sorted_groups") or data["group_detail"].astype(str).unique().tolist())
    palette = attrs.get("answer_palette") or _ANSWER_PALETTE
    colors = [palette[i % len(palette)] for i in range(len(order))]
    color_map = dict(zip(order, colors))

    data["_ans_order"] = data["answer"].astype(str).map({str(v): i for i, v in enumerate(order)}).fillna(len(order))
    data["_grp_order"] = data["group_detail"].astype(str).map({str(g): i for i, g in enumerate(sorted_groups)}).fillna(len(sorted_groups))
    data = data.sort_values(["_grp_order", "_ans_order"], kind="stable")

    data["end"] = data.groupby("group_detail", sort=False)["percent"].cumsum()
    data["start"] = data["end"] - data["percent"]
    data["mid"] = (data["start"] + data["end"]) / 2.0
    data["_is_dark"] = data["answer"].map(lambda a: _is_dark_color(color_map.get(a, "#B2BEB5")))

    data["row_label"] = [
        f"{g} {format_sample_n_label(gsec, n, show_count=False)}".strip() if pd.notna(n) else str(g)
        for g, n in zip(data["group_detail"], data["total_n"])
    ]
    levels = data["row_label"].unique().tolist()

    base = alt.Chart(data).encode(
        y=alt.Y("row_label:N", title=None, sort=levels, axis=alt.Axis(labelFont="Times New Roman", labelFontSize=12, labelLimit=0, labelPadding=8))
    )
    bars = base.mark_bar(size=22, cornerRadius=2).encode(
        x=alt.X("start:Q", axis=None, scale=alt.Scale(domain=[0, 1.05])),
        x2="end:Q",
        color=alt.Color("answer:N", title=None, scale=alt.Scale(domain=order, range=colors), legend=alt.Legend(orient="bottom", labelLimit=0, padding=10)),
        tooltip=["answer", "group_detail", "percent_txt", "total_n"],
    )
    text = (
        base.transform_filter(alt.datum.percent >= 0.055)
        .mark_text(font="Times New Roman", fontSize=11, fontWeight="bold")
        .encode(x=alt.X("mid:Q", axis=None, scale=alt.Scale(domain=[0, 1.05])), text="percent_txt:N", color=alt.condition(alt.datum._is_dark, alt.value("white"), alt.value("#151515")))
    )
    return (bars + text).properties(width=420, height=alt.Step(36))


def run_stacked_chart(p):
    p.draw("stacked", stacked_chart)
